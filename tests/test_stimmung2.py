# Tests für SignageCast 0.93 – Baustein „Stimmung“: neue Varianten in Gruppen, Qualität „Standard“/„Hoch“ (4K/H.265),
# Hinweise statt Sperren (Gerät ohne H.265, Stream unter 4K, Clip nicht abspielbar), Standbild statt Schwarz, Offline-Kopie
# mit der gewählten Stufe, bestehende Layouts Byte für Byte gleich. Das Abspielen selbst prüft der Release-Test im Browser.
import copy, hashlib, io, json, os, re, struct, sys, tempfile, time, unittest

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(WURZEL, "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import layouts as L         # noqa: E402
import stimmung as STI      # noqa: E402
import todo as TODO         # noqa: E402
from meldung import Meldung  # noqa: E402

NEU = ("bachlauf", "regen", "brandung", "aquarium", "schneefall", "wolken", "wiese", "polarlichter")
MB = 1_000_000


def lesen(*p):
    with open(os.path.join(WURZEL, *p), encoding="utf-8") as f:
        return f.read()


def layout(**opt):
    return {"id": "lobby", "name": "Lobby", "elemente": [{"id": "s", "typ": "stimmung", "x": 2, "y": 2, "w": 16, "h": 9, "optionen": opt}]}


def opt(**o):
    return L.pruefe_layout(layout(**o))["elemente"][0]["optionen"]


def jpeg_groesse(pfad):
    """Breite und Höhe aus dem SOF-Block einer JPEG-Datei (ohne Bibliothek)."""
    with open(pfad, "rb") as f:
        d = f.read()
    i = 2
    while i < len(d):
        marke, laenge = d[i + 1], struct.unpack(">H", d[i + 2:i + 4])[0]
        if marke in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", d[i + 5:i + 9])
            return w, h
        i += 2 + laenge
    return None


class Varianten(unittest.TestCase):
    def test_gruppen(self):
        self.assertEqual([g for g, _ in STI.GRUPPEN], ["feuer", "wasser", "natur", "himmel"])
        g = dict(STI.GRUPPEN)
        self.assertEqual(g["feuer"][:4], ("kamin", "lagerfeuer", "feuerschale", "kerzen"))          # die vier aus 0.91 zuerst
        self.assertEqual(g["wasser"], ("bachlauf", "regen", "brandung", "aquarium"))
        self.assertEqual(g["natur"], ("wiese", "schneefall"))
        self.assertEqual(g["himmel"], ("wolken", "polarlichter"))
        self.assertEqual(len(STI.VARIANTEN), len(set(STI.VARIANTEN)))
        self.assertTrue(set(NEU) <= set(STI.VARIANTEN))

    def test_designer_kennt_dieselben_gruppen(self):
        js = lesen("cockpit", "signagecast", "layout.js")
        for gruppe, vs in STI.GRUPPEN:
            self.assertIn(f'{gruppe}: [{", ".join(json.dumps(v) for v in vs)}]', re.sub(r"\s+", " ", js), gruppe)
        self.assertIn('STIMMUNG_OHNE_4K = ["lagerfeuer", "feuerschale"]', js)
        for sprache in ("de", "en"):                                       # Name jeder Variante und Gruppe in beiden Sprachen
            d = lesen("cockpit", "signagecast", "layout-daten.js")
            for v in STI.VARIANTEN:
                self.assertGreaterEqual(len(re.findall(rf"\b{v}: \"", d)), 2, v)
            for gruppe, _ in STI.GRUPPEN:
                self.assertGreaterEqual(len(re.findall(rf"\b{gruppe}: \"", d)), 2, gruppe)

    def test_alle_varianten_im_layout(self):
        for v in STI.VARIANTEN:
            self.assertEqual(opt(variante=v)["variante"], v)
        with self.assertRaises(Meldung):
            opt(variante="schnee")


class Clips(unittest.TestCase):
    def test_summen_und_groessen_fest(self):
        for c, d in STI.CLIPS.items():
            self.assertRegex(d["sha256"], r"^[0-9a-f]{64}$", c)
            self.assertIn(d["asset"], (1, 2), c)
            self.assertLessEqual(d["bytes"], (30 if c.endswith("-hoch") else 12) * MB, c)
        self.assertLessEqual(sum(STI.CLIPS[v]["bytes"] for v in NEU), 80 * MB)        # die acht neuen zusammen
        for v in STI.VARIANTEN:
            self.assertIn(v, STI.CLIPS)                                                # Standard gibt es für jede Variante

    def test_stimmung_1_unveraendert(self):
        alt = {"lagerfeuer": ("5c0e646f2345a3695bd87475b9329db1380d834dee58d8b89c1c4e32e6b1717a", 9446417),
               "kamin": ("f8f21c792a8c3e6cd0c78bd1b395cc2f5406d377de58398ce803464c20c38339", 9563016),
               "feuerschale": ("c31b96a6053912edc7e2394063a01fcc731b3066f62bb6ea249dcb0b77375c57", 8541723),
               "kerzen": ("6cd797c410ca68bfe9625a979f3c1fdc7d235012b0179d8d278bf0995634e717", 1648541)}
        self.assertEqual({c for c, d in STI.CLIPS.items() if d["asset"] == 1}, set(alt))
        for c, (h, n) in alt.items():
            self.assertEqual((STI.CLIPS[c]["sha256"], STI.CLIPS[c]["bytes"]), (h, n), c)
        self.assertTrue(STI.QUELLE.endswith("/releases/download/stimmung-1"))
        self.assertTrue(STI.QUELLE2.endswith("/releases/download/stimmung-2"))

    def test_hoch_nur_mit_4k_original(self):
        self.assertNotIn("lagerfeuer", STI.HOCH)                                       # Original 1920 × 1080
        self.assertNotIn("feuerschale", STI.HOCH)                                      # Ausschnitt eines Hochkant-Originals
        self.assertTrue(set(NEU) <= set(STI.HOCH))
        self.assertEqual({c[:-5] for c in STI.CLIPS if c.endswith("-hoch")}, set(STI.HOCH))

    def test_standbilder(self):
        for v in STI.VARIANTEN:
            p = os.path.join(WURZEL, "www", "bilder", "stimmung", v + ".jpg")
            self.assertLess(os.path.getsize(p), 150_000, v)
            self.assertEqual(jpeg_groesse(p), (1280, 720), v)

    def test_route(self):
        self.assertEqual(STI.PFAD.fullmatch("/stimmung/regen-hoch.mp4").group(1), "regen-hoch")
        self.assertEqual(STI.PFAD.fullmatch("/stimmung/regen.mp4").group(1), "regen")
        for p in ("/stimmung/lagerfeuer-hoch.mp4", "/stimmung/regen-hoch-hoch.mp4", "/stimmung/regen-standard.mp4"):
            self.assertIsNone(STI.PFAD.fullmatch(p), p)


class Laden(unittest.TestCase):
    def setUp(self):
        self.alt, self.clips = STI.ORDNER, copy.deepcopy(STI.CLIPS)
        STI.ORDNER = tempfile.mkdtemp()
        STI._fehler.clear(); STI._geprueft.clear(); STI._laeuft.clear()

    def tearDown(self):
        STI.ORDNER = self.alt
        STI.CLIPS.clear(); STI.CLIPS.update(self.clips)
        STI._fehler.clear(); STI._geprueft.clear()

    def test_neue_clips_aus_stimmung_2(self):
        inhalt, adressen = b"regen" * 200, []
        STI.CLIPS["regen-hoch"] = {"sha256": hashlib.sha256(inhalt).hexdigest(), "bytes": len(inhalt), "asset": 2}
        STI.anstossen("regen-hoch", oeffnen=lambda r, timeout: adressen.append(r.full_url) or io.BytesIO(inhalt), warten=True)
        self.assertTrue(STI.vorhanden("regen-hoch"))
        self.assertEqual(adressen, [STI.QUELLE2 + "/regen-hoch.mp4"])

    def test_alte_clips_weiter_aus_stimmung_1(self):
        inhalt, adressen = b"kerze" * 200, []
        STI.CLIPS["kerzen"] = {"sha256": hashlib.sha256(inhalt).hexdigest(), "bytes": len(inhalt), "asset": 1}
        STI.anstossen("kerzen", oeffnen=lambda r, timeout: adressen.append(r.full_url) or io.BytesIO(inhalt), warten=True)
        self.assertEqual(adressen, [STI.QUELLE + "/kerzen.mp4"])

    def test_falsche_summe_auch_bei_hoch(self):
        STI.CLIPS["wolken-hoch"] = {"sha256": "0" * 64, "bytes": 10, "asset": 2}
        STI.anstossen("wolken-hoch", oeffnen=lambda r, timeout: io.BytesIO(b"x" * 10), warten=True)
        self.assertFalse(STI.vorhanden("wolken-hoch"))
        self.assertEqual(os.listdir(STI.ORDNER), [])


class Qualitaet(unittest.TestCase):
    def test_standard_ist_voreinstellung_und_fehlt_im_layout(self):
        self.assertEqual(opt(), {"variante": "kamin", "funken": False})
        self.assertEqual(opt(variante="regen", qualitaet="standard"), {"variante": "regen", "funken": False})
        self.assertEqual(L.TYPEN["stimmung"]["qualitaet"][1], "standard")

    def test_hoch_bleibt_wie_gewaehlt(self):
        for v in STI.HOCH:
            o = opt(variante=v, qualitaet="hoch")
            self.assertEqual(o["qualitaet"], "hoch", v)
            self.assertEqual(opt(**o), o)                                              # zweimal geprüft: gleich (kein Umschalten)

    def test_hoch_ohne_4k_nicht_waehlbar(self):
        for v in set(STI.VARIANTEN) - set(STI.HOCH):
            with self.assertRaises(Meldung) as m:
                opt(variante=v, qualitaet="hoch")
            self.assertEqual(str(m.exception), "Für diese Variante gibt es keine 4K-Aufnahme")
        with self.assertRaises(Meldung):
            opt(variante="regen", qualitaet="ultra")

    def test_funken_nur_bei_feuer(self):
        for v in STI.VARIANTEN:
            self.assertEqual(opt(variante=v, funken=True)["funken"], v in STI.FEUER, v)
        js = lesen("www", "seite.js")
        zonen = js[js.index("const STIMMUNG_FUNKEN"):js.index("function stimmungBauen")]
        self.assertEqual(sorted(re.findall(r"(\w+): \{ x0", zonen)), sorted(STI.FEUER))

    def test_benutzt_die_gewaehlte_stufe(self):
        ls = [L.pruefe_layout(layout(variante="regen", qualitaet="hoch")),
              L.pruefe_layout(dict(layout(variante="kamin"), id="zwei"))]
        self.assertEqual(STI.benutzt(ls), ["kamin", "regen-hoch"])                     # nie beide Stufen „zur Sicherheit“
        self.assertTrue(STI.hoch_benutzt(ls))
        self.assertFalse(STI.hoch_benutzt(ls[1:]))

    def test_bestehende_layouts_byte_gleich(self):
        alt = layout(variante="kamin", funken=True)                                    # so speicherte 0.91/0.92
        self.assertEqual(json.dumps(L.pruefe_layout(copy.deepcopy(alt))["elemente"][0]["optionen"]),
                         json.dumps({"variante": "kamin", "funken": True}))
        hotel = json.loads(lesen("werkzeug", "beispieldaten", "hotel.json"))
        def suchen(x):                                                                 # Element „Stimmung“ irgendwo in der Datei
            if isinstance(x, dict):
                return x if x.get("typ") == "stimmung" else next((r for r in map(suchen, x.values()) if r), None)
            return next((r for r in map(suchen, x) if r), None) if isinstance(x, list) else None
        e = suchen(hotel)
        self.assertEqual(L.pruefe_layout(layout(**e["optionen"]))["elemente"][0]["optionen"], e["optionen"])

    def test_tv_seite_spielt_nur_die_gewaehlte_datei(self):
        js = lesen("www", "seite.js")
        bauen = js[js.index("function stimmungBauen"):js.index("// Seit 0.93: Qualität „Hoch“")]
        self.assertIn('const clip = v + (e.optionen.qualitaet === "hoch" ? "-hoch" : "");', bauen)
        self.assertEqual(re.findall(r"stimmung/\$\{(\w+)\}\.mp4", bauen), ["clip", "clip"])  # kein Rückfall auf eine andere Datei
        self.assertNotRegex(js, r"optionen\.qualitaet\s*=[^=]")                         # die Seite ändert die Wahl nie


class Hinweise(unittest.TestCase):
    def setUp(self):
        STI._gemeldet.clear()
        self.hoch = [L.pruefe_layout(layout(variante="brandung", qualitaet="hoch"))]
        self.std = [L.pruefe_layout(layout(variante="brandung"))]

    def tearDown(self):
        STI._gemeldet.clear()

    def test_geraet_ohne_h265(self):
        STI.melden("g1", "0")
        self.assertEqual(STI.hinweise(self.hoch, "direkt", "g1", 2160), ["sti_h265"])
        self.assertEqual(STI.hinweise(self.std, "direkt", "g1", 2160), [])            # Standard: kein Hinweis
        STI.melden("g2", "1")
        self.assertEqual(STI.hinweise(self.hoch, "direkt", "g2", 2160), [])
        self.assertEqual(STI.hinweise(self.hoch, "direkt", "unbekannt", 2160), [])    # noch nichts gemeldet: kein Verdacht

    def test_stream(self):
        STI.melden("kette:tv", "0")
        self.assertEqual(STI.hinweise(self.hoch, "stream", "kette:tv", 1080), ["sti_herunter", "sti_h265_server"])
        STI.melden("kette:tv", "1")
        self.assertEqual(STI.hinweise(self.hoch, "stream", "kette:tv", 2160), [])
        self.assertEqual(STI.hinweise(self.std, "stream", "kette:tv", 1080), [])

    def test_wiedergabe_gescheitert(self):
        STI.melden("g1", "1", "brandung-hoch,quatsch,../x")
        self.assertEqual(STI.gemeldet("g1"), {"h265": True, "fehler": ["brandung-hoch"]})
        self.assertEqual(STI.hinweise(self.hoch, "direkt", "g1", 2160), ["sti_fehler"])
        self.assertEqual(STI.hinweise(self.std, "direkt", "g1", 2160), [])            # anderer Clip in Gebrauch: erledigt
        STI.melden("g1", "", "")                                                       # Fähigkeit bleibt, Fehler weg
        self.assertEqual(STI.gemeldet("g1"), {"h265": True, "fehler": []})
        STI.melden("g1", "", "brandung-hoch")
        STI._gemeldet["g1"]["zeit"] = time.time() - STI.FEHLER_GILT_S - 1             # Gerät meldet nicht mehr: Fehler veraltet
        self.assertEqual(STI.gemeldet("g1")["fehler"], [])

    def test_speicher_begrenzt(self):
        for i in range(1100):
            STI.melden(f"g{i}", "1")
        self.assertEqual(len(STI._gemeldet), 1000)

    def test_hinweise_aendern_nichts(self):
        vorher = json.dumps(self.hoch)
        STI.melden("g1", "0", "brandung-hoch")
        STI.hinweise(self.hoch, "direkt", "g1", 1080)
        self.assertEqual(json.dumps(self.hoch), vorher)

    def test_uebersicht_und_texte(self):
        self.assertEqual(TODO.art("stimmung:0123abcd"), "warn")
        self.assertIn('stimmung: (w) => [T.todo.stimmung(w.name), "player/" + w.key.slice(9)]', lesen("cockpit", "signagecast", "system.js"))
        for sprache in ("de", "en"):
            t = lesen("cockpit", "signagecast", f"texte-{sprache}.js")
            for k in ("sti_h265", "sti_h265_server", "sti_herunter", "sti_fehler", "stiStandard"):
                self.assertIn(k + ":", t, (sprache, k))
        self.assertIn('sti_h265: "Dieses Gerät kann 4K/H.265 vermutlich nicht abspielen – Standard empfohlen"',
                      lesen("cockpit", "signagecast", "texte-de.js"))

    def test_auf_standard_nur_nach_klick(self):
        g = lesen("cockpit", "signagecast", "geraete.js")
        teil = g[g.index("const stimmungAnbinden"):g.index("const karteBrowser")]
        self.assertIn("if (b) b.onclick = (e) => aktion(", teil)                      # schreibt nur im Klick
        self.assertEqual(teil.count('senden("/api/einstellungen"'), 1)
        d = lesen("cockpit", "signagecast", "layout.js")
        self.assertIn('if (stiStd) stiStd.onclick = () => { ziel.querySelector("[name=o_qualitaet][value=standard]").checked = true;', d)
        self.assertEqual(d.count('[value=standard]").checked = true'), 1)

    def test_warnsymbol_im_designer(self):
        d = lesen("cockpit", "signagecast", "layout.js")
        self.assertIn('stimmungProbleme(LS[LI].id).kann.length ? " ⚠" : ""', d)
        self.assertIn("kann: g.filter((x) => x.h265 === false)", d)
        self.assertIn('${ohne ? " disabled" : ""}', d)                                # „Hoch“ ausgegraut ohne 4K-Aufnahme

    def test_tv_seite_meldet_und_zeigt_standbild(self):
        js = lesen("www", "seite.js")
        self.assertIn("navigator.mediaCapabilities.decodingInfo", js)
        self.assertIn('"&h265=" + STIMMUNG_H265', js)
        self.assertIn('"&sti_fehler=" + encodeURIComponent', js)
        self.assertIn("STIMMUNG_FEHLER.add(clip);", js)
        self.assertIn('d.innerHTML = `<img alt="" src="${esc(bild)}">`;', js[js.index("STIMMUNG_FEHLER.add(clip);"):])
        self.assertIn('headers: { Range: "bytes=0-0" }', js)                          # erst prüfen: fehlt die Datei nur?


class GeraetUndOffline(unittest.TestCase):
    """Hinweise am Gerät aus den Einstellungen und die Offline-Kopie mit der gewählten Stufe."""

    def setUp(self):
        from dienst_ganz import D
        import api_geraete as AG, einstellungen as E
        self.D, self.AG, self.E = D, AG, E
        self.alt, self.alt_ordner, self.clips = D.zustand["einstellungen"], STI.ORDNER, copy.deepcopy(STI.CLIPS)
        STI.ORDNER = tempfile.mkdtemp()
        STI._geprueft.clear(); STI._fehler.clear(); STI._gemeldet.clear()
        inhalt = b"regen in 4k" * 50
        STI.CLIPS["regen-hoch"] = {"sha256": hashlib.sha256(inhalt).hexdigest(), "bytes": len(inhalt), "asset": 2}
        STI.anstossen("regen-hoch", oeffnen=lambda r, timeout: io.BytesIO(inhalt), warten=True)

    def tearDown(self):
        self.D.zustand["einstellungen"] = self.alt
        STI.ORDNER = self.alt_ordner
        STI.CLIPS.clear(); STI.CLIPS.update(self.clips)
        STI._geprueft.clear(); STI._fehler.clear(); STI._gemeldet.clear()
        self.AG._offline_merker.clear()

    def setzen(self, **o):
        e = self.alt
        self.D.zustand["einstellungen"] = self.E.pruefen(dict(e, layouts=[L.pruefe_layout(layout(**o))] + e["layouts"],
                                                              fernseher=[dict(e["fernseher"][0], id="tv", layout="lobby")]))
        self.AG._offline_merker.clear()

    def test_hinweis_am_browser_geraet(self):
        self.setzen(variante="regen", qualitaet="hoch")
        g = {"id": "0123abcd", "tv": "tv", "modell": "browser"}
        self.assertEqual(self.AG.stimmung_hinweise(g), [])
        STI.melden("0123abcd", "0")
        self.assertEqual(self.AG.stimmung_hinweise(g), ["sti_h265"])
        self.assertEqual(self.D.zustand["einstellungen"]["layouts"][0]["elemente"][0]["optionen"]["qualitaet"], "hoch")

    def test_offline_kopie_mit_gewaehlter_stufe(self):
        self.setzen(variante="regen", qualitaet="hoch")
        alt_anst = STI.anstossen
        STI.anstossen = lambda v, **k: None
        try:
            d = {x["p"]: x for x in self.AG.offline_dateien({"id": "g1", "tv": "tv"})["dateien"]}
        finally:
            STI.anstossen = alt_anst
        self.assertIn("/stimmung/regen-hoch.mp4", d)
        self.assertNotIn("/stimmung/regen.mp4", d)
        self.assertIn("/bilder/stimmung/regen.jpg", d)                                 # Standbild für den Ersatz


if __name__ == "__main__":
    unittest.main()
