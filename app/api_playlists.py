# SignageCast – Datendienst, Ding „Medien“ › Playlists (seit 0.73): löst Playlists für die TV-Seite, die Offline-Kopie und
# die Verwaltung auf. Eine Playlist ist ein Ordner unter galerie.ordner (Daten in DATEN/galerie, siehe app/galerie.py und
# app/playlist.py): „fest“ = eigene Einträge, „auto“ = alle Dateien der Mediathek mit einem Schlagwort.
# Teil des Datendienstes – die Importe aus den anderen Teilen stehen am Dateiende.
import hashlib, json, threading, time

import mediathek as MT
import playlist as PLY

_auto_cache, _auto_sperre = {}, threading.Lock()
AUTO_CACHE_S = 15                                   # Katalog höchstens alle 15 s neu lesen (daten.json fragt oft)


def pl_ordner(oid):
    return next((o for o in einst()["galerie"]["ordner"] if o["id"] == oid), None)


def pl_folien(oid, ok=None, alle=False, ersatz=True):
    """Folien einer Playlist (siehe galerie.Galerie.folien); alle = ohne Gültigkeit und Zeitregel (Offline-Kopie).
    Läuft gerade nichts, die Folien der Ersatz-Playlist (seit 0.74, eine Stufe – kein Kreis möglich)."""
    o = pl_ordner(oid) or {}
    f = GALERIE.folien(oid, ok, o, alle=alle) if o.get("art") != "auto" else _auto_folien(o, None if alle else ok)
    if not f and ersatz and not alle and o.get("ersatz") and o["ersatz"] != oid and pl_ordner(o["ersatz"]):
        return pl_folien(o["ersatz"], ok, ersatz=False)
    return f


def pl_medien(oid, ok=None):
    """Seit 0.74: Playlist als eigene Medien des Videofensters (Bild mit Dauer, Video ganz) – Format wie e["medien"]."""
    return [{"id": f"pl{i}", "name": f["n"], "art": "video" if f.get("v") else "bild", "url": "/" + f["u"],
             "dauer_s": f.get("d") or 10} for i, f in enumerate(pl_folien(oid, ok))]


def pl_zeitleiste(oid, tage=14, schritt_min=30):
    """Seit 0.74: wie viele Einträge laufen in den nächsten Tagen – je Tag eine Zeile mit einem Wert je schritt_min.
    Ohne Ersatz-Playlist (Lücken sollen sichtbar sein); gerechnet mit Ortszeit des Servers."""
    o = pl_ordner(oid) or {}
    meta = einst()["mediathek"]["dateien"]
    if o.get("art") == "auto":
        sw = o.get("schlagwort")
        posten = [({}, r["id"]) for r in _katalog() if sw and sw in r.get("tags", [])]
    else:
        posten = [(e, e["id"]) for e in GALERIE.liste(oid)]
    import datetime as _dt
    heute, aus = _dt.date.today(), []
    for tag in range(tage):
        d, werte = heute + _dt.timedelta(days=tag), []
        for s in range(0, 24 * 60, schritt_min):
            mitte = _dt.datetime.combine(d, _dt.time()) + _dt.timedelta(minutes=s + schritt_min / 2)   # Uhrzeit vor Ort
            t, ts = mitte.timetuple(), mitte.strftime("%Y-%m-%dT%H:%M")
            werte.append(sum(1 for e, h in posten if MT.gueltig(meta, h, ts) and PLY.laeuft(e, t)))
        aus.append({"datum": d.isoformat(), "werte": werte})
    return {"schritt_min": schritt_min, "tage": aus, "eintraege": len(posten), "ersatz": o.get("ersatz", "")}


def pl_stand(oid, ok=None, folien=None):
    """Fingerabdruck der aktuellen Folien – die TV-Seite lädt die Liste nur neu, wenn er sich ändert."""
    o = pl_ordner(oid) or {}
    folien = pl_folien(oid, ok) if folien is None else folien
    roh = json.dumps([o.get("art"), o.get("reihenfolge")] + [(f["u"], f["n"], f.get("d"), f.get("v")) for f in folien])
    return hashlib.sha1(roh.encode()).hexdigest()[:10]


def pl_antwort(oid, ok):
    """Antwort von /galerie/ordner/<id>.json für die TV-Seite."""
    o, folien = pl_ordner(oid) or {}, pl_folien(oid, ok)      # einmal berechnen (Audit P7)
    return dict({"ok": True, "stand": pl_stand(oid, ok, folien), "folien": folien},
                **({"zufall": True} if o.get("art") == "auto" and o.get("reihenfolge") == "zufall" else {}))


def _katalog():
    with _auto_sperre:
        c = _auto_cache.get("k")
        if c and time.time() - c[0] < AUTO_CACHE_S and c[1] is einst():
            return c[2]
        k = mt_katalog()["dateien"]
        _auto_cache["k"] = (time.time(), einst(), k)
        return k


def _auto_folien(o, ok):
    sw = o.get("schlagwort")
    zeilen = [r for r in _katalog() if sw and sw in r.get("tags", []) and (not ok or ok(r["id"]))]
    medien = {m["datei"][:16]: m for m in einst()["medien"]}
    aus = []
    for i, r in enumerate(PLY.sortieren(zeilen, o.get("reihenfolge", "name"))):
        h, basis = r["id"], {"n": r["name"], "z": r["zeit"], "i": i}
        m, g = medien.get(h), None if h in medien else GALERIE.eintrag(h)
        if m and m["art"] == "video":
            aus.append(dict(basis, u=f"medien/{m['datei']}", v=1, d=m["dauer_s"]))
            continue
        d = PLY.dauer({}, o, "bild" if r["art"] == "bild" else "pdf")
        extra = {"d": d} if d else {}
        if m:
            aus.append(dict(basis, u=f"medien/{m['datei']}", **extra))
        elif g and g["art"] == "pdf":
            aus += [dict(basis, u=f"galerie/{h}/{n}.jpg", **({"h": f"galerie/{h}/{n}.hd.jpg"} if g.get("hd") else {}), **extra)
                    for n in range(1, g["seiten"] + 1)]
        elif g:
            aus.append(dict(basis, u=f"galerie/{g['datei']}", **({"h": f"galerie/{h}.hd.jpg"} if g.get("hd") else {}), **extra))
        elif r.get("pdf") and r.get("seiten"):
            aus += [dict(basis, u=f"pdf/{h}/{n}.jpg", **extra) for n in range(1, r["seiten"] + 1)]
    return aus


def pl_pfad(u):
    """Datei auf dem Server zu einer Folien-Adresse (galerie/…, medien/…, pdf/…) – für die Offline-Kopie."""
    import os
    for vorne, ordner in (("galerie/", GALERIE.dateien), ("medien/", MEDIEN), ("pdf/", PDF_ORDNER)):
        if u.startswith(vorne):
            return os.path.join(ordner, u[len(vorne):])
    return None


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_medien import GALERIE, MEDIEN, PDF_ORDNER, mt_katalog   # noqa: E402
from kern import einst                                           # noqa: E402
