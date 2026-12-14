# SignageCast – Wiedergabeberichte (seit 0.84): was wann wo lief – Playlist-Einträge, Dateien im Videofenster und
# Einspieler, je Zeile Kanal, Gerät, Datei, Start, Dauer und ob vollständig. NICHT erfasst: Live-Videos, Radio,
# Durchsagen, Aufrufe (die TV-Seite meldet sie gar nicht).
#
# Wer meldet: die TV-Seite selbst – im Streammodus die der Render-Kette (Gerät „Videostream“, je Kanal), im Direktmodus
# die auf dem Gerät: Raspberry Pi/PC über ihren Agenten (puffert auch offline auf der Datenpartition und liefert nach),
# Browser-Geräte über ihren Anzeige-Schlüssel (puffern im Browser). Kanal und Gerät setzt immer der Server aus der
# Anmeldung, nie die Meldung.
# Schreiben gebündelt: aufnehmen() legt nur in einen Puffer im Speicher, schleife() schreibt alle 30 s in EINER
# Transaktion – die Wiedergabe wartet nie auf die Datenbank. Aufbewahrung einstellbar (Standard 90 Tage), nachts gelöscht.
# Einstellungen: einstellungen.json › wiedergabe {an, tage}; standardmäßig an.
import re, threading, time

import datenbank as DB

ARTEN = ("playlist", "video", "einspieler")
VIDEOSTREAM = "Videostream"
PUFFER_HOECHSTENS = 20000           # Zeilen im Speicher, falls die Datenbank klemmt (danach werden neue verworfen)
JE_MELDUNG = 200                    # Zeilen je Meldung (Seite und Agent schicken höchstens so viele)
JE_MINUTE = 200                     # höchstens so viele Zeilen je Gerät und Minute (echt: 6–20; Bremse gegen volle Platte)
FRUEHERE_HOECHSTENS = 10            # gemerkte frühere Kanäle je Gerät
DATEI = re.compile(r"[0-9a-f]{16}|einspieler:[a-z0-9]{2,12}|medium:[a-z0-9-]{1,24}")
_sperre = threading.Lock()
_schreib_sperre = threading.Lock()  # immer nur EIN schreiben() zugleich (sonst Doppelte und Verlust)
_puffer = []
_minute = {}                        # (Gerät, Kanal) -> (Minute, Zeilen) für JE_MINUTE
_frueher = {}                       # Gerät -> Kanäle, die es seit dem Start des Dienstes hatte (Kanal zur Zeit der Wiedergabe)
zustand = {"geschrieben": 0, "verworfen": 0, "fehler": ""}


def _gueltig(x, jetzt, tage=40):
    """Eine Meldung der TV-Seite prüfen -> (zeit, datei, name, art, dauer, voll, kanal-der-meldung) oder None."""
    if not isinstance(x, dict):
        return None
    datei, art = x.get("d"), x.get("a")
    if not isinstance(datei, str) or not DATEI.fullmatch(datei) or art not in ARTEN:
        return None
    try:
        start, dauer = int(x.get("s")), float(x.get("t"))
    except (TypeError, ValueError):
        return None
    if not (jetzt - min(40, tage) * 86400 < start <= jetzt + 300) or not (0 <= dauer <= 86400):
        return None                             # älter als die Aufbewahrung (höchstens 40 Tage nachgeliefert) oder Zukunft
    name = x.get("n") if isinstance(x.get("n"), str) else ""
    name = "".join(c for c in name if ord(c) >= 32)[:80]
    k = x.get("k") if isinstance(x.get("k"), str) else ""
    return start, datei, name, art, round(dauer, 1), 1 if x.get("v") is True else 0, k


def aufnehmen(eintraege, kanal, geraet, an=True, tage=90, kanaele=None, sofort=False):
    """Meldungen eines Kanals/Geräts in den Puffer. -> Anzahl angenommen (ungültige still verworfen) oder None, wenn das
    Gerät gebremst ist (über JE_MINUTE) – dann nimmt es nichts und der Absender behält alles für später.
    kanaele: vorhandene Kanäle. Der Kanal der Meldung (k, zur Zeit der Wiedergabe) gilt nur, wenn es ihn gibt UND das Gerät
    ihn hatte (jetzt oder früher seit dem Start des Dienstes) – sonst der aktuelle. Ein Gerät kann so keinem fremden Kanal
    etwas zuschreiben.
    sofort: gleich in die Datenbank (Geräte löschen ihre Kopie, sobald der Server bestätigt – ein Neustart oder Absturz
    des Dienstes darf dann nichts verlieren). Gebündelt bleibt es: höchstens eine Meldung je Gerät und Minute."""
    if not an or not isinstance(eintraege, list):
        return 0
    jetzt = time.time()
    with _sperre:
        eigene = set(_frueher.get(geraet, ())) if kanaele else set()
        if kanaele and kanal:
            liste = [x for x in _frueher.get(geraet, []) if x != kanal] + [kanal]
            _frueher[geraet] = liste[-FRUEHERE_HOECHSTENS:]
            if len(_frueher) > 5000:
                _frueher.clear()
    neu = []
    for x in eintraege[:JE_MELDUNG]:
        z = _gueltig(x, jetzt, tage)
        if z:
            k = z[6] if kanaele and z[6] in kanaele and z[6] in eigene else kanal
            neu.append((z[0], str(k)[:12], str(geraet)[:40], z[1], z[2], z[3], z[4], z[5]))
    minute = int(jetzt // 60)
    with _sperre:
        schluessel = (geraet, kanal)                # je Gerät (Videostream: je Kanal)
        m, n = _minute.get(schluessel, (minute, 0))
        n = n if m == minute else 0
        if n + len(neu) > JE_MINUTE:
            zustand["gebremst"] = zustand.get("gebremst", 0) + 1
            return None
        _minute[schluessel] = (minute, n + len(neu))
        if len(_minute) > 500:                      # alte Minuten vergessen
            for g in [g for g, (mm, _) in _minute.items() if mm != minute]:
                _minute.pop(g, None)
        platz = PUFFER_HOECHSTENS - len(_puffer)
        if len(neu) > platz:
            zustand["verworfen"] += len(neu) - max(platz, 0)
            neu = neu[:max(platz, 0)]
        _puffer.extend(neu)
    if sofort and neu:
        schreiben()
        if DB.aktiv():                              # nicht geschrieben (z. B. Platte voll): nicht bestätigen, sonst löscht
            ids = {id(z) for z in neu}              # das Gerät seine Kopie – wie gebremst, es schickt sie später (Audit D6)
            with _schreib_sperre, _sperre:          # nie zwischen Lesen und Löschen eines anderen schreiben()
                rest = [z for z in _puffer if id(z) not in ids]
                if len(rest) < len(_puffer):
                    _puffer[:] = rest
                    m, n = _minute.get(schluessel, (minute, 0))
                    _minute[schluessel] = (m, max(0, n - len(neu)))
                    return None
    return len(neu)


def schreiben():
    """Puffer in die Datenbank (eine Transaktion). Scheitert es, bleibt der Puffer für den nächsten Versuch.
    Nur einer zugleich (_schreib_sperre): Schleife, Auswertungen und Geräte-Meldungen (sofort) laufen in eigenen Threads."""
    with _schreib_sperre:
        with _sperre:
            zeilen = list(_puffer)
        if not zeilen or not DB.aktiv():
            return 0
        try:
            DB.wiedergabe_schreiben(zeilen)
        except DB.FEHLER as f:
            zustand["fehler"] = str(f)[:200]
            return 0
        with _sperre:
            del _puffer[:len(zeilen)]         # nur schreiben() nimmt vorne weg – unter _schreib_sperre also genau diese
        zustand["geschrieben"] += len(zeilen)   # Zählung ebenfalls unter der Sperre
        zustand["fehler"] = ""
        return len(zeilen)


def aufraeumen(tage):
    """Ältere Zeilen als die Aufbewahrung löschen. -> Anzahl."""
    if not DB.aktiv():
        return 0
    try:
        return DB.wiedergabe_loeschen_vor(time.time() - int(tage) * 86400)
    except DB.FEHLER:
        return 0


def schleife(einst):
    """Alle 30 s schreiben, einmal je Nacht (gegen 3 Uhr) aufräumen. einst() -> Einstellungen."""
    erledigt = None
    while True:
        time.sleep(30)
        schreiben()
        heute = time.strftime("%Y-%m-%d")
        if time.localtime().tm_hour == 3 and erledigt != heute:
            erledigt = heute
            aufraeumen(einst()["wiedergabe"]["tage"])


# ---------- Auswertung ----------
def zeitraum(von, bis):
    """'YYYY-MM-DD' (Ortszeit) -> (von_s, bis_s); bis einschließlich. Ohne Angaben: die letzten 30 Tage."""
    def tag(s):
        return time.mktime(time.strptime(s, "%Y-%m-%d"))
    jetzt = time.time()
    try:
        b = tag(bis) + 86400 if bis else jetzt + 1
        v = tag(von) if von else b - 30 * 86400
    except (TypeError, ValueError):
        raise ValueError("Zeitraum: JJJJ-MM-TT") from None
    return int(v), int(b)


def auswerten(von_s, bis_s, kanaele=None, dateien=None, art=None, suche=""):
    """Summen je Datei (meistgespielt zuerst); suche: Teil des Namens (Groß/klein egal)."""
    schreiben()                                     # was im Puffer steht, gehört schon dazu
    if not DB.aktiv():
        return []
    aus = [{"datei": d, "name": n, "art": a, "anzahl": c, "dauer_s": round(t or 0, 1), "vollstaendig": v, "zuletzt": z}
           for d, n, a, c, t, v, z in DB.wiedergabe_summen(von_s, bis_s, kanaele, dateien, art)]
    if suche:
        s = suche.lower()
        aus = [x for x in aus if s in (x["name"] or "").lower() or s == x["datei"]]
    return aus


def zeilen(von_s, bis_s, kanaele=None, dateien=None, art=None, hoechstens=100000):
    schreiben()
    if not DB.aktiv():
        return []
    return [dict(zip(DB.WG_SPALTEN, z)) for z in DB.wiedergabe_zeilen(von_s, bis_s, kanaele, dateien, art, hoechstens)]


def anzahl(datei, tage=30):
    schreiben()
    return DB.wiedergabe_anzahl(datei, time.time() - tage * 86400) if DB.aktiv() else 0
