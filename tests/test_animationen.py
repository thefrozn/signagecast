# Tests für SignageCast – Animationen der Bausteine (seit 0.90): Datenmodell (Keyframes plus Parameter, Effekte als
# Vorlagen), Prüfung über Layout-API, Import und MCP, Abwärtskompatibilität bestehender Layouts.
import copy, json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import animationen as ANI   # noqa: E402
import api_v1 as API        # noqa: E402
import layouts as L         # noqa: E402
import mcp as MCP           # noqa: E402
import meldung as M         # noqa: E402


def layout(*anim, typ="text"):
    e = {"id": "t", "typ": typ, "x": 1, "y": 1, "w": 8, "h": 2, "optionen": {"text": "Hallo"}}
    if anim:
        e["animationen"] = list(anim)
    return {"id": "test", "name": "Test", "elemente": [e]}


class Effekte(unittest.TestCase):
    """Die Effektliste: Kategorien, Standard-Kacheln, gültige Keyframes, Namen."""

    def test_arten_und_anzahl(self):
        arten = {t: [e for e in ANI.EFFEKTE.values() if e["typ"] == t] for t in ANI.TYPEN}
        self.assertGreaterEqual(len(arten["erscheinen"]), 40)
        self.assertGreaterEqual(len(arten["verschwinden"]), 40)
        self.assertGreaterEqual(len(arten["betonung"]), 12)

    def test_standard_je_art_acht(self):
        for typ, liste in ANI.STANDARD.items():
            self.assertEqual(len(liste), 8, typ)
            self.assertEqual(len(set(liste)), 8, typ)
            for k in liste:
                self.assertEqual(ANI.EFFEKTE[k]["typ"], typ, k)

    def test_keyframes_gueltig_und_stabil(self):
        """Jeder Effekt besteht die eigene Prüfung, und eine zweite Prüfung ändert nichts (Speichern ist stabil)."""
        for k, e in ANI.EFFEKTE.items():
            kf = ANI.keyframes_pruefen(copy.deepcopy(e["keyframes"]))
            self.assertEqual(kf, e["keyframes"], k)
            self.assertEqual(kf[0]["offset"], 0, k)
            self.assertEqual(kf[-1]["offset"], 1, k)
            self.assertTrue(set(kf[0]) - {"offset", "easing"} >= set(kf[-1]) - {"offset", "easing"}, k)

    def test_erscheinen_endet_sichtbar_verschwinden_endet_unsichtbar(self):
        for k, e in ANI.EFFEKTE.items():
            letzter = e["keyframes"][-1]
            if e["typ"] == "erscheinen":
                self.assertEqual(letzter.get("opacity", 1), 1, k)
            if e["typ"] == "verschwinden":
                erster = e["keyframes"][0]
                self.assertEqual(erster.get("opacity", 1), 1, k)
            if e["typ"] == "betonung" and k not in ("ueberschlag", "drehen"):   # zurück in den Ausgangszustand (dort: volle Drehung)
                self.assertEqual({f: v for f, v in e["keyframes"][0].items() if f not in ("offset", "easing")},
                                 {f: v for f, v in letzter.items() if f not in ("offset", "easing")}, k)

    def test_aufwendig(self):
        self.assertFalse(ANI.EFFEKTE["einblenden"]["aufwendig"])
        self.assertFalse(ANI.EFFEKTE["pulsieren"]["aufwendig"])
        for k in ("wischen_links", "teilen_senkrecht", "kreis", "unscharf_einblenden", "hereinkippen_waagrecht", "ueberschlag"):
            self.assertTrue(ANI.EFFEKTE[k]["aufwendig"], k)
        # nur transform/opacity, sonst aufwendig
        for k, e in ANI.EFFEKTE.items():
            felder = {f for x in e["keyframes"] for f in x} - {"offset", "easing", "transformOrigin"}
            if not e["aufwendig"]:
                self.assertLessEqual(felder, {"transform", "opacity"}, k)

    def test_namen(self):
        for sprache in ("name", "name_en"):
            namen = [e[sprache] for e in ANI.EFFEKTE.values()]
            self.assertEqual(len(namen), len(set(namen)), sprache)
        self.assertEqual(ANI.EFFEKTE["einblenden"]["name"], "Einblenden")
        self.assertEqual(ANI.EFFEKTE["herzschlag"]["name"], "Herzschlag")

    def test_liste_mit_messstand(self):
        alt = dict(ANI.MESSUNG)
        try:
            ANI.MESSUNG.clear()
            e = next(x for x in ANI.liste() if x["id"] == "einblenden")
            self.assertEqual(e["gemessen"], {"pi3": False, "pi4": False, "stream": False})     # noch nicht gemessen
            self.assertEqual(e["hinweise"], [])                                                # ohne Messung kein Hinweis
            self.assertTrue(e["standard"])
            ANI.MESSUNG["einblenden"] = {"pi3": {"fps": 18, "fps_video": 12}, "pi4": {"fps": 60, "fps_video": 50},
                                         "stream": {"cpu_mehr": 95.0, "cpu_mehr_video": 15.0}}
            e = next(x for x in ANI.liste() if x["id"] == "einblenden")
            self.assertEqual([h["code"] for h in e["hinweise"]], ["pi3_ruckelt", "stream_last"])
            self.assertEqual(e["gemessen"], {"pi3": True, "pi4": True, "stream": True})
            ANI.MESSUNG["einblenden"] = {"pi3": {"fps": 30, "fps_video": 22}, "stream": {"cpu_mehr": 89.9, "cpu_mehr_video": 99.0}}
            self.assertEqual(ANI.hinweise("einblenden"), [])                                   # Grenzen: 22 fps, 90 Punkte ohne Video
        finally:
            ANI.MESSUNG.clear()
            ANI.MESSUNG.update(alt)


class Messung(unittest.TestCase):
    """Seit 2026-12-09 gemessen: Stream für jeden Effekt, Pi 3/Pi 4 noch nicht; Hinweis nur bei deutlich höherer Last."""

    def test_jeder_effekt_im_stream_gemessen(self):
        for e in ANI.liste():
            self.assertEqual(e["gemessen"], {"pi3": False, "pi4": False, "stream": True}, e["id"])
            m = e["messung"]["stream"]
            self.assertGreaterEqual(min(m["fps"], m["fps_video"]), ANI.GRENZE_FPS, e["id"])

    def test_hinweis_nur_bei_kreis(self):
        mit = sorted(e["id"] for e in ANI.liste() if e["hinweise"])
        self.assertEqual(mit, ["kreis", "kreis_zu", "rauchwolke", "verbrennen", "verzaubern", "zu_staub"])   # seit 0.91 auch Magisch (Nutzer-OK 2026-12-13)
        self.assertEqual(ANI.hinweise("kreis"), [{"code": "stream_last"}])


class Datenmodell(unittest.TestCase):
    """Animation = Keyframes plus Parameter am Baustein; der Effekt füllt sie und bleibt als Kennung stehen."""

    def test_effekt_fuellt_keyframes(self):
        a = ANI.pruefe_animation({"typ": "erscheinen", "effekt": "einblenden"})
        self.assertEqual(a, {"typ": "erscheinen", "effekt": "einblenden", "keyframes": ANI.EFFEKTE["einblenden"]["keyframes"],
                             "dauer_ms": 1000, "verzoegerung_ms": 0, "easing": "ease", "wiederholung": 1})

    def test_parameter(self):
        a = ANI.pruefe_animation({"typ": "betonung", "effekt": "pulsieren", "dauer_ms": "800", "verzoegerung_ms": 2500,
                                  "easing": "cubic-bezier(0.1, 0.7, 1.0, 0.1)", "wiederholung": 0})
        self.assertEqual((a["dauer_ms"], a["verzoegerung_ms"], a["wiederholung"]), (800, 2500, 0))
        self.assertEqual(a["easing"], "cubic-bezier(0.1, 0.7, 1.0, 0.1)")

    def test_eigene_keyframes_bleiben(self):
        """Mitgeschickte Keyframes werden geprüft und behalten (Grundlage einer späteren Zeitleiste)."""
        kf = [{"offset": 0, "opacity": 0, "transform": "translateX(-40px)"}, {"offset": 0.7, "opacity": 1}, {"offset": 1, "transform": "none"}]
        a = ANI.pruefe_animation({"typ": "erscheinen", "effekt": "eigen", "keyframes": kf})
        self.assertEqual(a["effekt"], "eigen")
        self.assertEqual(a["keyframes"][0], {"offset": 0, "opacity": 0, "transform": "translateX(-40px)"})
        self.assertEqual(a["keyframes"][1], {"offset": 0.7, "opacity": 1})
        self.assertEqual(a["keyframes"][2], {"offset": 1, "transform": "none", "opacity": 1})      # Endzustand ergänzt
        a2 = ANI.pruefe_animation({"typ": "erscheinen", "effekt": "einblenden", "keyframes": kf})
        self.assertEqual(a2["effekt"], "einblenden")
        self.assertEqual(len(a2["keyframes"]), 3)

    def test_fehler(self):
        falsch = [
            ({"typ": "auftritt", "effekt": "einblenden"}, "l_anim_typ"),
            ({"typ": "erscheinen", "effekt": "gibtsnicht"}, "l_anim_effekt"),
            ({"typ": "erscheinen", "effekt": ""}, "l_anim_effekt"),
            ({"typ": "verschwinden", "effekt": "einblenden"}, "l_anim_falsch"),
            ({"typ": "erscheinen", "effekt": "eigen"}, "l_anim_keyframes"),
            ({"typ": "erscheinen", "effekt": "einblenden", "wiederholung": 0}, "l_anim_endlos"),
            ({"typ": "erscheinen", "effekt": "einblenden", "dauer_ms": 50}, "e_bereich"),
            ({"typ": "erscheinen", "effekt": "einblenden", "dauer_ms": 20001}, "e_bereich"),
            ({"typ": "erscheinen", "effekt": "einblenden", "verzoegerung_ms": -1}, "e_bereich"),
            ({"typ": "erscheinen", "effekt": "einblenden", "verzoegerung_ms": 60001}, "e_bereich"),
            ({"typ": "betonung", "effekt": "pulsieren", "wiederholung": 101}, "e_bereich"),
            ({"typ": "erscheinen", "effekt": "einblenden", "dauer_ms": "lang"}, "l_anim_wert"),
            ({"typ": "erscheinen", "effekt": "einblenden", "easing": "bounce"}, "l_anim_wert"),
        ]
        for a, code in falsch:
            with self.assertRaises(M.Meldung, msg=str(a)) as k:
                ANI.pruefe_animation(a)
            self.assertEqual(k.exception.code, code, a)
            self.assertIn(code, M.DE)

    def test_keyframes_nur_harmlose_werte(self):
        """Nur erlaubte Eigenschaften und Werte – nichts, was Adressen lädt, Variablen liest oder CSS anhängt."""
        boese = [
            [{"offset": 0, "background": "url(http://x/y.png)"}, {"offset": 1}],
            [{"offset": 0, "transform": "translateX(var(--x))"}, {"offset": 1}],
            [{"offset": 0, "transform": "none; color: red"}, {"offset": 1}],
            [{"offset": 0, "transform": "translateX(calc(1px + 2px))"}, {"offset": 1}],
            [{"offset": 0, "filter": "url(#x)"}, {"offset": 1}],
            [{"offset": 0, "clipPath": "path('M0 0')"}, {"offset": 1}],
            [{"offset": 0, "opacity": 2}, {"offset": 1}],
            [{"offset": 0, "opacity": "x"}, {"offset": 1}],
            [{"offset": 0.5, "opacity": 0}, {"offset": 1}],                   # beginnt nicht bei 0
            [{"offset": 0, "opacity": 0}, {"offset": 0.8}, {"offset": 0.4}],   # nicht aufsteigend
            [{"offset": 0, "opacity": 0}],                                     # zu wenige
            [{"offset": 0, "opacity": 0}] * 31,                                # zu viele
            [{"offset": 0, "easing": "url(x)"}, {"offset": 1}],
            ["text", {"offset": 1}],
        ]
        for kf in boese:
            with self.assertRaises(M.Meldung, msg=str(kf)[:80]):
                ANI.keyframes_pruefen(copy.deepcopy(kf))

    def test_im_layout(self):
        l = L.pruefe_layout(layout({"typ": "betonung", "effekt": "pulsieren", "wiederholung": 3},
                                   {"typ": "erscheinen", "effekt": "zoomen", "verzoegerung_ms": 500}))
        a = l["elemente"][0]["animationen"]
        self.assertEqual([x["typ"] for x in a], ["erscheinen", "betonung"])             # feste Reihenfolge
        self.assertEqual(L.pruefe_layout(l), l)                                          # stabil
        with self.assertRaises(M.Meldung) as k:                                          # je Art höchstens eine
            L.pruefe_layout(layout({"typ": "erscheinen", "effekt": "zoomen"}, {"typ": "erscheinen", "effekt": "einblenden"}))
        self.assertEqual(k.exception.code, "l_anim_doppelt")
        with self.assertRaises(M.Meldung) as k:                                          # Layout-API: Fehler statt Reparatur
            L.pruefe_layout(layout({"typ": "erscheinen", "effekt": "gibtsnicht"}))
        self.assertEqual(k.exception.code, "l_anim_effekt")

    def test_import_repariert(self):
        """Import/KI (save_layout): ungültige Animationen weglassen und melden, gültige behalten."""
        roh = layout({"typ": "erscheinen", "effekt": "einblenden", "dauer_ms": 600}, {"typ": "betonung", "effekt": "gibtsnicht"},
                     {"typ": "verschwinden", "effekt": "ausblenden", "wiederholung": 0})
        l, h = L.import_pruefen(roh)
        self.assertEqual([(x["typ"], x["effekt"], x["dauer_ms"]) for x in l["elemente"][0]["animationen"]], [("erscheinen", "einblenden", 600)])
        self.assertEqual([x.code for x in h], ["l_imp_animation", "l_imp_animation"])
        l, h = L.import_pruefen(layout({"typ": "betonung", "effekt": "x"}))
        self.assertNotIn("animationen", l["elemente"][0])
        l, h = L.import_pruefen(dict(layout(), elemente=[dict(layout()["elemente"][0], animationen="einblenden")]))
        self.assertNotIn("animationen", l["elemente"][0])
        self.assertEqual([x.code for x in h], ["l_imp_animation"])

    def test_format_beschreibung(self):
        t = L.format_beschreibung()
        self.assertIn("## Animations", t)
        for k in ANI.EFFEKTE:
            self.assertIn(f"`{k}`", t)


class Abwaertskompatibel(unittest.TestCase):
    """Bestehende Layouts ohne Animation bleiben unverändert – Byte für Byte."""

    def test_vorlagen_ohne_schluessel(self):
        for sprache in ("de", "en"):
            for l in L.vorlagen(sprache):
                for e in l["elemente"]:
                    self.assertNotIn("animationen", e, (l["id"], e["id"]))
                self.assertEqual(json.dumps(L.pruefe_layout(l), sort_keys=True), json.dumps(l, sort_keys=True))

    def test_leere_liste_wie_keine(self):
        for leer in (None, []):
            e = L.pruefe_layout(dict(layout(), elemente=[dict(layout()["elemente"][0], animationen=leer)]))["elemente"][0]
            self.assertNotIn("animationen", e)
        self.assertEqual(L.pruefe_layout(layout()), L.pruefe_layout(L.pruefe_layout(layout())))

    def test_gespeicherte_einstellungen_alter_version(self):
        """Einstellungen aus 0.89 (ohne Animationen) laden und speichern ergibt dieselben Layouts."""
        import einstellungen as E
        alt = {"layouts": [L.standard(), L.vorlagen()[4]]}
        neu = E.pruefen(copy.deepcopy(alt))
        self.assertEqual(neu["layouts"], alt["layouts"])


class Schnittstellen(unittest.TestCase):
    """MCP-Werkzeuge und REST-Routen setzen Animationen mit Prüfung."""

    def setUp(self):
        self.stand = {"layouts": [L.pruefe_layout(layout())], "fernseher": []}
        self.alt = MCP.anfrage

        def anfrage(m, p, daten=None, roh=False):
            if p == "/api/einstellungen" and m == "GET":
                return {"einstellungen": copy.deepcopy(self.stand)}
            if p == "/api/einstellungen" and m == "POST":
                try:
                    self.stand["layouts"] = [L.pruefe_layout(x) for x in daten["layouts"]]
                except M.Meldung as f:
                    raise MCP.Fehler(str(f)) from None
                return {"ok": True}
            if p == "/api/layouts/animationen":
                return {"ok": True, "effekte": ANI.liste()}
            raise AssertionError(p)
        MCP.anfrage = anfrage

    def tearDown(self):
        MCP.anfrage = self.alt

    def test_liste(self):
        alle = MCP.w_list_animation_effects({})
        self.assertEqual(len(alle), len(ANI.EFFEKTE))
        b = MCP.w_list_animation_effects({"kind": "betonung"})
        self.assertTrue(b and all(x["kind"] == "betonung" for x in b))
        self.assertEqual(sum(x["common"] for x in b), 8)
        self.assertEqual(b[0]["measured"], {"pi3": False, "pi4": False, "stream": True})
        self.assertEqual(next(x for x in alle if x["id"] == "kreis")["notes"], ["stream_last"])

    def test_setzen_und_entfernen(self):
        r = MCP.w_set_element_animation({"layout": "test", "element": "t", "kind": "erscheinen", "effect": "einblenden",
                                         "duration_ms": 700, "delay_ms": 300})
        self.assertEqual(r["animationen"], [{"typ": "erscheinen", "effekt": "einblenden", "dauer_ms": 700, "verzoegerung_ms": 300,
                                             "easing": "ease", "wiederholung": 1}])
        a = self.stand["layouts"][0]["elemente"][0]["animationen"][0]
        self.assertEqual(a["keyframes"], ANI.EFFEKTE["einblenden"]["keyframes"])        # Keyframes gespeichert
        MCP.w_set_element_animation({"layout": "test", "element": "t", "kind": "betonung", "effect": "pulsieren", "repeat": 0})
        self.assertEqual([x["typ"] for x in self.stand["layouts"][0]["elemente"][0]["animationen"]], ["erscheinen", "betonung"])
        MCP.w_set_element_animation({"layout": "test", "element": "t", "kind": "erscheinen", "effect": "zoomen"})   # ersetzt
        self.assertEqual([x["effekt"] for x in self.stand["layouts"][0]["elemente"][0]["animationen"]], ["zoomen", "pulsieren"])
        MCP.w_set_element_animation({"layout": "test", "element": "t", "kind": "erscheinen"})
        MCP.w_set_element_animation({"layout": "test", "element": "t", "kind": "betonung", "effect": ""})
        self.assertNotIn("animationen", self.stand["layouts"][0]["elemente"][0])              # wieder wie vorher

    def test_pruefung(self):
        vorher = copy.deepcopy(self.stand)
        for a in ({"effect": "gibtsnicht"}, {"effect": "ausblenden"}, {"effect": "einblenden", "duration_ms": 5},
                  {"effect": "einblenden", "repeat": 0}, {"effect": "einblenden", "easing": "x"}):
            with self.assertRaises(MCP.Fehler, msg=str(a)):
                MCP.w_set_element_animation(dict({"layout": "test", "element": "t", "kind": "erscheinen"}, **a))
        for a in ({"layout": "fehlt"}, {"element": "fehlt"}, {"kind": "auftritt"}):
            with self.assertRaises(MCP.Fehler, msg=str(a)):
                MCP.w_set_element_animation(dict({"layout": "test", "element": "t", "kind": "erscheinen", "effect": "einblenden"}, **a))
        self.assertEqual(self.stand, vorher)                                                  # nichts gespeichert

    def test_werkzeuge_und_routen(self):
        self.assertFalse(MCP.WERKZEUGE["list_animation_effects"][3])
        self.assertTrue(MCP.WERKZEUGE["set_element_animation"][3])
        self.assertEqual(MCP.WERKZEUGE["set_element_animation"][2]["required"], ["layout", "element", "kind"])
        routen = {(m, p): w for m, p, w, _ in API.ROUTEN}
        self.assertEqual(routen[("GET", "/animationen")], "list_animation_effects")
        self.assertEqual(routen[("PUT", "/layouts/{layout}/elemente/{element}/animationen/{kind}")], "set_element_animation")
        self.assertEqual(routen[("DELETE", "/layouts/{layout}/elemente/{element}/animationen/{kind}")], "set_element_animation")


if __name__ == "__main__":
    unittest.main()
