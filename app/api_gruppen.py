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
import layouts as L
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
    Sammelaktion soll nie etwas anderes schreiben als gewählt. Falsche Typen (Liste, Objekt, true als Zahl) → gr_wert."""
    layouts = {l["id"] for l in e["layouts"]}
    text = lambda x, erlaubt: isinstance(x, str) and x in erlaubt                     # noqa: E731
    zahl = lambda x, a, b: isinstance(x, int) and not isinstance(x, bool) and a <= x <= b   # noqa: E731
    zeit = lambda x: isinstance(x, str) and len(x) == 5 and x[2] == ":"                # noqa: E731
    pruef = {
        "layout": lambda x: text(x, layouts),
        "zeitplan": lambda x: isinstance(x, list) and len(x) <= L.ZEITPLAN_MAX and all(   # sonst still gekürzt (B17)
            isinstance(z, dict) and text(z.get("layout"), layouts | {"schwarz"}) and zeit(z.get("von")) and zeit(z.get("bis")) for z in x),
        "video_quelle": lambda x: text(x, {"youtube", "medien", "gemischt"}),
        "medien_playlist": lambda x: text(x, {o["id"] for o in e["galerie"]["ordner"]} | {""}),
        "medien_alle": lambda x: zahl(x, 1, 20),
        "ton": lambda x: text(x, {"aus", "radio", "tiere"}),
        "radio_sender": lambda x: text(x, {s["id"] for s in e["radio"]["sender"]} | {""}),
        "lautstaerke": lambda x: zahl(x, 0, 100),
    }
    for feld, wert in w.items():
        if not pruef[feld](wert):
            raise M.Meldung("gr_wert", feld=feld)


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
