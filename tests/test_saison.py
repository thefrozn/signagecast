# Tests für 0.95: Schneefall am Layout, Baustein „Saison-Deko“, Zeitraum „jedes Jahr“, Vorlage „Feiertage“.
import copy, datetime, json, os, re, sys, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, os.path.join(WURZEL, "app"))
import layouts as L          # noqa: E402
import quellen as Q          # noqa: E402
from meldung import Meldung  # noqa: E402


def lesen(*teile):
    with open(os.path.join(WURZEL, *teile), encoding="utf-8") as f:
        return f.read()


def deko(**o):
    return {"id": "d", "typ": "saisondeko", "x": 0, "y": 0, "w": 10, "h": 3, "optionen": o}


class Schneefall(unittest.TestCase):
    def test_aus_ist_voreinstellung(self):
        l = L.pruefe_layout({"id": "x1", "elemente": []})
        self.assertNotIn("schneefall", l)
        for w in (None, {}, "aus", {"stufe": "aus"}):
            self.assertNotIn("schneefall", L.pruefe_layout({"id": "x1", "schneefall": w, "elemente": []}))
        for v in L.vorlagen("de"):
            if v["id"] != "feiertage":
                self.assertNotIn("schneefall", v, v["id"])                  # nie von selbst in anderen Layouts

    def test_stufen(self):
        l = L.pruefe_layout({"id": "x1", "schneefall": {"stufe": "dicht", "nur_bei_schnee": 1}, "elemente": []})
        self.assertEqual(l["schneefall"], {"stufe": "dicht", "nur_bei_schnee": True})
        for falsch in ({"stufe": "sturm"}, "leicht", {"stufe": ""}):
            with self.assertRaises(Meldung):
                L.pruefe_layout({"id": "x1", "schneefall": falsch, "elemente": []})

    def test_obergrenzen_je_stufe_und_geraet(self):
        js = lesen("www", "partikel.js")
        self.assertIn("const GRENZE = ARM ? 150 : 400;", js)                  # bestehende Gesamtgrenze gilt weiter
        self.assertIn("const SCHNEE = ARM ? { leicht: 60, dicht: 120 } : { leicht: 120, dicht: 250 };", js)
        self.assertIn("q.bestand = SCHNEE[o.stufe];", js)
        self.assertIn("teilchen.length < GRENZE", js[js.index("if (A.kreislauf) {"):])
        self.assertIn("q.hoechst = SCHNEE.leicht;", js)                       # Feuerwerk: dieselben Grenzen
        self.assertIn("if (!SCHNEE[o.stufe]) return null;", js)

    def test_pi_an_der_offline_kopie_erkannt(self):
        """Chromium meldet auf dem Pi im User-Agent „x86_64“ – der Pi zeigt immer 127.0.0.1:8891 (Offline-Kopie)."""
        js = lesen("www", "partikel.js")
        self.assertIn('const PI = loc.hostname === "127.0.0.1" && loc.port === "8891";', js)
        self.assertIn("i.test(ua) || PI;", js)
        self.assertIn('OFFLINE_PORT = int(os.environ.get("SC_OFFLINE_PORT", "8891"))', lesen("player", "agent", "offline.py"))

    def test_ruhig_ohne_aufleuchten(self):
        js = lesen("www", "partikel.js")
        a = js.index("    schnee:  {"); b = js.index("    feuerwerk:")
        schnee = js[a:b]
        self.assertIn('mischen: "source-over", flackern: false', schnee)
        self.assertNotIn("lighter", schnee)
        self.assertEqual(schnee.count("anteil:"), 3)                          # drei Tiefen
        fw = js[b:js.index("  };", b)]
        self.assertIn("flackern: false", fw)
        # Feuerwerk: ein Bukett alle 2,4–4 s – weit unter 3 Wechseln je Sekunde
        self.assertIn("q.warten = 2.4 + q.rand() * 1.6;", js)

    def test_nur_wenn_es_schneit(self):
        js = lesen("www", "seite.js")
        f = js[js.index("function schnee(layout)"):js.index("window.SC_SCHNEE")]
        self.assertIn("sf.nur_bei_schnee && !SCHNEE_WETTER.includes(daten && daten.wetter && daten.wetter.zustand)", f)
        self.assertIn('const SCHNEE_WETTER = ["snowy", "snowy-rainy"];', js)
        self.assertEqual(list(L.SCHNEE_WETTER), ["snowy", "snowy-rainy"])
        # Ohne Wetterdaten ist zustand undefined -> nicht in der Liste -> kein Schnee
        self.assertNotIn(None, L.SCHNEE_WETTER)
        self.assertIn("if (!window.Partikel || !ANIMATION) stufe = \"\";", f)

    def test_nie_ueber_notfall_durchsage_aufruf(self):
        css = lesen("www", "stil.css")
        js = lesen("www", "partikel.js")
        ebene = int(re.search(r"pointer-events:none;z-index:(\d+)", js).group(1))
        for kennung in ("durchsage", "aufruf-voll", "alarm", "meldung-extern"):
            z = int(re.search(r"#" + kennung + r" \{[^}]*z-index: (\d+)", css).group(1))
            self.assertGreater(z, ebene, kennung)
        html = lesen("www", "index.html")
        self.assertNotRegex(css, r"#flaeche \{[^}]*z-index")                  # Bausteine bleiben unter der Teilchen-Ebene

    def test_weniger_bewegung(self):
        js = lesen("www", "partikel.js")
        self.assertIn("if (weniger() || !ARTEN[o.art]", js)
        css = lesen("www", "stil.css")
        self.assertIn("@media (prefers-reduced-motion: reduce) { .typ-saisondeko *, .typ-saisondeko .teil svg { animation: none !important; } }", css)
        # seit 0.96 ist das Feuerwerk ein Bild mit CSS-Schimmer (keine Teilchen mehr): „weniger Bewegung“ deckt die Regel oben
        self.assertNotIn('art: "feuerwerk"', lesen("www", "seite.js"))

    def test_kopie_gleich(self):
        self.assertEqual(lesen("www", "partikel.js"), lesen("cockpit", "signagecast", "partikel.js"))


class Zeitraum(unittest.TestCase):
    def test_jahresuebergreifend_und_wiederkehrend(self):
        e = {"ab": "2026-12-30", "bis": "2027-01-02", "jaehrlich": True}
        for jahr in (2026, 2027, 2031):
            self.assertFalse(L.im_zeitraum(e, f"{jahr}-12-29T23:59"))
            self.assertTrue(L.im_zeitraum(e, f"{jahr}-12-30T00:00"))
            self.assertTrue(L.im_zeitraum(e, f"{jahr}-12-31T18:00"))
            self.assertTrue(L.im_zeitraum(e, f"{jahr + 1}-01-01T00:00"))
            self.assertTrue(L.im_zeitraum(e, f"{jahr + 1}-01-02T23:59"))
            self.assertFalse(L.im_zeitraum(e, f"{jahr + 1}-01-03T00:00"))
            self.assertFalse(L.im_zeitraum(e, f"{jahr}-07-01T12:00"))
        ohne = {"ab": "2026-12-30", "bis": "2027-01-02"}                       # ohne „jaehrlich“ wie bisher: nur einmal
        self.assertTrue(L.im_zeitraum(ohne, "2026-12-31T10:00"))
        self.assertFalse(L.im_zeitraum(ohne, "2027-12-31T10:00"))

    def test_mit_uhrzeit_und_einseitig(self):
        e = {"ab": "2026-12-24T14:00", "bis": "2026-12-26T12:00", "jaehrlich": True}
        self.assertFalse(L.im_zeitraum(e, "2030-12-24T13:59"))
        self.assertTrue(L.im_zeitraum(e, "2030-12-24T14:00"))
        self.assertFalse(L.im_zeitraum(e, "2030-12-26T12:00"))
        self.assertTrue(L.im_zeitraum({"ab": "2026-12-01", "jaehrlich": True}, "2030-12-15T10:00"))
        self.assertFalse(L.im_zeitraum({"ab": "2026-12-01", "jaehrlich": True}, "2030-11-15T10:00"))

    def test_nur_gespeichert_wenn_an(self):
        el = lambda **k: L.pruefe_layout({"id": "x1", "elemente": [dict({"id": "t", "typ": "text"}, **k)]})["elemente"][0]
        self.assertNotIn("jaehrlich", el())
        self.assertNotIn("jaehrlich", el(jaehrlich=True))                     # ohne Zeitraum bedeutungslos
        self.assertNotIn("jaehrlich", el(ab="2026-12-01", jaehrlich=False))
        self.assertTrue(el(ab="2026-12-01", jaehrlich=True)["jaehrlich"])

    def test_seite_gleiche_regel(self):
        js = lesen("www", "seite.js")
        f = js[js.index("function imZeitraum(e)"):js.index("// PDF (seit 0.21)")]
        self.assertIn("return a && b && a > b ? nachAb || vorBis : nachAb && vorBis;", f)
        self.assertIn('vorBis = !b || (b.length === 5 ? j.slice(0, 5) <= b : j.slice(0, 11) < b)', f)

    def test_countdown_naechster_termin(self):
        n = datetime.datetime(2027, 12, 26, 10, 0)
        self.assertEqual(Q._naechstes("2026-12-31T00:00:00", n), "2027-12-31T00:00:00")
        self.assertEqual(Q._naechstes("2026-12-24T00:00:00", n), "2028-12-24T00:00:00")
        self.assertEqual(Q._naechstes("2026-12-24T00:00:00", datetime.datetime(2027, 12, 24, 9)), "2027-12-24T00:00:00")   # am Tag: Ende-Text
        self.assertEqual(Q._naechstes("2024-02-29T00:00:00", datetime.datetime(2027, 1, 1)), "2027-02-28T00:00:00")
        self.assertEqual(Q._naechstes(""), "")


class SaisonDeko(unittest.TestCase):
    def test_voreinstellung_und_pruefung(self):
        e = L.pruefe_layout({"id": "x1", "elemente": [deko()]})["elemente"][0]
        self.assertEqual(e["optionen"], {"gruppe": "weihnachten", "objekt": "lichterkette", "farbe": "", "bewegung": True, "spiegeln": "keins"})
        with self.assertRaises(Meldung):
            L.pruefe_layout({"id": "x1", "elemente": [deko(gruppe="silvester", objekt="stern")]})
        with self.assertRaises(Meldung):
            L.pruefe_layout({"id": "x1", "elemente": [deko(objekt="kugeln", spiegeln="senkrecht")]})
        L.pruefe_layout({"id": "x1", "elemente": [deko(objekt="geschenke", spiegeln="beide")]})
        with self.assertRaises(Meldung):
            L.pruefe_layout({"id": "x1", "elemente": [deko(farbe="rot")]})

    def test_nur_zwei_gruppen(self):
        self.assertEqual(list(L.DEKO_GRUPPEN), ["weihnachten", "silvester"])
        self.assertEqual(L.DEKO_ZEITRAUM, {"weihnachten": ("12-01", "12-26"), "silvester": ("12-27", "01-06")})

    def test_editor_gleich_wie_dienst(self):
        js = lesen("cockpit", "signagecast", "layout.js")
        g = re.search(r"const DEKO_GRUPPEN = (\{.*?\});", js, re.S).group(1)
        self.assertEqual(json.loads(re.sub(r"(\w+):", r'"\1":', g)), {k: list(v) for k, v in L.DEKO_GRUPPEN.items()})
        z = re.search(r"const DEKO_ZEITRAUM = (\{.*?\});", js).group(1)
        self.assertEqual(json.loads(re.sub(r"(\w+):", r'"\1":', z)), {k: list(v) for k, v in L.DEKO_ZEITRAUM.items()})
        h = re.search(r"const DEKO_HAENGT = (\[.*?\]);", js).group(1)
        self.assertEqual(json.loads(h), list(L.DEKO_HAENGT))

    def test_bilder_da_eigen_und_klein(self):
        # seit 0.96 sind nur noch die Tannenbäume SVGs (Fluent Emoji); die KI-Bilder prüft tests/test_deko_bilder.py
        for n in ("tannenbaum", "tannenbaum-flach"):
            p = os.path.join(WURZEL, "www", "deko", n + ".svg")
            self.assertTrue(os.path.exists(p), n)
            t = lesen("www", "deko", n + ".svg")
            self.assertTrue(t.startswith('<svg xmlns="http://www.w3.org/2000/svg"'), n)
            self.assertNotRegex(t, r"<(script|image|foreignObject)|href=|@import|url\((?!#)", n)   # nichts Fremdes, nichts Ausführbares
            self.assertLess(os.path.getsize(p), 800_000, n)

    def test_fremde_deko_mit_lizenz(self):
        # seit 0.95.1: Tannenbäume aus Microsoft Fluent Emoji (MIT) – Lizenztext liegt bei, Herkunft in den Notices
        self.assertIn("Copyright (c) Microsoft Corporation.", lesen("www", "deko", "LICENSE-fluentui-emoji"))
        notice = lesen("THIRD_PARTY_NOTICES.md")
        self.assertIn("fluentui-emoji", notice)
        self.assertIn("www/deko/tannenbaum", notice)
        fremd = {n for n in os.listdir(os.path.join(WURZEL, "www", "deko")) if n.startswith("tannenbaum")}
        self.assertEqual(fremd, {"tannenbaum.svg", "tannenbaum-flach.svg"})
        self.assertIn("1ffb34c752ecf5d402f04cfb4b392c77f57c54bc", lesen("werkzeug", "deko_fluent.py"))

    def test_neujahrszahl_automatisch(self):
        js = lesen("www", "seite.js")
        self.assertIn('jahr = +j.slice(0, 4) + (+j.slice(5, 7) >= 7 ? 1 : 0)', js)
        # gleiche Regel in Python nachgerechnet: Dezember -> kommendes Jahr, Januar -> laufendes
        regel = lambda j: int(j[:4]) + (1 if int(j[5:7]) >= 7 else 0)
        self.assertEqual(regel("2026-12-27T10:00"), 2027)
        self.assertEqual(regel("2027-01-03T10:00"), 2027)

    def test_kein_schnelles_blinken(self):
        css = lesen("www", "stil.css")
        teil = css[css.index("/* Saison-Deko (seit 0.95)"):]
        for dauer in re.findall(r"animation: deko-\w+ ([\d.]+)s", teil):
            self.assertGreaterEqual(float(dauer), 1.0)                        # jede Bewegung dauert mindestens 1 s (< 3 Wechsel/s)

    def test_nicht_von_selbst_in_bestehenden_layouts(self):
        for v in L.vorlagen("de"):
            if v["id"] != "feiertage":
                self.assertFalse(any(e["typ"] == "saisondeko" or "jaehrlich" in e for e in v["elemente"]), v["id"])


class VorlageFeiertage(unittest.TestCase):
    def setUp(self):
        self.v = next(x for x in L.vorlagen("de") if x["id"] == "feiertage")
        self.el = {e["id"]: e for e in self.v["elemente"]}

    def sichtbar(self, tag):
        return {k for k, e in self.el.items() if (e["ab"] or e["bis"]) and L.im_zeitraum(e, tag)}

    def test_gruss_und_countdown_an_den_richtigen_tagen(self):
        for jahr in (2026, 2030):
            # seit 0.96 Girlande oben und Tannenzweig statt der Lichterkette (Auftrag 0.96, Nutzer-OK)
            self.assertEqual(self.sichtbar(f"{jahr}-12-24T10:00"), {"girlande", "zweig", "geschenke", "gweih", "uweih", "bisweih"})
            self.assertEqual(self.sichtbar(f"{jahr}-12-25T10:00"), {"girlande", "zweig", "geschenke", "gweih", "uweih", "bissilv"})
            self.assertEqual(self.sichtbar(f"{jahr}-12-27T10:00"), {"feuer", "jahr", "sekt", "grutsch", "urutsch", "bissilv"})
            self.assertEqual(self.sichtbar(f"{jahr}-12-31T23:00"), {"feuer", "jahr", "sekt", "grutsch", "urutsch", "bissilv"})
            self.assertEqual(self.sichtbar(f"{jahr + 1}-01-01T00:30"), {"feuer", "jahr", "sekt", "gneu", "uneu"})
            self.assertEqual(self.sichtbar(f"{jahr + 1}-01-07T10:00"), set())
            self.assertEqual(self.sichtbar(f"{jahr}-11-30T10:00"), set())

    def test_countdown_ziele(self):
        n = datetime.datetime(2030, 12, 10)
        self.assertEqual(Q._naechstes(Q._iso(self.el["bisweih"]["optionen"]["ziel"]), n), "2030-12-24T00:00:00")
        self.assertEqual(Q._naechstes(Q._iso(self.el["bissilv"]["optionen"]["ziel"]), n), "2031-01-01T00:00:00")
        for k in ("bisweih", "bissilv"):                  # Tage und Stunden: nie „noch 0 Tage“ oder „noch 1 Tage“
            self.assertIn("{stunden}", self.el[k]["optionen"]["vorlage"])

    def test_aufbau(self):
        self.assertEqual(self.v["schneefall"], {"stufe": "leicht", "nur_bei_schnee": False})
        self.assertEqual(self.el["girlande"]["optionen"]["objekt"], "girlande")      # seit 0.96 statt der Lichterkette
        self.assertEqual((self.el["zweig"]["optionen"]["objekt"], self.el["zweig"]["optionen"]["spiegeln"]), ("tannenzweig", "waagrecht"))
        self.assertEqual((self.el["zweig"]["x"] + self.el["zweig"]["w"], self.el["zweig"]["y"]), (48, 0))   # Ecke oben rechts
        self.assertEqual(self.el["geschenke"]["optionen"]["objekt"], "geschenke")
        self.assertEqual(self.el["zeiten"]["typ"], "liste")
        self.assertEqual([z["text"][:6] for z in self.el["zeiten"]["optionen"]["zeilen"]], ["24.12.", "25.12.", "26.12.", "31.12.", "1.1. N"])
        self.assertEqual(self.el["kamin"]["optionen"]["variante"], "kamin")
        en = next(x for x in L.vorlagen("en") if x["id"] == "feiertage")
        self.assertEqual(len(en["elemente"]), len(self.v["elemente"]))

    def test_stabil(self):
        self.assertEqual(json.dumps(L.pruefe_layout(copy.deepcopy(self.v)), sort_keys=True), json.dumps(self.v, sort_keys=True))


class Uebernehmen(unittest.TestCase):
    """Verwaltung, MCP (save_layout, create_layout_from_template) und Import laufen über import_pruefen."""
    def test_schneefall_und_jaehrlich_bleiben(self):
        v = next(x for x in L.vorlagen("de") if x["id"] == "feiertage")
        l, h = L.import_pruefen(copy.deepcopy(v))
        self.assertEqual(l["schneefall"], {"stufe": "leicht", "nur_bei_schnee": False})
        self.assertEqual(sum(1 for e in l["elemente"] if e.get("jaehrlich")), sum(1 for e in v["elemente"] if e.get("jaehrlich")))
        self.assertEqual(h, [])

    def test_falsches_wird_repariert(self):
        l, h = L.import_pruefen({"name": "x", "schneefall": {"stufe": "sturm"}, "elemente": [
            deko(gruppe="silvester", objekt="stern"), dict(deko(objekt="kugeln", spiegeln="beide"), id="e")]})
        self.assertNotIn("schneefall", l)
        self.assertEqual(l["elemente"][0]["optionen"]["objekt"], "feuerwerk")
        self.assertEqual(l["elemente"][1]["optionen"]["spiegeln"], "waagrecht")
        self.assertEqual(len(h), 3)
        l, h = L.import_pruefen({"name": "x", "elemente": []})
        self.assertNotIn("schneefall", l); self.assertEqual(h, [])


class BestandUnveraendert(unittest.TestCase):
    def test_vorlagen_byte_gleich_wie_0941(self):
        alt = json.loads(lesen("tests", "vorlagen_0941.json"))
        for sp in ("de", "en"):
            for v in L.vorlagen(sp):
                if v["id"] == "feiertage":
                    continue
                v = copy.deepcopy(v)
                for e in v["elemente"]:
                    if e["typ"] == "countdown" and e["id"] == "fest":
                        e["optionen"]["ziel"] = "FEST"
                self.assertEqual(json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
                                 json.dumps(alt[f"{sp}:{v['id']}"], ensure_ascii=False, sort_keys=True, separators=(",", ":")), v["id"])

    def test_gespeichertes_layout_bleibt(self):
        alt = json.loads(lesen("tests", "vorlagen_0941.json"))
        for v in alt.values():
            self.assertEqual(json.dumps(L.pruefe_layout(copy.deepcopy(v)), sort_keys=True), json.dumps(v, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
