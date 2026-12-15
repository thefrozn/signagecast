# SignageCast – Datenbank (seit 0.79): eine SQLite-Datei im Datenverzeichnis (signagecast.db, Rechte 600). Das ist das
# EINZIGE Modul, das SQL spricht; alle anderen rufen die Funktionen hier auf.
#
# In der Datenbank liegen (seit 0.79; alles andere bleibt JSON):
#   protokoll           Änderungsprotokoll (vorher protokoll.json)
#   layout, layout_version   Layout-Versionen und gelöschte Layouts (vorher layout-versionen.json)
#   konto               Zugänge der Verwaltung auf 19090 (vorher verwaltung.json)
#   ki_zugang           verbundene Computer für KI-Assistenten (vorher ki-zugaenge.json)
#   mediathek_datei     Katalog der Mediathek (vorher einstellungen.json › mediathek.dateien)
#   playlist            Playlists = Ordner der Galerie (vorher einstellungen.json › galerie.ordner)
#   playlist_eintrag    Einträge der Playlists (vorher DATEN/galerie/eintraege.json)
#   api_token           Tokens der öffentlichen API /api/v1 (seit 0.80, neu – nur SHA-256), Schalter in meta "api_an"
#   kanalgruppe         Kanalgruppen (seit 0.82, neu): benannte Auswahl von Kanälen – vererben nichts
#   wiedergabe          Wiedergabeberichte (seit 0.84, neu): eine Zeile je gespielter Datei/Einspieler (wiedergabe.py)
# Jeder Datensatz steht als JSON in einer Spalte „daten“ – so bleiben die Formen der Module (und damit alle Antworten
# der API) genau wie bisher; Tabellen, Schlüssel und Reihenfolge („pos“) sorgen für Transaktionen und Ordnung.
#
# Betrieb: WAL (Lesen blockiert Schreiben nicht, ein Absturz verliert höchstens die laufende Transaktion), Fremdschlüssel
# an, synchronous=NORMAL (in WAL sicher gegen Absturz des Programms), busy_timeout für den zweiten Prozess (Verwaltung
# 19090). Eine Verbindung je Prozess, Zugriffe unter einer Sperre. Schema mit Versionsnummer (PRAGMA user_version) und
# schrittweisen Migrationen (MIGRATIONEN) – spätere Releases hängen Schritte an, nie ändern.
# Nach dem Start (im Hintergrund): integrity_check; scheitert sie, steht das unter zustand["integritaet"] (Übersicht › Zu erledigen).
# Übernahme der JSON-Dateien: uebernehmen() in EINER Transaktion; erst danach gilt aktiv() (Marke in meta).
import contextlib, json, os, sqlite3, tempfile, threading, time

DATEN = os.environ.get("SC_DATEN", "/var/lib/signagecast")
NAME = "signagecast.db"

MIGRATIONEN = [
    # 1 (0.79.0): erste Fassung
    """
    CREATE TABLE meta (schluessel TEXT PRIMARY KEY, wert TEXT NOT NULL);
    CREATE TABLE protokoll (nr INTEGER PRIMARY KEY AUTOINCREMENT, zeit TEXT NOT NULL, daten TEXT NOT NULL);
    CREATE TABLE layout (id TEXT PRIMARY KEY, geloescht INTEGER);
    CREATE TABLE layout_version (layout_id TEXT NOT NULL REFERENCES layout(id) ON DELETE CASCADE, nr INTEGER NOT NULL,
                                 daten TEXT NOT NULL, PRIMARY KEY (layout_id, nr));
    CREATE TABLE konto (name TEXT PRIMARY KEY, pos INTEGER NOT NULL, daten TEXT NOT NULL);
    CREATE TABLE ki_zugang (id TEXT PRIMARY KEY, pos INTEGER NOT NULL, daten TEXT NOT NULL);
    CREATE TABLE mediathek_datei (h TEXT PRIMARY KEY, daten TEXT NOT NULL);
    CREATE TABLE playlist (id TEXT PRIMARY KEY, pos INTEGER NOT NULL, daten TEXT NOT NULL);
    CREATE TABLE playlist_eintrag (playlist TEXT NOT NULL, pos INTEGER NOT NULL, daten TEXT NOT NULL, PRIMARY KEY (playlist, pos));
    """,
    # 2 (0.80.0): API-Tokens der öffentlichen API (nur SHA-256 der Tokens); der Schalter „API an“ steht in meta
    """
    CREATE TABLE api_token (id TEXT PRIMARY KEY, pos INTEGER NOT NULL, daten TEXT NOT NULL);
    """,
    # 3 (0.82.0): Kanalgruppen (gruppen.py) – Name und Kanäle; für Sammelaktionen, Rechte und Ziele
    """
    CREATE TABLE kanalgruppe (id TEXT PRIMARY KEY, pos INTEGER NOT NULL, daten TEXT NOT NULL);
    """,
    # 4 (0.84.0): Wiedergabeberichte (wiedergabe.py) – eigene Spalten statt JSON: Auswertung über viele Zeilen
    """
    CREATE TABLE wiedergabe (nr INTEGER PRIMARY KEY, zeit INTEGER NOT NULL, kanal TEXT NOT NULL, geraet TEXT NOT NULL,
                             datei TEXT NOT NULL, name TEXT NOT NULL, art TEXT NOT NULL, dauer REAL NOT NULL, voll INTEGER NOT NULL);
    CREATE INDEX wiedergabe_zeit ON wiedergabe (zeit);
    CREATE INDEX wiedergabe_datei ON wiedergabe (datei, zeit);
    CREATE INDEX wiedergabe_kanal ON wiedergabe (kanal, zeit);
    """,
]
VERSION = len(MIGRATIONEN)
# Kein Rückbau (seit 0.85): eine ältere Version bekommt beim Zurückgehen ihren eigenen Stand vor dem Update zurück
# (werkzeug/stand.py) – Rückwärts-Migrationen gibt es nicht.
GEHEIM = ("konto", "ki_zugang", "api_token")  # nur in Sicherungen „mit Zugangsdaten“
MARKE = "json_uebernommen"

_sperre = threading.RLock()
_v = {"con": None, "pfad": None, "pid": None, "aktiv": False}
zustand = {"integritaet": "", "uebernahme": ""}     # Text = Problem (Übersicht), leer = in Ordnung


class Fehler(Exception):
    pass


FEHLER = (sqlite3.Error, Fehler, OSError)       # für die anderen Module: „Speichern ging schief“ ohne sqlite3 zu kennen


def pfad():
    return _v["pfad"] or os.path.join(DATEN, NAME)


def _oeffnen(p):
    neu = not os.path.exists(p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if neu:                                   # Rechte 600 schon beim Anlegen (Konten-Hashes)
        os.close(os.open(p, os.O_CREAT | os.O_WRONLY, 0o600))
    con = sqlite3.connect(p, timeout=10, isolation_level=None, check_same_thread=False)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=10000")
    return con


def _migrieren(con):
    """Schritt für Schritt bis VERSION, jeder Schritt in einer eigenen Transaktion."""
    ist = con.execute("PRAGMA user_version").fetchone()[0]
    if ist > VERSION:
        raise Fehler(f"Datenbank-Schema {ist} ist neuer als diese Version ({VERSION})")
    for nr in range(ist, VERSION):
        con.execute("BEGIN IMMEDIATE")
        try:
            if con.execute("PRAGMA user_version").fetchone()[0] != nr:   # ein anderer Prozess war schneller
                con.execute("ROLLBACK")
                continue
            for befehl in MIGRATIONEN[nr].split(";"):
                if befehl.strip():
                    con.execute(befehl)
            con.execute(f"PRAGMA user_version={nr + 1}")
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise


def verbindung():
    with _sperre:
        if _v["con"] is None or _v["pid"] != os.getpid():
            con = _oeffnen(pfad())
            _migrieren(con)
            _v.update(con=con, pid=os.getpid(), aktiv=False)
        return _v["con"]


def oeffnen(p=None):
    """Neu öffnen, wahlweise an einem anderen Ort (Tests). Schließt eine offene Verbindung."""
    with _sperre:
        schliessen()
        _v["pfad"] = p
        return verbindung()


def schliessen():
    with _sperre:
        if _v["con"] is not None and _v["pid"] == os.getpid():
            try:
                _v["con"].close()
            except sqlite3.Error:
                pass
        _v.update(con=None, pid=None, aktiv=False)


@contextlib.contextmanager
def transaktion():
    """Schreiben: alles oder nichts. BEGIN IMMEDIATE holt die Schreibsperre gleich (kein Abbruch mitten drin)."""
    with _sperre:
        con = verbindung()
        con.execute("BEGIN IMMEDIATE")
        try:
            yield con
        except BaseException:
            con.execute("ROLLBACK")
            raise
        try:
            con.execute("COMMIT")
        except BaseException:                      # z. B. Platte voll: nie offen lassen, sonst scheitert jede weitere (D5)
            try:
                con.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise


def _lesen(sql, werte=()):
    with _sperre:
        return verbindung().execute(sql, werte).fetchall()


def integritaet_pruefen():
    """integrity_check und Fremdschlüssel; Ergebnis in zustand["integritaet"] ("" = in Ordnung). Mit eigener Verbindung
    ohne die Sperre – dauert bei großer Wiedergabe-Tabelle (5 Mio. Zeilen: 12 s auf CT 101), läuft im Hintergrund (B11)."""
    try:
        if _v["con"] is None:
            verbindung()                           # meldet z. B. ein neueres Schema
        con = sqlite3.connect(pfad(), timeout=10)
        try:
            r = [z[0] for z in con.execute("PRAGMA integrity_check").fetchall()]
            fk = con.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            con.close()
        text = "" if r == ["ok"] and not fk else "; ".join(r[:3] + [f"Fremdschlüssel: {len(fk)}"] * bool(fk))[:300]
    except (sqlite3.Error, Fehler, OSError) as f:
        text = str(f)[:300] or type(f).__name__
    zustand["integritaet"] = text
    return text


def aktiv():
    """Sind die JSON-Daten übernommen? Erst dann lesen und schreiben die Module hier (sonst wie bisher ihre JSON-Datei)."""
    if _v["aktiv"] and _v["pid"] == os.getpid():
        return True
    try:
        if not os.path.exists(pfad()):
            return False
        ja = bool(_lesen("SELECT 1 FROM meta WHERE schluessel = ?", (MARKE,)))
    except (sqlite3.Error, Fehler, OSError):
        return False
    _v["aktiv"] = ja
    return ja


def _j(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _laden(t):
    return json.loads(t)


# ---------- Übernahme der JSON-Dateien (beim ersten Start von 0.79) ----------
def uebernehmen(d):
    """d: {"protokoll": [...], "layouts": {...}, "geloescht": {...}, "konten": [...], "ki": [...], "mediathek": {...},
    "playlists": [...], "eintraege": {...}} – alles in EINER Transaktion, danach die Marke. Scheitert etwas, bleibt die
    Datenbank wie vorher (Rollback), die JSON-Dateien bleiben unberührt."""
    with transaktion() as con:
        if con.execute("SELECT 1 FROM meta WHERE schluessel = ?", (MARKE,)).fetchone():
            return False
        _protokoll(con, d.get("protokoll") or [])
        _versionen(con, d.get("layouts") or {}, d.get("geloescht") or {})
        _liste(con, "konto", "name", d.get("konten") or [])
        _liste(con, "ki_zugang", "id", d.get("ki") or [])
        _mediathek(con, d.get("mediathek") or {})
        _liste(con, "playlist", "id", d.get("playlists") or [])
        _eintraege(con, d.get("eintraege") or {})
        con.execute("INSERT INTO meta (schluessel, wert) VALUES (?, ?)", (MARKE, d.get("stand", "")))
    _v["aktiv"] = True
    return True


# ---------- Bereiche ----------
def _protokoll(con, liste):
    con.execute("DELETE FROM protokoll")
    con.executemany("INSERT INTO protokoll (zeit, daten) VALUES (?, ?)", [(x.get("zeit", ""), _j(x)) for x in liste])


def protokoll_lesen():
    return [_laden(z[0]) for z in _lesen("SELECT daten FROM protokoll ORDER BY nr")]


def protokoll_anhaengen(eintrag, hoechstens):
    with transaktion() as con:
        con.execute("INSERT INTO protokoll (zeit, daten) VALUES (?, ?)", (eintrag.get("zeit", ""), _j(eintrag)))
        con.execute("DELETE FROM protokoll WHERE nr <= (SELECT MAX(nr) FROM protokoll) - ?", (hoechstens,))


def protokoll_ersetzen(liste):
    with transaktion() as con:
        _protokoll(con, liste)


def _versionen(con, layouts, geloescht):
    con.execute("DELETE FROM layout")                     # löscht die Versionen mit (Fremdschlüssel)
    for lid in sorted(set(layouts) | set(geloescht)):
        con.execute("INSERT INTO layout (id, geloescht) VALUES (?, ?)", (lid, geloescht.get(lid)))
        con.executemany("INSERT INTO layout_version (layout_id, nr, daten) VALUES (?, ?, ?)",
                        [(lid, i, _j(v)) for i, v in enumerate(layouts.get(lid) or [])])


def versionen_lesen():
    layouts, geloescht = {}, {}
    for lid, g in _lesen("SELECT id, geloescht FROM layout"):
        if g is not None:
            geloescht[lid] = g
    for lid, daten in _lesen("SELECT layout_id, daten FROM layout_version ORDER BY layout_id, nr"):
        layouts.setdefault(lid, []).append(_laden(daten))
    return layouts, geloescht


def versionen_schreiben(layouts, geloescht):
    with transaktion() as con:
        _versionen(con, layouts, geloescht)


def _liste(con, tabelle, schluessel, liste):
    con.execute(f"DELETE FROM {tabelle}")
    con.executemany(f"INSERT INTO {tabelle} ({schluessel}, pos, daten) VALUES (?, ?, ?)",
                    [(x[schluessel], i, _j(x)) for i, x in enumerate(liste)])


def _liste_lesen(tabelle):
    return [_laden(z[0]) for z in _lesen(f"SELECT daten FROM {tabelle} ORDER BY pos")]


def konten_lesen():
    return _liste_lesen("konto")


def konten_schreiben(liste):
    with transaktion() as con:
        _liste(con, "konto", "name", liste)


def ki_lesen():
    return _liste_lesen("ki_zugang")


def ki_schreiben(liste):
    with transaktion() as con:
        _liste(con, "ki_zugang", "id", liste)


def _mediathek(con, dateien):
    con.execute("DELETE FROM mediathek_datei")
    con.executemany("INSERT INTO mediathek_datei (h, daten) VALUES (?, ?)", [(h, _j(v)) for h, v in dateien.items()])


def _eintraege(con, d):
    con.execute("DELETE FROM playlist_eintrag")
    con.executemany("INSERT INTO playlist_eintrag (playlist, pos, daten) VALUES (?, ?, ?)",
                    [(oid, i, _j(e)) for oid, liste in d.items() for i, e in enumerate(liste)])


def einstellungen_lesen():
    """Die Teile der Einstellungen aus der Datenbank: (mediathek.dateien, galerie.ordner)."""
    dateien = {h: _laden(t) for h, t in _lesen("SELECT h, daten FROM mediathek_datei ORDER BY h")}
    return dateien, _liste_lesen("playlist")


def einstellungen_schreiben(dateien, ordner):
    with transaktion() as con:
        _mediathek(con, dateien)
        _liste(con, "playlist", "id", ordner)


def eintraege_lesen():
    d = {}
    for oid, daten in _lesen("SELECT playlist, daten FROM playlist_eintrag ORDER BY playlist, pos"):
        d.setdefault(oid, []).append(_laden(daten))
    return d


def eintraege_schreiben(d):
    with transaktion() as con:
        _eintraege(con, d)


def api_tokens_lesen():
    return _liste_lesen("api_token")


def api_tokens_schreiben(liste):
    with transaktion() as con:
        _liste(con, "api_token", "id", liste)


def gruppen_lesen():
    return _liste_lesen("kanalgruppe")


def gruppen_schreiben(liste):
    with transaktion() as con:
        _liste(con, "kanalgruppe", "id", liste)


# ---------- Wiedergabeberichte (seit 0.84) ----------
WG_SPALTEN = ("zeit", "kanal", "geraet", "datei", "name", "art", "dauer", "voll")


def wiedergabe_schreiben(zeilen):
    """Gebündelt: viele Zeilen in EINER Transaktion (Tupel in der Reihenfolge WG_SPALTEN)."""
    if zeilen:
        with transaktion() as con:
            con.executemany(f"INSERT INTO wiedergabe ({', '.join(WG_SPALTEN)}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", zeilen)


def wiedergabe_loeschen_vor(zeit, stueck=10000):
    """In Stücken löschen – jede kurze Transaktion gibt die Sperre wieder frei (Anmeldung, Protokoll warten nie lange)."""
    alle = 0
    while True:
        with transaktion() as con:
            n = con.execute("DELETE FROM wiedergabe WHERE nr IN (SELECT nr FROM wiedergabe WHERE zeit < ? LIMIT ?)",
                            (int(zeit), int(stueck))).rowcount
        alle += n
        if n < stueck:
            return alle
        time.sleep(0.05)


def _wg_lesen(sql, werte=()):
    """Auswertungen über viele Zeilen: eigene, nur lesende Verbindung OHNE die gemeinsame Sperre (WAL: Lesen blockiert
    Schreiben nicht) – eine lange Abfrage hält niemanden auf."""
    con = sqlite3.connect(f"file:{pfad()}?mode=ro", uri=True, timeout=10)
    try:
        return con.execute(sql, werte).fetchall()
    finally:
        con.close()


WG_IN_HOECHSTENS = 2000


def _wg_filter(von, bis, kanaele, dateien, art):
    w, p = ["zeit >= ?", "zeit < ?"], [int(von), int(bis)]
    for spalte, werte in (("kanal", kanaele), ("datei", dateien)):
        if werte is not None:
            werte = list(werte)[:WG_IN_HOECHSTENS]   # Dateien teilt _wg_teile vorher; Kanäle gibt es nie so viele
            if not werte:
                return "0", []
            w.append(f"{spalte} IN ({', '.join('?' * len(werte))})")
            p += werte
    if art:
        w.append("art = ?")
        p.append(art)
    return " AND ".join(w), p


def _wg_teile(dateien):
    """Sehr viele Dateien (z. B. ein Schlagwort mit > WG_IN_HOECHSTENS Dateien): in Teilen abfragen statt zu kürzen."""
    if dateien is None:
        return [None]
    d = list(dict.fromkeys(dateien))
    return [d[i:i + WG_IN_HOECHSTENS] for i in range(0, len(d), WG_IN_HOECHSTENS)] or [[]]


def wiedergabe_summen(von, bis, kanaele=None, dateien=None, art=None):
    """Summen je Datei im Zeitraum: [(datei, name, art, anzahl, dauer_s, vollstaendig, zuletzt)], meistgespielt zuerst."""
    aus = []
    for teil in _wg_teile(dateien):                 # Teile sind getrennte Dateien – Summen je Datei bleiben richtig
        w, p = _wg_filter(von, bis, kanaele, teil, art)
        aus += _wg_lesen(f"SELECT datei, MAX(name), MIN(art), COUNT(*), SUM(dauer), SUM(voll), MAX(zeit) FROM wiedergabe WHERE {w} "
                         "GROUP BY datei", p)
    return sorted(aus, key=lambda z: (-z[3], z[0]))


def wiedergabe_zeilen(von, bis, kanaele=None, dateien=None, art=None, hoechstens=100000):
    """Die NEUESTEN höchstens `hoechstens` Zeilen, zeitlich aufsteigend."""
    aus, ab = [], von
    for teil in _wg_teile(dateien):
        w, p = _wg_filter(ab, bis, kanaele, teil, art)
        aus += _wg_lesen(f"SELECT {', '.join(WG_SPALTEN)} FROM wiedergabe WHERE {w} ORDER BY zeit DESC LIMIT ?", p + [int(hoechstens)])
        if len(aus) > hoechstens:                   # nach jedem Teil auf die neuesten N kürzen (Speicher: höchstens 2 × N)
            aus = sorted(aus, key=lambda z: -z[0])[:int(hoechstens)]   # z[0] = zeit (WG_SPALTEN)
        if len(aus) >= hoechstens:                  # spätere Teile: nur noch, was die neuesten N noch verdrängen kann
            ab = max(ab, min(z[0] for z in aus))
    return sorted(aus, key=lambda z: z[0])


def wiedergabe_anzahl(datei, seit):
    z = _wg_lesen("SELECT COUNT(*) FROM wiedergabe WHERE datei = ? AND zeit >= ?", (datei, int(seit)))
    return z[0][0] if z else 0


def meta_lesen(schluessel, standard=None):
    z = _lesen("SELECT wert FROM meta WHERE schluessel = ?", (schluessel,))
    return z[0][0] if z else standard


def meta_schreiben(schluessel, wert):
    with transaktion() as con:
        con.execute("INSERT INTO meta (schluessel, wert) VALUES (?, ?) ON CONFLICT(schluessel) DO UPDATE SET wert = excluded.wert",
                    (schluessel, str(wert)))


# ---------- Sicherung ----------
def sicherung_bytes(mit_geheimnissen):
    """Kopie der laufenden Datenbank über die Backup-API von sqlite3 (nie die Datei selbst kopieren); ohne Zugangsdaten
    sind konto und ki_zugang leer. Rückgabe: Inhalt der Kopie (eine Datei, ohne WAL)."""
    with tempfile.TemporaryDirectory() as t:
        ziel = os.path.join(t, NAME)
        kopie = sqlite3.connect(ziel, isolation_level=None)
        try:
            # seit 0.84: Tabelle für Tabelle OHNE die Wiedergabeberichte (sie können GB groß werden – /tmp liegt oft im RAM)
            _migrieren(kopie)
            kopie.execute("PRAGMA foreign_keys=OFF")
            with _sperre:
                quelle = verbindung()
                tabellen = [z[0] for z in quelle.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
                            if z[0] != "wiedergabe" and (mit_geheimnissen or z[0] not in GEHEIM)]
                kopie.execute("BEGIN")
                for tab in tabellen:
                    zeilen = quelle.execute(f"SELECT * FROM {tab}").fetchall()
                    if zeilen:
                        kopie.executemany(f"INSERT INTO {tab} VALUES ({', '.join('?' * len(zeilen[0]))})", zeilen)
                kopie.execute("COMMIT")
            kopie.execute("VACUUM")
        finally:
            kopie.close()
        with open(ziel, "rb") as f:
            return f.read()


def aus_sicherung(roh):
    """Bereiche aus einer Sicherungs-Datenbank (Bytes) lesen – geprüft, ältere Schemata auf den Stand gebracht, nur in
    einer Kopie (die laufende Datenbank bleibt unberührt). Neueres Schema → Fehler."""
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, NAME)
        with open(p, "wb") as f:
            f.write(roh)
        try:
            con = sqlite3.connect(p, isolation_level=None)
        except sqlite3.Error as f:
            raise Fehler(f"Sicherung: Datenbank unlesbar ({f})") from None
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise Fehler("Sicherung: Datenbank beschädigt")
            _migrieren(con)
            lies = lambda sql: con.execute(sql).fetchall()          # noqa: E731
            layouts, geloescht = {}, {}
            for lid, g in lies("SELECT id, geloescht FROM layout"):
                if g is not None:
                    geloescht[lid] = g
            for lid, daten in lies("SELECT layout_id, daten FROM layout_version ORDER BY layout_id, nr"):
                layouts.setdefault(lid, []).append(_laden(daten))
            eintraege = {}                         # Einträge der Playlists (seit 0.92.2, Audit D2)
            for oid, daten in lies("SELECT playlist, daten FROM playlist_eintrag ORDER BY playlist, pos"):
                eintraege.setdefault(oid, []).append(_laden(daten))
            return {"protokoll": [_laden(z[0]) for z in lies("SELECT daten FROM protokoll ORDER BY nr")],
                    "layouts": layouts, "geloescht": geloescht,
                    "konten": [_laden(z[0]) for z in lies("SELECT daten FROM konto ORDER BY pos")],
                    "ki": [_laden(z[0]) for z in lies("SELECT daten FROM ki_zugang ORDER BY pos")],
                    "mediathek": {h: _laden(d) for h, d in lies("SELECT h, daten FROM mediathek_datei ORDER BY h")},
                    "playlists": [_laden(z[0]) for z in lies("SELECT daten FROM playlist ORDER BY pos")],
                    "gruppen": [_laden(z[0]) for z in lies("SELECT daten FROM kanalgruppe ORDER BY pos")],
                    "eintraege": eintraege}
        except sqlite3.Error as f:
            raise Fehler(f"Sicherung: Datenbank unlesbar ({f})") from None
        finally:
            con.close()
