# Tests für SignageCast 0.91 – Baustein „Stimmung“ (Clips mit Prüfsumme, Standbild, Offline-Kopie, Funken) und die
# Effektgruppe „Magisch“ (Maske plus Teilchen-Angabe im Datenmodell, Import/Export, MCP). Das Verhalten der Teilchen im
# Browser (Obergrenze, Stillstand, weniger Bewegung, Stream = Direktmodus) prüft der Browser-Release-Test in echtem Chromium
# (n-partikel.py); hier stehen die Quelltext-Stellen, die dafür nötig sind.
import copy, hashlib, io, json, os, re, sys, tempfile, time, unittest

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(WURZEL, "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import animationen as ANI   # noqa: E402
import layouts as L         # noqa: E402
import mcp as MCP           # noqa: E402
import stimmung as STI      # noqa: E402
from meldung import Meldung  # noqa: E402

MAGISCH = ("verzaubern", "zu_staub", "rauchwolke", "verbrennen")
def lesen(*p):
    with open(os.path.join(WURZEL, *p), encoding="utf-8") as f:
        return f.read()


def roh(pfad):
    with open(pfad, "rb") as f:
        return f.read()


def stimmung_layout(**opt):
    return {"id": "lobby", "name": "Lobby", "elemente": [{"id": "feuer", "typ": "stimmung", "x": 2, "y": 2, "w": 16, "h": 9, "optionen": opt}]}


# ---------- Teil C: Magisch ----------
class Magisch(unittest.TestCase):
    def test_genau_vier_nur_verschwinden(self):
        g = [k for k, e in ANI.EFFEKTE.items() if e["gruppe"] == "magisch"]
        self.assertEqual(sorted(g), sorted(MAGISCH))
        self.assertEqual({e["gruppe"] for e in ANI.EFFEKTE.values()}, {"", "magisch"})
        for k in MAGISCH:
            e = ANI.EFFEKTE[k]
            self.assertEqual(e["typ"], "verschwinden", k)
            self.assertTrue(e["aufwendig"], k)
            self.assertIn(e["partikel"]["art"], ANI.PARTIKEL_ARTEN, k)
            self.assertTrue(any("maskImage" in x for x in e["keyframes"]), k)              # CSS-Maske, kein Abfotografieren
            self.assertEqual(e["keyframes"][-1]["opacity"], 0, k)                          # endet unsichtbar, auch ohne Maske
            self.assertEqual(e["keyframes"][0]["opacity"], 1, k)

    def test_andere_effekte_ohne_partikel(self):
        for k, e in ANI.EFFEKTE.items():
            if k not in MAGISCH:
                self.assertNotIn("partikel", e, k)

    def test_partikel_pruefung(self):
        ok = {"art": "staub", "quelle": "kante_links", "menge": 50}
        self.assertEqual(ANI.pruefe_partikel(ok, "verschwinden"), ok)
        self.assertEqual(ANI.pruefe_partikel({"art": "rauch"}, "verschwinden"), {"art": "rauch", "quelle": "flaeche"})
        self.assertIsNone(ANI.pruefe_partikel(None, "verschwinden"))
        for p, typ in (({"art": "schnee"}, "verschwinden"), ({"art": "konfetti"}, "verschwinden"), (ok, "erscheinen"), (ok, "betonung"),
                       ({"art": "staub", "quelle": "irgendwo"}, "verschwinden"), ({"art": "staub", "x": 1}, "verschwinden"),
                       ({"art": "staub", "menge": 9999}, "verschwinden"), ("staub", "verschwinden")):
            with self.assertRaises((Meldung, ValueError), msg=str((p, typ))):
                ANI.pruefe_partikel(p, typ)

    def test_maske_nur_verlaeufe(self):
        gut = [{"offset": 0, "maskImage": "linear-gradient(to right, transparent 0%, black 50%)", "maskPosition": "0% 0%"},
               {"offset": 1, "maskPosition": "100% 0%", "maskSize": "300% 100%", "maskRepeat": "no-repeat"}]
        self.assertTrue(ANI.keyframes_pruefen(gut))
        for w in ("url(https://x.y/a.png)", "linear-gradient(red, blue)", "image-set(url(a.png) 1x)",
                  "linear-gradient(to right, transparent 0%, black 50%), url(a.png)", "radial-gradient(circle, black 0%, transparent var(--x))"):
            with self.assertRaises(Meldung, msg=w):
                ANI.keyframes_pruefen([{"offset": 0, "maskImage": w}, {"offset": 1, "opacity": 0}])
        with self.assertRaises(Meldung):
            ANI.keyframes_pruefen([{"offset": 0, "maskPosition": "calc(1px)"}, {"offset": 1, "opacity": 0}])

    def test_aufwendig_mit_maske_oder_teilchen(self):
        self.assertTrue(ANI.aufwendig([{"maskImage": "none"}]))
        self.assertTrue(ANI.aufwendig([{"opacity": 1}], {"art": "rauch"}))
        self.assertFalse(ANI.aufwendig([{"opacity": 1}]))

    def test_effekt_fuellt_partikel(self):
        a = ANI.pruefe_animation({"typ": "verschwinden", "effekt": "verbrennen"})
        self.assertEqual(a["partikel"], ANI.EFFEKTE["verbrennen"]["partikel"])
        self.assertEqual(a["keyframes"], ANI.EFFEKTE["verbrennen"]["keyframes"])
        eigen = ANI.pruefe_animation({"typ": "verschwinden", "effekt": "zu_staub", "partikel": {"art": "glitzer", "menge": 20}})
        self.assertEqual(eigen["partikel"], {"art": "glitzer", "quelle": "flaeche", "menge": 20})
        self.assertNotIn("partikel", ANI.pruefe_animation({"typ": "verschwinden", "effekt": "ausblenden"}))

    def test_import_export_rundreise(self):
        roh = {"id": "test", "name": "Test", "elemente": [{"id": "t", "typ": "text", "x": 1, "y": 1, "w": 8, "h": 2, "optionen": {"text": "Hallo"},
                                                           "animationen": [{"typ": "verschwinden", "effekt": k}]} for k in MAGISCH[:1]]}
        l = L.pruefe_layout(roh)
        export = json.loads(json.dumps(l))
        self.assertEqual(L.pruefe_layout(export), l)                                         # Export -> Import unverändert
        a, h = ANI.import_liste([{"typ": "verschwinden", "effekt": "rauchwolke"}, {"typ": "erscheinen", "effekt": "einblenden",
                                                                                   "partikel": {"art": "rauch"}}], "t")
        self.assertEqual([x["effekt"] for x in a], ["rauchwolke"])                           # Teilchen beim Erscheinen: verworfen
        self.assertEqual(len(h), 1)
        self.assertEqual(a[0]["partikel"]["art"], "rauch")

    def test_alte_layouts_byte_gleich(self):
        for v in L.vorlagen("de"):
            l = v["layout"] if "layout" in v else v
            if "elemente" in l:
                self.assertEqual(json.dumps(L.pruefe_layout(copy.deepcopy(l)), sort_keys=True),
                                 json.dumps(L.pruefe_layout(L.pruefe_layout(copy.deepcopy(l))), sort_keys=True))
                self.assertNotIn("partikel", json.dumps(l))
                if v.get("id") != "feiertage":          # seit 0.95: „Feiertage“ nutzt die Stimmung „Kamin“ (Auftrag)
                    self.assertNotIn("stimmung", json.dumps(l))

    def test_format_beschreibung(self):
        t = ANI.format_text()
        self.assertIn("`partikel`", t)
        self.assertIn("maskImage", t)
        for k in MAGISCH:
            self.assertIn(f"`{k}`", t)

    def test_mcp_liste_mit_gruppe(self):
        alt = MCP.anfrage
        MCP.anfrage = lambda m, p, d=None: {"ok": True, "effekte": ANI.liste()}
        try:
            m = MCP.w_list_animation_effects({"group": "magisch"})
            self.assertEqual(sorted(x["id"] for x in m), sorted(MAGISCH))
            self.assertTrue(all(x["group"] == "magisch" and x["demanding"] and x["particles"] for x in m))
            alle = MCP.w_list_animation_effects({})
            self.assertEqual(next(x for x in alle if x["id"] == "einblenden")["group"], "")
            self.assertNotIn("particles", next(x for x in alle if x["id"] == "einblenden"))
        finally:
            MCP.anfrage = alt
        self.assertIn("magisch", MCP.WERKZEUGE["list_animation_effects"][1])
        import api_v1 as V1                                    # /api/v1/animationen?group=magisch reicht den Filter durch
        self.assertEqual(V1.argumente("list_animation_effects", {}, {"group": ["magisch"]}, None), {"group": "magisch"})

    def test_seite_ausblenden_und_teilchen(self):
        js = lesen("www", "seite.js")
        self.assertIn("const SCHLICHT = [{ offset: 0, opacity: 1 }, { offset: 1, opacity: 0 }];", js)
        self.assertIn("Partikel.weniger()", js)                                                # weniger Bewegung: schlicht
        self.assertIn("Partikel.starten({ art: pt.art, quelle: pt.quelle, menge: pt.menge, ziel: b.d, anim: l", js)
        self.assertIn("Partikel.alleStoppen()", js)                                            # Layoutwechsel
        # Verschwinden endet sauber unsichtbar: versteckt, Animation aufgeräumt
        self.assertIn('animFolge(b, l, "verschwinden", () => { b.d.classList.add("versteckt"); l.cancel(); });', js)

    def test_designer_gruppe(self):
        js = lesen("cockpit", "signagecast", "animation.js")
        self.assertIn('gruppen: { magisch: "Magisch" }', js)
        self.assertIn('gruppen: { magisch: "Magical" }', js)
        self.assertIn("animTeilchen(muster, probe, x.partikel, x.id)", js)                    # Vorschau beim Überfahren
        self.assertIn("...(x.partikel ? { partikel: { ...x.partikel } } : {})", js)


# ---------- Teil A: Engine (Quelltext; Verhalten im Browser-Test) ----------
class Engine(unittest.TestCase):
    def test_eine_datei_zwei_orte(self):
        self.assertEqual(lesen("www", "partikel.js"), lesen("cockpit", "signagecast", "partikel.js"))

    def test_grenzen_und_stillstand(self):
        js = lesen("www", "partikel.js")
        self.assertIn("const GRENZE = ARM ? 150 : 400;", js)
        self.assertIn("teilchen.length < GRENZE", js)
        self.assertIn("if (!quellen.size && !teilchen.length) { weg(); return; }", js)        # keine Zeichenschleife danach
        self.assertIn("if (weniger() ||", js)
        self.assertIn('prefers-reduced-motion: reduce', js)
        # Keine Bibliothek, keine Netzwerkzugriffe
        self.assertNotRegex(js, r"\b(import|require|fetch|XMLHttpRequest)\b")
        # Weitere Arten nur als Voreinstellung – genau diese (seit 0.95 auch Schnee und Feuerwerk, kein Konfetti)
        self.assertEqual(sorted(re.findall(r"^    (\w+):\s+\{ farben", js, re.M)),
                         ["feuerwerk", "funken", "glitzer", "glut", "rauch", "schnee", "staub"])

    def test_eingebaut_unter_pi_grenze(self):
        for k in MAGISCH:
            self.assertLessEqual(ANI.EFFEKTE[k]["partikel"]["menge"], 150, k)
        js = lesen("www", "seite.js")
        raten = [int(x) for x in re.findall(r"rate: (\d+) \}", js[js.index("const STIMMUNG_FUNKEN"):js.index("function stimmungBauen")])]
        self.assertEqual(len(raten), len(STI.FEUER))                                          # jede Feuer-Variante hat Funken (seit 0.93: 7)
        self.assertTrue(all(r * 2.6 < 150 for r in raten))                                     # Rate × längste Lebensdauer

    def test_seiten_laden_die_engine(self):
        self.assertIn('<script src="partikel.js"></script>', lesen("www", "index.html"))
        i = lesen("cockpit", "signagecast", "index.html")
        self.assertLess(i.index('src="partikel.js"'), i.index('src="animation.js"'))


# ---------- Teil B: Stimmung ----------
class Stimmung(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp()
        self.alt = STI.ORDNER
        STI.ORDNER = self.ordner
        STI._fehler.clear(); STI._geprueft.clear(); STI._laeuft.clear()
        self.clips = copy.deepcopy(STI.CLIPS)

    def tearDown(self):
        STI.ORDNER = self.alt
        STI.CLIPS.clear(); STI.CLIPS.update(self.clips)
        STI._fehler.clear(); STI._geprueft.clear()

    def falsch(self, inhalt):
        """Clip „kerzen“ mit eigenem Inhalt und passender Summe, damit der Test ohne Netz läuft."""
        STI.CLIPS["kerzen"] = {"sha256": hashlib.sha256(inhalt).hexdigest(), "bytes": len(inhalt)}

    def test_auswahl(self):
        l = L.pruefe_layout(stimmung_layout())
        self.assertEqual(l["elemente"][0]["optionen"], {"variante": "kamin", "funken": False})     # Funken: Standard aus
        for v in STI.VARIANTEN:
            self.assertEqual(L.pruefe_layout(stimmung_layout(variante=v, funken=True))["elemente"][0]["optionen"]["variante"], v)
        with self.assertRaises(Meldung):
            L.pruefe_layout(stimmung_layout(variante="schnee"))
        self.assertEqual(set(L.TYPEN["stimmung"]["variante"][0].__closure__[0].cell_contents), set(STI.VARIANTEN))
        self.assertEqual(L.MINDEST["stimmung"], (4, 3))
        self.assertIn("stimmung", L.format_beschreibung())

    def test_clips_und_standbilder(self):
        for v in STI.VARIANTEN:
            self.assertRegex(STI.CLIPS[v]["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(0 < STI.CLIPS[v]["bytes"] < 20_000_000, v)                          # zusammen deutlich unter 60 MB
            self.assertTrue(os.path.getsize(os.path.join(WURZEL, "www", "bilder", "stimmung", v + ".jpg")) < 150_000, v)
        self.assertTrue(STI.QUELLE.endswith("/releases/download/stimmung-1"))

    def test_keine_videos_im_repo(self):
        for ordner, _, namen in os.walk(WURZEL):
            if "/.git" in ordner:
                continue
            for n in namen:
                self.assertFalse(n.lower().endswith((".mp4", ".webm", ".mov", ".mkv")), os.path.join(ordner, n))

    def test_laden_mit_pruefsumme(self):
        inhalt = b"clip" * 1000
        self.falsch(inhalt)
        STI.anstossen("kerzen", oeffnen=lambda r, timeout: io.BytesIO(inhalt), warten=True)
        self.assertTrue(STI.vorhanden("kerzen"))
        self.assertEqual(roh(STI.datei("kerzen")), inhalt)
        self.assertEqual(os.listdir(self.ordner), ["kerzen.mp4"])                                 # keine .teil-Reste

    def test_falsche_summe_verworfen(self):
        self.falsch(b"richtig" * 100)
        STI.anstossen("kerzen", oeffnen=lambda r, timeout: io.BytesIO(b"falsch!" * 100), warten=True)
        self.assertFalse(STI.vorhanden("kerzen"))
        self.assertEqual(os.listdir(self.ordner), [])
        self.assertIn("Prüfsumme", STI.zustand()["kerzen"]["fehler"])
        # nach einem Fehler nicht sofort wieder (kein Netz: kein Dauerfeuer)
        aufrufe = []
        STI.anstossen("kerzen", oeffnen=lambda r, timeout: aufrufe.append(1) or io.BytesIO(b""), warten=True)
        self.assertEqual(aufrufe, [])

    def test_zu_gross_abgebrochen(self):
        self.falsch(b"a" * 10)
        STI.anstossen("kerzen", oeffnen=lambda r, timeout: io.BytesIO(b"a" * 5000), warten=True)
        self.assertFalse(STI.vorhanden("kerzen"))
        self.assertEqual(STI.zustand()["kerzen"]["fehler"], "zu groß")

    def test_ohne_internet(self):
        def kein_netz(r, timeout):
            raise OSError("Network is unreachable")
        STI.anstossen("kamin", oeffnen=kein_netz, warten=True)
        z = STI.zustand()["kamin"]
        self.assertFalse(z["geladen"])
        self.assertIn("unreachable", z["fehler"])
        js = lesen("www", "seite.js")                                                             # Standbild statt Fehler
        self.assertIn('poster="${esc(bild)}"', js)
        self.assertIn('vid.addEventListener("error"', js)

    def test_veraenderte_datei_neu(self):
        inhalt = b"x" * 64
        self.falsch(inhalt)
        STI.anstossen("kerzen", oeffnen=lambda r, timeout: io.BytesIO(inhalt), warten=True)
        self.assertTrue(STI.vorhanden("kerzen"))
        time.sleep(0.01)
        with open(STI.datei("kerzen"), "wb") as f:                                                  # gleiche Größe, anderer Inhalt
            f.write(b"y" * 64)
        self.assertFalse(STI.vorhanden("kerzen"))
        self.assertFalse(os.path.exists(STI.datei("kerzen")))

    def test_benutzt(self):
        ls = [L.pruefe_layout(stimmung_layout(variante="kerzen")), L.pruefe_layout(stimmung_layout(variante="kamin")),
              L.pruefe_layout({"id": "leer", "name": "Leer", "elemente": []})]
        self.assertEqual(STI.benutzt(ls), ["kamin", "kerzen"])
        self.assertEqual(STI.benutzt(ls[2:]), [])
        self.assertTrue(STI.zustand(ls)["kamin"]["benutzt"])
        self.assertFalse(STI.zustand(ls)["lagerfeuer"]["benutzt"])

    def test_route(self):
        self.assertTrue(STI.PFAD.fullmatch("/stimmung/kamin.mp4"))
        for p in ("/stimmung/../x.mp4", "/stimmung/schnee.mp4", "/stimmung/kamin.mp4/x", "/stimmung/kamin"):
            self.assertFalse(STI.PFAD.fullmatch(p), p)

    def test_funken_an_aus(self):
        js = lesen("www", "seite.js")
        self.assertIn('if (!an || !b.e.optionen.funken || !window.Partikel || !ANIMATION) {', js)
        self.assertIn('if (e.typ === "stimmung") stimmungFunken(b, sichtbar);', js)
        self.assertIn('art: "funken", rate: z.rate', js)


class StimmungOffline(unittest.TestCase):
    """Offline-Kopie: der Clip gehört dazu, sobald ein Layout des Kanals ihn nutzt und er geprüft geladen ist."""

    def setUp(self):
        from dienst_ganz import D
        import api_geraete as AG, einstellungen as E
        self.D, self.AG, self.E = D, AG, E
        self.alt, self.alt_ordner, self.clips = D.zustand["einstellungen"], STI.ORDNER, copy.deepcopy(STI.CLIPS)
        STI.ORDNER = tempfile.mkdtemp()
        STI._geprueft.clear(); STI._fehler.clear()
        inhalt = b"kerzenlicht" * 50
        STI.CLIPS["kerzen"] = {"sha256": hashlib.sha256(inhalt).hexdigest(), "bytes": len(inhalt)}
        STI.anstossen("kerzen", oeffnen=lambda r, timeout: io.BytesIO(inhalt), warten=True)

    def tearDown(self):
        self.D.zustand["einstellungen"] = self.alt
        STI.ORDNER = self.alt_ordner
        STI.CLIPS.clear(); STI.CLIPS.update(self.clips)
        STI._geprueft.clear(); STI._fehler.clear()
        self.AG._offline_merker.clear()

    def liste(self, variante):
        e = self.alt
        ls = [L.pruefe_layout(dict(stimmung_layout(variante=variante), id="lobby"))] if variante else []
        self.D.zustand["einstellungen"] = self.E.pruefen(dict(e, layouts=ls + e["layouts"],
                                                              fernseher=[dict(e["fernseher"][0], id="tv", layout="lobby" if variante else e["fernseher"][0]["layout"])]))
        self.AG._offline_merker.clear()
        alt_anst = STI.anstossen
        STI.anstossen = lambda v, **k: None                                                        # im Test nie ins Netz
        try:
            d = self.AG.offline_dateien({"id": "g1", "tv": "tv"})
        finally:
            STI.anstossen = alt_anst
        return {x["p"]: x for x in d["dateien"]}

    def test_benutzt_und_geladen(self):
        d = self.liste("kerzen")
        self.assertIn("/stimmung/kerzen.mp4", d)
        self.assertEqual(d["/stimmung/kerzen.mp4"]["h"], STI.CLIPS["kerzen"]["sha256"])
        self.assertIn("/bilder/stimmung/kerzen.jpg", d)                                            # Standbild gehört zur Seite

    def test_nicht_geladen_nicht_dabei(self):
        self.assertNotIn("/stimmung/kamin.mp4", self.liste("kamin"))

    def test_nicht_benutzt_nicht_dabei(self):
        self.assertFalse([p for p in self.liste(None) if p.startswith("/stimmung/")])


if __name__ == "__main__":
    unittest.main()
