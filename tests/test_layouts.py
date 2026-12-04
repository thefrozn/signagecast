# Tests für SignageCast – Layouts: Vorlagen, Import, Live-Vorschau, Designer, Hintergrund (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import calendar, datetime, json, os, re, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # Test-Helfer dienst_ganz, oberflaeche (seit 0.72.2)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import einstellungen as E   # noqa: E402
import layouts as L         # noqa: E402
import meldung as M         # noqa: E402
import medien as MED        # noqa: E402
import quellen as Q         # noqa: E402
import sicherung as S       # noqa: E402
import streams as ST        # noqa: E402
import test_medien as _medien   # noqa: E402  (als Modul: der Loader sieht dessen Klassen hier nicht)
from hilfen import lies   # noqa: E402


class Vorlagen0233(unittest.TestCase):
    """Pult-/Notfall-Vorlagen folgen der Sprache, solange sie unverändert sind; eigene Texte bleiben."""
    def test_sprache(self):
        self.assertEqual(E.pruefen({"sprache": "en"})["alarm"]["vorlagen"], E.VORLAGEN["en"]["alarm"])
        self.assertEqual(E.pruefen({"sprache": "en"})["pult"]["vorlagen"], E.VORLAGEN["en"]["pult"])
        en = E.pruefen({"sprache": "en"})
        zurueck = E.pruefen(dict(en, sprache="de"))
        self.assertEqual(zurueck["pult"]["vorlagen"], E.VORLAGEN["de"]["pult"])
        self.assertEqual(E.pruefen({"sprache": "", "alarm": {"vorlagen": E.VORLAGEN["en"]["alarm"]}})["alarm"]["vorlagen"],
                         E.VORLAGEN["en"]["alarm"])          # Sprache noch offen: nichts ändern

    def test_eigene_bleiben(self):
        e = E.pruefen({"sprache": "en", "pult": {"vorlagen": ["Bitte warten"]}, "alarm": {"vorlagen": E.VORLAGEN["de"]["alarm"][:1]}})
        self.assertEqual(e["pult"]["vorlagen"], ["Bitte warten"])
        self.assertEqual(e["alarm"]["vorlagen"], E.VORLAGEN["de"]["alarm"][:1])

    def test_standard_gleich(self):
        self.assertEqual(E.STANDARD["pult"]["vorlagen"], E.VORLAGEN["de"]["pult"])
        self.assertEqual(E.STANDARD["alarm"]["vorlagen"], E.VORLAGEN["de"]["alarm"])

    def test_playlist_fehler_als_meldung(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
        import radio
        with self.assertRaises(M.Meldung) as k:
            radio.playlist_lesen("#EXTM3U\nkeine adresse\n")
        d = M.als_dict(k.exception)
        self.assertEqual(d["code"], "r_playlist_leer")
        self.assertIn(d["code"], M.DE)


class LayoutImport038(unittest.TestCase):
    """Seit 0.38: Layout aus Datei oder eingefügtem Text (z. B. von einer KI) – fehlertolerant, mit Hinweisen."""

    def test_reparaturen(self):
        roh = {"art": "signagecast-layout", "layout": {"id": "aa", "name": "KI", "thema": {"schrift": "Comic Sans", "schema": "bunt"},
               "hintergrund": {"art": "video", "farbe": "rot"},
               "elemente": [{"typ": "uhr", "x": 1, "y": 1, "w": 8, "h": 3}, {"typ": "wetterkarte"},
                            {"id": "t", "typ": "text", "x": 40, "y": 0, "w": 20, "h": "2", "optionen": {"text": "Hallo", "groesse": 9}},
                            {"id": "t", "typ": "logo", "optionen": {"bild": "0123456789abcdef.jpg"}},
                            {"typ": "kachel", "optionen": {"entity": "kein entity"}, "bedingung": {"entity": "x", "op": "~"}},
                            {"typ": "apiwert", "optionen": {"quelle": "fehlt"}}]}}
        l, h = L.import_pruefen(roh, ["aa"], bild_da=lambda n: False, quellen=["da"])
        self.assertNotEqual(l["id"], "aa")
        self.assertEqual((l["thema"]["schrift"], l["thema"]["schema"], l["hintergrund"]["art"]), ("Roboto", "dunkel", "wetter"))
        self.assertEqual([e["typ"] for e in l["elemente"]], ["uhr", "text", "logo", "kachel", "apiwert"])
        self.assertEqual(len({e["id"] for e in l["elemente"]}), 5)
        self.assertEqual(l["elemente"][1]["x"] + l["elemente"][1]["w"], 48)
        self.assertEqual(l["elemente"][2]["optionen"]["bild"], "")
        self.assertIsNone(l["elemente"][3]["bedingung"])
        codes = [x.code for x in h]
        for c in ("l_imp_wert", "l_imp_typ", "l_imp_raster", "l_imp_option", "l_imp_bild", "l_imp_bedingung", "l_imp_quelle"):
            self.assertIn(c, codes)

    def test_kein_layout_und_text(self):
        with self.assertRaises(M.Meldung):
            L.import_pruefen({"name": "x"})
        self.assertEqual(L.json_aus_text('Gern!\n```json\n{"elemente": []}\n```\nViel Spaß'), {"elemente": []})
        self.assertEqual(L.json_aus_text('Hier: {"elemente": [{"typ": "uhr"}]} – fertig'), {"elemente": [{"typ": "uhr"}]})
        with self.assertRaises(M.Meldung):
            L.json_aus_text("nichts")
        l, h = L.import_pruefen({"layouts": [{"elemente": [{"typ": "uhr"}]}]})
        self.assertEqual(h, [])

    def test_format_vollstaendig_und_doku_aktuell(self):
        t = L.format_beschreibung()
        for typ in L.TYPEN:
            self.assertIn(f"### `{typ}`", t)
            self.assertIn(typ, L.TYP_TEXT)
        doku = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "LAYOUT-FORMAT.md")
        self.assertEqual(open(doku, encoding="utf-8").read(), t,
                         "docs/LAYOUT-FORMAT.md neu erzeugen: python3 -c 'import layouts; print(layouts.format_beschreibung(), end=\"\")' (in app/)")

    def test_vorlagen_lassen_sich_importieren(self):
        for v in L.vorlagen():                     # Export/Import einer Vorlage ändert nichts
            l, h = L.import_pruefen({"art": "signagecast-layout", "layout": v}, [])
            self.assertEqual(h, [], v["id"])
            self.assertEqual(l["elemente"], v["elemente"])


class Vorschau055(unittest.TestCase):
    """Seit 0.55: Live-Vorschau im Layout-Designer – Entwürfe nur über die Verwaltung, TV-Seite holt sie per ?entwurf=."""
    setUp, tearDown, holen = _medien.Download0401.setUp, _medien.Download0401.tearDown, _medien.Download0401.holen   # wie in test_medien

    def test_entwurf(self):
        import layouts as L
        D = self.D
        D.ENTWUERFE.clear()
        tv = D.einst()["fernseher"][0]["id"]
        lay = dict(next(v for v in L.vorlagen("de") if v["id"] == "imbiss"), name="Entwurf-Test")
        self.assertEqual(self.holen("/api/vorschau/entwurf", {"layout": lay}, kopf=False)[0], 403)   # nur die Verwaltung
        st, _, roh = self.holen("/api/vorschau/entwurf", {"layout": lay, "tageszeit": "nacht"})
        eid = json.loads(roh)["id"]
        self.assertRegex(eid, r"^[0-9a-f]{16}$")
        st, _, roh = self.holen(f"/daten.json?tv={tv}&entwurf={eid}", kopf=False)
        d = json.loads(roh)
        self.assertEqual((st, d["layout"]["name"], d["tageszeit"]), (200, "Entwurf-Test", "nacht"))
        lay["name"] = "Entwurf-2"                                         # gleiche Kennung = ersetzen
        self.assertEqual(json.loads(self.holen("/api/vorschau/entwurf", {"id": eid, "layout": lay})[2])["id"], eid)
        self.assertEqual(json.loads(self.holen(f"/daten.json?tv={tv}&entwurf={eid}", kopf=False)[2])["layout"]["name"], "Entwurf-2")
        normal = json.loads(self.holen(f"/daten.json?tv={tv}&entwurf=0123456789abcdef", kopf=False)[2])
        self.assertNotEqual(normal["layout"]["name"], "Entwurf-2")         # unbekannt = normales Layout
        self.assertNotIn(normal["tageszeit"], ("",))
        for _ in range(25):                                               # höchstens 20 im Speicher
            self.holen("/api/vorschau/entwurf", {"layout": lay})
        self.assertLessEqual(len(D.ENTWUERFE), 20)
        D.ENTWUERFE.clear()

    def test_seite_und_docker(self):
        import threading, urllib.request, urllib.error, verwaltung as V
        basis = os.path.join(os.path.dirname(__file__), "..")
        lesen = lambda f: open(os.path.join(basis, f), encoding="utf-8").read()
        seite = lesen("www/seite.js")
        self.assertIn('fetch(A("/daten.json', seite)                        # alle Abrufe über den Adress-Helfer
        self.assertNotIn('fetch("/daten.json', seite)
        self.assertIn("SC_VORSCHAU", lesen("www/vorschau.html"))
        self.assertIn("/api/vorschau/entwurf", __import__("oberflaeche").layout_js())
        self.assertIn("frame-ancestors 'self'", V.CSP_TV)
        # seit 0.88 (Nutzer-Entscheidung, Seitenpanel): die Verwaltung nur von derselben Adresse einbettbar – nie fremd
        self.assertEqual(re.search(r"frame-ancestors ([^;]*)", V.CSP).group(1).strip(), "'self'")
        self.assertEqual(re.search(r"frame-src ([^;]*)", V.CSP).group(1).strip(), "'self'")
        self.assertNotIn("*", V.CSP)
        srv = V.Server(("127.0.0.1", 0), V.Bearbeiter)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/tvseite/daten.json", timeout=5)
                code = 200
            except urllib.error.HTTPError as f:
                code = f.code
            self.assertEqual(code, 401)                                   # nur angemeldet
        finally:
            srv.shutdown(); srv.server_close()


class Designer058(unittest.TestCase):
    """Seit 0.58: Designer-Bedienung – Bausteine-Leiste, Mehrfachauswahl, Kurzbefehle, Wiederholen, Warnungen."""

    def lesen(self, f):
        with open(os.path.join(os.path.dirname(__file__), "..", f), encoding="utf-8") as d:
            return d.read()

    def test_leiste_hat_alle_bausteine(self):
        import re
        js = __import__("oberflaeche").layout_js()
        typen = set(re.findall(r"(\w+): \"", js[js.index("    typ: { uhr:"):js.index("    opt: {")]))
        pal = js[js.index("const PALETTE = {"):js.index("const TYP_SYMBOL")]
        in_leiste = set(re.findall(r'"(\w+)"', pal))
        self.assertEqual(typen, in_leiste)                    # jeder Baustein steht genau in einer Gruppe
        sym = js[js.index("const TYP_SYMBOL"):js.index("let AUSWAHL")]
        mdi = self.lesen("cockpit/signagecast/mdi/css/materialdesignicons.min.css")
        for t, name in re.findall(r'(\w+): "([a-z-]+)"', sym):
            self.assertIn(t, typen)
            self.assertIn(f".mdi-{name}::before", mdi)            # Symbol ist in der mitgelieferten Schrift

    def test_kurzbefehle_und_warnungen(self):
        js = __import__("oberflaeche").layout_js()
        for k in ('k === "z"', 'k === "y"', 'k === "d"', 'k === "c"', 'k === "v"', '"Delete"', '"Escape"'):
            self.assertIn(k, js)
        self.assertIn("document.removeEventListener(\"keydown\", LTASTEN)", js)   # nur ein Kurzbefehl-Hörer
        self.assertIn("d.dataset.id = e.id;", self.lesen("www/seite.js"))            # Vorschau ordnet Warnungen zu


class Designer059(unittest.TestCase):
    """Seit 0.59: Eigenschaften in Reitern (Inhalt, Aussehen, Wann) mit Feldhilfe, Reiter „Layout“, Zoom."""

    def lesen(self, f):
        with open(os.path.join(os.path.dirname(__file__), "..", f), encoding="utf-8") as d:
            return d.read()

    def test_reiter_und_hilfe_zweisprachig(self):
        import re
        js = __import__("oberflaeche").layout_js()
        de = js[js.index("const LBED = {"):js.index("  en: {", js.index("const LBED = {"))]
        en = js[js.index("  en: {", js.index("const LBED = {")):js.index("const LB = ")]
        for t in (de, en):
            for k in ("reiter:", "seite:", "layoutText:", "zoom:", "einpassen:", "h: {"):
                self.assertIn(k, t)
        hilfe = lambda t: set(re.findall(r"(\w+): \"", t[t.index("    h: {"):]))
        self.assertEqual(hilfe(de), hilfe(en))                 # jede Feldhilfe in beiden Sprachen
        for k in re.findall(r'hi\("(\w+)"\)', js):
            self.assertIn(k, hilfe(de))                         # jeder ⓘ-Knopf hat einen Text

    def test_hintergrund_nicht_mehr_zugeklappt(self):
        js = __import__("oberflaeche").layout_js()
        self.assertNotIn("<details><summary>${esc(L.hgFarben)}", js)
        self.assertIn('id="layoutEig"', js)
        for f in ('data-feld="${r}"', '"signagecast-eig-reiter"', "ZOOM_STUFEN", 'addEventListener("wheel"', "{ passive: false }"):
            self.assertIn(f, js)
        css = self.lesen("cockpit/signagecast/tv.css")
        self.assertIn("#leinwandRahmen { isolation: isolate; }", css)   # Bausteine nicht über der Kopfzeile


class Vorlagen053(unittest.TestCase):
    """0.53: Baustein „Liste“ und Branchen-Vorlagen (Deutsch und Englisch)."""

    def test_liste_prueft_zeilen(self):
        roh = [{"text": "Pommes" * 20, "info": "x" * 300, "wert": "3,00 €" * 10, "icon": "mdi-leaf", "hervor": 1},
               {"text": "", "info": "", "wert": ""}, "kein dict"] + [{"text": f"z{i}"} for i in range(30)]
        l = L.pruefe_layout({"id": "tt", "elemente": [{"id": "a", "typ": "liste", "x": 0, "y": 0, "w": 10, "h": 6,
                                                      "optionen": {"zeilen": roh, "spalten": 2}}]})
        z = l["elemente"][0]["optionen"]["zeilen"]
        self.assertEqual(len(z), 18)                       # von den ersten 20 fallen leere Zeile und kein dict weg
        self.assertEqual((len(z[0]["text"]), len(z[0]["info"]), len(z[0]["wert"]), z[0]["hervor"], z[0]["icon"]), (60, 120, 24, True, "mdi-leaf"))
        self.assertEqual(z[1]["icon"], "")
        with self.assertRaises(M.Meldung):
            L.pruefe_layout({"id": "tt", "elemente": [{"id": "a", "typ": "liste", "optionen": {"zeilen": [{"text": "a", "icon": "<script>"}]}}]})
        with self.assertRaises(M.Meldung):
            L.pruefe_layout({"id": "tt", "elemente": [{"id": "a", "typ": "liste", "optionen": {"spalten": 4}}]})

    def test_liste_aus_csv(self):
        daten = {"zeilen": [{"text": "Pommes", "wert": "3,00 €"}, {"Gericht": "ohne Text"}, {"text": "Salat", "wert": "3,50 €"}]}

        class Qn:
            stand, verlauf = {}, None
            daten = staticmethod(lambda qid: daten if qid == "karte" else None)
        el = {"id": "k", "typ": "liste", "optionen": {"quelle": "karte", "pfad": "zeilen", "spalte_text": "{text}",
                                                       "spalte_info": "{info}", "spalte_wert": "{wert}"}}
        api, _ = Q.baustein_werte({"elemente": [el]}, Qn, "de", [])
        self.assertEqual(api["k"]["zeilen"], [{"text": "Pommes", "info": "", "wert": "3,00 €"}, {"text": "Salat", "info": "", "wert": "3,50 €"}])
        self.assertTrue(api["k"]["da"])
        el["optionen"]["spalte_info"] = "Preis: {wert}"
        api, _ = Q.baustein_werte({"elemente": [el]}, Qn, "de", [])
        self.assertEqual(api["k"]["zeilen"][0]["info"], "Preis: 3,00 €")
        api, _ = Q.baustein_werte({"elemente": [dict(el, optionen=dict(el["optionen"], quelle="fehlt"))]}, Qn, "de", [])
        self.assertEqual(api["k"], {"zeilen": [], "da": False})

    def test_vorlagen_de_en(self):
        de, en = L.vorlagen("de"), L.vorlagen("en")
        self.assertEqual([v["id"] for v in de], [v["id"] for v in en])
        self.assertEqual(len({v["id"] for v in de}), len(de))
        neu = {"imbiss", "center", "praxisinfo", "klinik", "hotel", "fitness", "kantine"}
        self.assertTrue(neu <= {v["id"] for v in de})
        self.assertEqual(de[-1]["id"], "nacht")
        for d, e in zip(de, en):
            if d["id"] != "standard":
                self.assertNotEqual(d["name"], e["name"], d["id"])
            for v in (d, e):
                for x in v["elemente"]:            # nichts wurde beim Prüfen zurechtgerückt: Vorlage passt ins Raster
                    self.assertLessEqual(x["x"] + x["w"], L.SPALTEN, (v["id"], x["id"]))
                    self.assertLessEqual(x["y"] + x["h"], L.ZEILEN, (v["id"], x["id"]))
                    for z in x["optionen"].get("zeilen", []) if x["typ"] == "liste" else []:
                        self.assertTrue(z["text"] or z["wert"])
        texte = json.dumps([v for v in en if v["id"] in neu], ensure_ascii=False)
        for deutsch in ("Uhr", "Montag", "Wegweiser", "OG", "Getränke", "bitte"):
            self.assertNotIn(deutsch, texte.replace("Hotel-Gast", "").replace("bitte-aendern", ""), deutsch)
        # alle Symbole der Vorlagen gibt es in der mitgelieferten Symbolschrift
        css = lies("www", "mdi", "css", "materialdesignicons.min.css")
        for v in de:
            for x in v["elemente"]:
                for z in x["optionen"].get("zeilen", []) if x["typ"] == "liste" else []:
                    if z["icon"]:
                        self.assertIn("." + z["icon"] + "::before", css, z["icon"])

    def test_editor_und_tv_kennen_liste(self):
        lj, sj, css = __import__("oberflaeche").layout_js(), lies("www", "seite.js"), lies("www", "stil.css")
        self.assertEqual(lj.count('liste: "Liste ('), 1)
        self.assertEqual(lj.count('liste: "List ('), 1)
        self.assertIn("zlListe", lj)
        self.assertIn('case "liste":', sj)
        self.assertIn(".typ-liste", css)


class Hintergrund054(unittest.TestCase):
    """0.54: Bildersets Essen/Sport/Architektur, Diashow in Sekunden, „Bilder langsam bewegen“, durchscheinende Karten."""

    def test_alle_stile_haben_bilder(self):
        www = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "www", "bilder", "stile")
        quellen = open(os.path.join(www, "QUELLEN.md"), encoding="utf-8").read()
        for stil in L.STILE:
            if stil == "gemischt":
                continue
            for tz in L.TAGESZEITEN:
                for ordner in (www, os.path.join(www, "klein")):
                    self.assertTrue(os.path.isfile(os.path.join(ordner, f"{stil}-{tz}.jpg")), f"{ordner}/{stil}-{tz}.jpg fehlt")
                self.assertIn(f"`{stil}-{tz}.jpg`", quellen)

    def test_diashow_sekunden_und_bewegen(self):
        alt = L.pruefe_layout({"id": "tt", "hintergrund": {"art": "stil", "wechsel": "diashow", "diashow_min": 3}})["hintergrund"]
        self.assertEqual((alt["diashow_s"], alt["bewegen"]), (180, False))           # alte Layouts: Minuten gelten weiter
        hg = L.pruefe_layout({"id": "tt", "hintergrund": {"art": "stil", "diashow_s": 2, "bewegen": 1}})["hintergrund"]
        self.assertEqual((hg["diashow_s"], hg["bewegen"]), (10, True))
        self.assertEqual(L.pruefe_layout({"id": "tt", "hintergrund": {"diashow_s": 99999}})["hintergrund"]["diashow_s"], 7200)

    def test_karten(self):
        self.assertEqual(L.pruefe_layout({"id": "tt"})["thema"]["karte"], "weiss")
        self.assertEqual(L.pruefe_layout({"id": "tt", "thema": {"karte": "glas_dunkel"}})["thema"]["karte"], "glas_dunkel")
        self.assertEqual(L.pruefe_layout({"id": "tt", "thema": {"karte": "<b>"}})["thema"]["karte"], "weiss")

    def test_vorlagen_mit_bildern(self):
        v = {x["id"]: x for x in L.vorlagen("de")}
        for vid in ("imbiss", "center", "praxisinfo", "klinik", "hotel", "fitness", "kantine"):
            self.assertEqual(v[vid]["hintergrund"]["art"], "stil", vid)
            self.assertTrue(v[vid]["hintergrund"]["bewegen"], vid)
            self.assertNotEqual(v[vid]["thema"]["karte"], "weiss", vid)
        self.assertEqual((v["imbiss"]["hintergrund"]["stil"], v["imbiss"]["hintergrund"]["diashow_s"]), ("essen", 12))
        self.assertEqual(v["standard"]["hintergrund"].get("bewegen"), False)          # bestehende Vorlagen unverändert


if __name__ == "__main__":
    unittest.main()
