# SignageCast – Clips des Bausteins „Stimmung“ (seit 0.91): Lagerfeuer, Kamin, Feuerschale, Kerzen.
# Die Videos liegen NICHT im Repo und nicht im Paket. Sie stehen als eigenes Release-Asset (Vorabversion „stimmung-1“,
# nie „latest“ – so sehen Update-Prüfung und Player-Images es nicht) auf GitHub. Der Dienst lädt eine Variante beim ersten
# Gebrauch im Hintergrund, vergleicht die SHA-256 unten (Teil des signierten Pakets) und legt sie erst dann ab. Bis dahin
# – und ohne Internet – zeigt die TV-Seite das ruhige Standbild aus www/bilder/stimmung/. Gebaut mit
# werkzeug/stimmung_clips.sh; Quelle und Lizenz je Clip in docs/LIZENZEN-STIMMUNG.md und THIRD_PARTY_NOTICES.md.
# Nur Python-Standardbibliothek.
import hashlib, os, re, threading, time, urllib.request

DATEN = os.environ.get("SC_DATEN", "/var/lib/signagecast")
ORDNER = os.path.join(DATEN, "stimmung")
QUELLE = "https://github.com/thefrozn/signagecast/releases/download/stimmung-1"
VARIANTEN = ("lagerfeuer", "kamin", "feuerschale", "kerzen")
CLIPS = {
    "lagerfeuer": {"sha256": "5c0e646f2345a3695bd87475b9329db1380d834dee58d8b89c1c4e32e6b1717a", "bytes": 9446417},
    "kamin": {"sha256": "f8f21c792a8c3e6cd0c78bd1b395cc2f5406d377de58398ce803464c20c38339", "bytes": 9563016},
    "feuerschale": {"sha256": "c31b96a6053912edc7e2394063a01fcc731b3066f62bb6ea249dcb0b77375c57", "bytes": 8541723},
    "kerzen": {"sha256": "6cd797c410ca68bfe9625a979f3c1fdc7d235012b0179d8d278bf0995634e717", "bytes": 1648541},
}
PFAD = re.compile(r"/stimmung/(lagerfeuer|kamin|feuerschale|kerzen)\.mp4")
NEU_VERSUCH_S = 600                        # nach einem Fehler (kein Internet) frühestens wieder nach 10 Minuten
_sperre = threading.Lock()
_laeuft, _fehler, _geprueft = set(), {}, {}   # Variante -> Fehlertext/Zeit; geprüft: (mtime, Größe) der geprüften Datei


def datei(v):
    return os.path.join(ORDNER, v + ".mp4")


def vorhanden(v):
    """Liegt die Variante geprüft im Ordner? Die Summe wird einmal je Datei-Stand gerechnet (danach gemerkt)."""
    if v not in CLIPS:
        return False
    try:
        st = os.stat(datei(v))
    except OSError:
        return False
    marke = (st.st_mtime_ns, st.st_size)
    if _geprueft.get(v) == marke:
        return True
    if st.st_size != CLIPS[v]["bytes"] or _summe(datei(v)) != CLIPS[v]["sha256"]:
        try:
            os.remove(datei(v))                # verändert oder kaputt: weg damit, wird neu geladen
        except OSError:
            pass
        return False
    _geprueft[v] = marke
    return True


def _summe(pfad):
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for teil in iter(lambda: f.read(1 << 20), b""):
            h.update(teil)
    return h.hexdigest()


def _holen(v, oeffnen=urllib.request.urlopen):
    """Eine Variante laden: erst in eine .teil-Datei, Größe und Summe prüfen, dann an ihren Platz."""
    c = CLIPS[v]
    os.makedirs(ORDNER, exist_ok=True)
    tmp, h, n = datei(v) + ".teil", hashlib.sha256(), 0
    try:
        with oeffnen(urllib.request.Request(f"{QUELLE}/{v}.mp4", headers={"User-Agent": "SignageCast"}), timeout=60) as a, \
                open(tmp, "wb") as f:
            for block in iter(lambda: a.read(1 << 20), b""):
                n += len(block)
                if n > c["bytes"]:
                    raise RuntimeError("zu groß")
                h.update(block)
                f.write(block)
        if n != c["bytes"] or h.hexdigest() != c["sha256"]:
            raise RuntimeError("Prüfsumme falsch")
        os.replace(tmp, datei(v))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def anstossen(v, oeffnen=urllib.request.urlopen, warten=False):
    """Fehlt die Variante, im Hintergrund laden (höchstens ein Ladevorgang je Variante; nach Fehler Pause)."""
    if v not in CLIPS or vorhanden(v):
        return
    with _sperre:
        f = _fehler.get(v)
        if v in _laeuft or (f and time.time() - f[1] < NEU_VERSUCH_S):
            return
        _laeuft.add(v)

    def lauf():
        try:
            _holen(v, oeffnen)
            _fehler.pop(v, None)
        except Exception as x:
            _fehler[v] = (str(x)[:120], time.time())
        finally:
            with _sperre:
                _laeuft.discard(v)
    t = threading.Thread(target=lauf, daemon=True, name="stimmung-" + v)
    t.start()
    if warten:
        t.join()


def benutzt(layouts):
    """Varianten, die in diesen Layouts vorkommen (sortiert)."""
    return sorted({e["optionen"].get("variante") for l in layouts for e in l.get("elemente", [])
                   if e.get("typ") == "stimmung" and e["optionen"].get("variante") in CLIPS})


def zustand(layouts=()):
    """Für Verwaltung, Systemzustand und API: je Variante geladen / lädt / Fehler, dazu ob sie benutzt wird."""
    b = set(benutzt(layouts))
    return {v: {"geladen": vorhanden(v), "laedt": v in _laeuft, "fehler": (_fehler.get(v) or ("",))[0], "benutzt": v in b,
                "bytes": CLIPS[v]["bytes"]} for v in VARIANTEN}
