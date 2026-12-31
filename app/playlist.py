# Playlists (seit 0.73): Ein Ordner unter Medien › Playlists (intern weiter „galerie“, damit Layouts, Hintergründe,
# Speicherort-Abgleich und Sicherung ohne Umzug weiterlaufen) ist eine Playlist. Zwei Arten:
#   fest   eigene Reihenfolge von Dateien (Bilder, PDFs, seit 0.73 auch Videos aus der Mediathek) – wie die Galerie bisher
#   auto   alle Dateien der Mediathek mit einem Schlagwort, sortiert nach Name, neueste zuerst oder zufällig
# Je Eintrag (nur „fest“) optional: dauer_s (Bild/PDF-Seite; Videos laufen immer ihre eigene Länge), Zeitraum ab/bis,
# Wochentage (0 = Montag … 6 = Sonntag) und Uhrzeit von/bis_uhr (über Mitternacht erlaubt). Ein Eintrag läuft nur, wenn
# die Datei in der Mediathek gültig ist UND der Eintrag passt. Dauer ohne Angabe: die der Playlist (dauer.bild/dauer.pdf),
# sonst die Sekunden des Bausteins (wie bei der Galerie bisher). Der Server löst die Playlist auf, TV und Pi bekommen nur
# die fertige Liste (Folien mit Adresse, Dauer d, Video v).
import re, time

import layouts as L
from meldung import Meldung

ARTEN = ("fest", "auto")
REIHENFOLGEN = ("name", "neu", "zufall")
UHR = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
TAG = re.compile(r"[0-9a-zäöüß][0-9a-zäöüß_-]{0,29}")
MIN_S, MAX_S = 3, 3600


def _sekunden(w):
    if w in (None, "", 0, "0"):
        return None
    try:
        return max(MIN_S, min(MAX_S, int(w)))
    except (TypeError, ValueError):
        raise Meldung("pl_dauer") from None


def ordner_pruefen(o, alt=None):
    """Zusatzfelder einer Playlist (Einstellungen galerie.ordner[]) prüfen -> dict mit art, schlagwort, reihenfolge, dauer."""
    alt = alt or {}
    art = o.get("art", alt.get("art", "fest"))
    art = art if art in ARTEN else "fest"
    sw = str(o.get("schlagwort", alt.get("schlagwort", "")) or "").strip().lstrip("#").lower()
    if sw and not TAG.fullmatch(sw):
        raise Meldung("pl_schlagwort")
    if art == "auto" and not sw:
        raise Meldung("pl_schlagwort")
    rf = o.get("reihenfolge", alt.get("reihenfolge", "name"))
    d = o.get("dauer", alt.get("dauer")) or {}
    ersatz = str(o.get("ersatz", alt.get("ersatz", "")) or "")          # seit 0.74: läuft gerade nichts, diese Playlist
    if ersatz and not re.fullmatch(r"[a-z0-9]{2,12}", ersatz):
        ersatz = ""
    return {"art": art, "schlagwort": sw, "reihenfolge": rf if rf in REIHENFOLGEN else "name",
            "dauer": {k: _sekunden(d.get(k)) for k in ("bild", "pdf") if _sekunden(d.get(k))}, "ersatz": ersatz}


def eintrag_pruefen(d):
    """Einstellungen eines Eintrags (fest) prüfen -> dict (nur gesetzte Felder)."""
    aus = {}
    s = _sekunden(d.get("dauer_s"))
    if s:
        aus["dauer_s"] = s
    try:
        ab, bis = L._zeitpunkt(d.get("ab")), L._zeitpunkt(d.get("bis"))
    except Meldung:
        raise Meldung("mt_zeitraum") from None
    if ab and bis and bis[:len(ab)] < ab:
        raise Meldung("mt_zeitraum")
    if ab:
        aus["ab"] = ab
    if bis:
        aus["bis"] = bis
    tage = sorted({int(t) for t in (d.get("tage") or []) if str(t).isdigit() and 0 <= int(t) <= 6})
    if tage and len(tage) < 7:
        aus["tage"] = tage
    von, bu = str(d.get("von") or "").strip(), str(d.get("bis_uhr") or "").strip()
    if bool(von) != bool(bu) or (von and (not UHR.fullmatch(von) or not UHR.fullmatch(bu) or von == bu)):
        raise Meldung("pl_uhrzeit")
    if von:
        aus["von"], aus["bis_uhr"] = von, bu
    return aus


def laeuft(e, jetzt=None):
    """Passt der Eintrag jetzt (Zeitraum, Wochentag, Uhrzeit)? jetzt = time.struct_time (Ortszeit)."""
    jetzt = jetzt or time.localtime()
    if (e.get("tage") or e.get("von")) and L.UHR_UNBEKANNT():   # seit 0.98 (Inselbetrieb)
        return False
    if (e.get("ab") or e.get("bis")) and not L.im_zeitraum(e, time.strftime("%Y-%m-%dT%H:%M", jetzt)):
        return False
    if e.get("tage") and jetzt.tm_wday not in e["tage"]:
        return False
    if e.get("von"):
        hm = time.strftime("%H:%M", jetzt)
        von, bis = e["von"], e["bis_uhr"]
        if (von <= hm < bis) if von < bis else not (bis <= hm < von):    # über Mitternacht: 22:00–06:00
            return True
        return False
    return True


def dauer(e, ordner, art=None):
    """Dauer einer Folie in Sekunden oder None (dann die des Bausteins)."""
    art = art or e.get("art")
    if art == "video":
        return e.get("laenge_s") or None
    return e.get("dauer_s") or (ordner.get("dauer") or {}).get("bild" if art == "bild" else "pdf")


def sortieren(zeilen, reihenfolge):
    """Automatische Playlist: Dateien (dicts mit name, zeit, id) sortieren; „zufall“ mischt erst die TV-Seite (gleich überall)."""
    if reihenfolge == "neu":
        return sorted(zeilen, key=lambda r: (-r["zeit"], r["id"]))
    return sorted(zeilen, key=lambda r: (r["name"].casefold(), r["id"]))
