# SignageCast – Datendienst, Ding „Kanäle“ › Gruppen (seit 0.82). Daten und Regeln in gruppen.py; hier die Routen der
# Verwaltungs-API:
#   GET  /api/gruppen          Liste (mit Kopf X-SignageCast-Gruppen von der Verwaltung 19090: nur diese – ein auf Kanäle
#                              oder Gruppen beschränkter Zugang sieht fremde Gruppen nicht)
#   POST /api/gruppen          {"aktion": "neu"|"aendern"|"loeschen", "id", "name", "kanaele"} – nur Rolle „verwalten“
#   POST /api/gruppen/sammel   Sammelaktion {"gruppe", "art": layout|zeitplan|video|ton, Werte…, "vorschau": true|false}:
#                              schreibt die Werte in JEDEN Kanal der Gruppe (über denselben Weg wie das Speichern eines
#                              Kanals); danach gilt wie bisher die Einstellung am einzelnen Kanal – nichts wird vererbt.
# Teil des Datendienstes – die Importe aus den anderen Teilen stehen am Dateiende.
import copy

import gruppen as GR
import konten as KO
import meldung as M

# Sammelaktionen: Art -> Felder des Kanals, die sie setzen darf (nur die mitgeschickten werden gesetzt)
SAMMEL = {"layout": ("layout",), "zeitplan": ("zeitplan",), "video": ("video_quelle", "medien_playlist", "medien_alle"),
          "ton": ("ton", "radio_sender", "lautstaerke")}


def sichtbar(handler):
    """Gruppen, die der Zugang sehen darf: alle – oder nur die aus X-SignageCast-Gruppen (gesetzt von der Verwaltung)."""
    kopf = handler.headers.get("X-SignageCast-Gruppen")
    alle = GR.liste()
    if kopf is None:
        return alle
    eigen = {x for x in kopf.split(",") if x}
    return [g for g in alle if g["id"] in eigen]


def wert_pruefen(w, e):
    """Werte einer Sammelaktion vorher prüfen – die Prüfung der Einstellungen würde Unbekanntes still ersetzen, und eine
    Sammelaktion soll nie etwas anderes schreiben als gewählt."""
    layouts = {l["id"] for l in e["layouts"]}
    fehler = None
    if "layout" in w and w["layout"] not in layouts:
        fehler = "layout"
    elif "zeitplan" in w and (not isinstance(w["zeitplan"], list) or len(w["zeitplan"]) > 50 or any(
            not isinstance(z, dict) or z.get("layout") not in layouts | {"schwarz"} or not all(
                isinstance(z.get(k), str) and len(z[k]) == 5 and z[k][2] == ":" for k in ("von", "bis")) for z in w["zeitplan"])):
        fehler = "zeitplan"
    elif "video_quelle" in w and w["video_quelle"] not in ("youtube", "medien", "gemischt"):
        fehler = "video_quelle"
    elif "medien_playlist" in w and w["medien_playlist"] not in {o["id"] for o in e["galerie"]["ordner"]} | {""}:
        fehler = "medien_playlist"
    elif "medien_alle" in w and not (isinstance(w["medien_alle"], int) and 1 <= w["medien_alle"] <= 20):
        fehler = "medien_alle"
    elif "ton" in w and w["ton"] not in ("aus", "radio", "tiere"):
        fehler = "ton"
    elif "radio_sender" in w and w["radio_sender"] not in {s["id"] for s in e["radio"]["sender"]} | {""}:
        fehler = "radio_sender"
    elif "lautstaerke" in w and not (isinstance(w["lautstaerke"], int) and 0 <= w["lautstaerke"] <= 100):
        fehler = "lautstaerke"
    if fehler:
        raise M.Meldung("gr_wert", feld=fehler)


def gruppen_kanaele(g):
    """Die Kanäle einer Gruppe, die es gibt (in der Reihenfolge der Kanäle)."""
    return [t["id"] for t in einst()["fernseher"] if t["id"] in g["kanaele"]]


class GruppenRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_gruppen(self, pfad, q):
        eingeschraenkt = self.headers.get("X-SignageCast-Gruppen") is not None
        aus = []
        for g in sichtbar(self):
            x = dict(g, kanaele=gruppen_kanaele(g))
            if not eingeschraenkt:                    # Verwendung für Rechte: nur, wer alle Gruppen sieht
                x["zugaenge"] = KO.gruppe_verwendet(g["id"])
            aus.append(x)
        # nur_eigene: der Zugang ist auf Kanäle/Gruppen beschränkt – die Liste sind seine Gruppen (die Verwaltung rechnet
        # daraus seine Kanäle zum Anzeigen; geprüft wird in 19090)
        return self.antwort(200, {"ok": True, "gruppen": aus, "bereit": DB.aktiv(), "nur_eigene": eingeschraenkt})

    def post_gruppen(self, p, d):
        a = d.get("aktion")
        if a in ("neu", "aendern"):
            g = GR.speichern(str(d.get("id") or "") if a == "aendern" else "", d.get("name"), d.get("kanaele") or [],
                             [t["id"] for t in einst()["fernseher"]])
        elif a == "loeschen":
            # Zugänge behalten die Kennung: sie gilt dann als leer (weniger Rechte) – nie als „alle Kanäle“
            g = GR.loeschen(str(d.get("id") or ""))
        else:
            raise M.Meldung("gr_unbekannt")
        self.protokoll_detail = {"text": g["name"], "aktion": "gruppe_" + a, "dinge": ["gruppe:" + g["id"]]}
        return {"gruppe": g, "gruppen": [dict(x, kanaele=gruppen_kanaele(x)) for x in GR.liste()]}

    def post_gruppen_sammel(self, p, d):
        g = GR.gruppe(str(d.get("gruppe") or ""))
        if not g:
            raise M.Meldung("gr_unbekannt")
        art = d.get("art")
        if art not in SAMMEL:
            raise M.Meldung("gr_art")
        ziel = gruppen_kanaele(g)
        if not ziel:
            raise M.Meldung("gr_leer")
        werte = {k: d[k] for k in SAMMEL[art] if k in d}
        if not werte:
            raise M.Meldung("gr_art")
        wert_pruefen(werte, einst())
        if d.get("vorschau"):
            return {"kanaele": ziel, "anzahl": len(ziel)}
        liste = copy.deepcopy(einst()["fernseher"])
        for t in liste:
            if t["id"] in ziel:
                t.update(copy.deepcopy(werte))
        erg = self.post_einstellungen("/api/einstellungen", {"fernseher": liste})   # prüft und speichert wie ein Kanal
        dinge = (self.protokoll_detail or {}).get("dinge") or []
        self.protokoll_detail = {"text": f"{g['name']}: {art} → {len(ziel)}", "aktion": "gruppe_sammel",
                                 "dinge": ["gruppe:" + g["id"]] + dinge}
        return dict(erg, kanaele=ziel, anzahl=len(ziel))


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/gruppen'], 0, 'get_gruppen'),
    ('POST', 'exakt', ['/api/gruppen'], 0, 'post_gruppen'),
    ('POST', 'exakt', ['/api/gruppen/sammel'], 0, 'post_gruppen_sammel'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
import datenbank as DB   # noqa: E402
from kern import einst   # noqa: E402
