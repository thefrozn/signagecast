# SignageCast – Datendienst, Ding „Medien“ › Wiedergabe (seit 0.84): Auswertung der Wiedergabeberichte (wiedergabe.py).
#   GET  /api/wiedergabe            Summen je Datei; Filter von, bis (JJJJ-MM-TT), kanal, gruppe, datei (Teil des Namens
#                                   oder Kennung), schlagwort, art
#   GET  /api/wiedergabe/datei?h=…  wie oft lief eine Datei in den letzten 30 Tagen (aufgeklappte Zeile unter Medien › Dateien)
#   POST /api/wiedergabe/csv        dieselben Filter → einzelne Zeilen als CSV zum Herunterladen (über die Ablage)
# Teil des Datendienstes – die Importe aus den anderen Teilen stehen am Dateiende.
import csv, io, re, time

import gruppen as GR
import meldung as M
import wiedergabe as WG


def filter_aus(q):
    """Abfrage (dict mit Listen wie parse_qs oder einfachen Werten) -> (von_s, bis_s, kanaele, dateien, art, suche)."""
    w = lambda k: (q.get(k) or [""])[0] if isinstance(q.get(k), list) else str(q.get(k) or "")   # noqa: E731
    try:
        von, bis = WG.zeitraum(w("von"), w("bis"))
    except ValueError:
        raise M.Meldung("wg_zeitraum") from None
    kanaele = None
    if w("kanal"):
        kanaele = {w("kanal")}
    if w("gruppe"):
        g = set(GR.kanaele_von([w("gruppe")]))
        kanaele = g if kanaele is None else kanaele & g
    dateien = None
    if w("schlagwort"):
        sw = w("schlagwort").lower()
        dateien = [h for h, x in einst()["mediathek"]["dateien"].items() if sw in [t.lower() for t in x.get("tags") or []]]
    art = w("art") if w("art") in WG.ARTEN else None
    datei = w("datei").strip()
    if re.fullmatch(r"[0-9a-f]{16}", datei):
        dateien = [datei] if dateien is None or datei in dateien else []
        datei = ""
    return von, bis, kanaele, dateien, art, datei


def namen_auffrischen(liste):
    """Aktueller Name aus der Mediathek (umbenannte Dateien), Schlagwörter dazu."""
    kat = einst()["mediathek"]["dateien"]
    for x in liste:
        m = kat.get(x["datei"])
        if m:
            x["name"], x["schlagwoerter"] = m.get("name") or x["name"], m.get("tags") or []
    return liste


class WiedergabeRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_wiedergabe(self, pfad, q):
        von, bis, kanaele, dateien, art, suche = filter_aus(q)
        t0 = time.time()
        liste = namen_auffrischen(WG.auswerten(von, bis, kanaele, dateien, art))
        if suche:                                  # im aktuellen Namen suchen (umbenannte Dateien)
            liste = [x for x in liste if suche.lower() in (x["name"] or "").lower()]
        wg = einst()["wiedergabe"]
        return self.antwort(200, {"ok": True, "an": wg["an"], "tage": wg["tage"], "von": von, "bis": bis, "summen": liste,
                                  "anzahl": sum(x["anzahl"] for x in liste), "ms": int((time.time() - t0) * 1000)})

    def get_wiedergabe_datei(self, pfad, q):
        h = (q.get("h") or [""])[0]
        if not re.fullmatch(r"[0-9a-f]{16}", h):
            return self.antwort(400, {"ok": False})
        return self.antwort(200, {"ok": True, "anzahl_30_tage": WG.anzahl(h, 30), "an": einst()["wiedergabe"]["an"]})

    def post_wiedergabe_csv(self, p, d):
        von, bis, kanaele, dateien, art, suche = filter_aus(d)
        namen = {t["id"]: t["name"] for t in einst()["fernseher"]}
        geraete = {g["id"]: g.get("name") or g["id"] for g in PL.daten["geraete"]}
        puffer = io.StringIO()
        w = csv.writer(puffer, delimiter=";")
        w.writerow(["start", "kanal", "geraet", "datei", "name", "art", "dauer_s", "vollstaendig"])
        kat = einst()["mediathek"]["dateien"]
        for z in WG.zeilen(von, bis, kanaele, dateien, art):
            z["name"] = (kat.get(z["datei"]) or {}).get("name") or z["name"]
            if suche and suche.lower() not in (z["name"] or "").lower():
                continue
            w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(z["zeit"])), namen.get(z["kanal"], z["kanal"]),
                        geraete.get(z["geraet"], z["geraet"]), z["datei"], z["name"], z["art"], z["dauer"], "ja" if z["voll"] else "nein"])
        name = time.strftime("wiedergabe-%Y-%m-%d.csv")
        return {"id": ablegen(name, "text/csv", puffer.getvalue()), "name": name}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/wiedergabe'], 0, 'get_wiedergabe'),
    ('GET', 'exakt', ['/api/wiedergabe/datei'], 0, 'get_wiedergabe_datei'),
    ('POST', 'exakt', ['/api/wiedergabe/csv'], 0, 'post_wiedergabe_csv'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
import player as PL   # noqa: E402
from api_system import ablegen   # noqa: E402
from kern import einst   # noqa: E402
