# Tests für SignageCast – Live-Videos: Streamliste, Themen, Herkunft, YouTube-API und -Stream, Abruf-Protokoll (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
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


class Streamliste(unittest.TestCase):
    """Seit 0.31: Nachtliste mit „hell ab“, Vorabprüfung, Grenze nur für Tag-Streams (ohne YouTube)."""
    MORGEN = calendar.timegm((2026, 3, 20, 5, 0, 0))      # Äquinoktium, am Ort 0°/0° kurz vor Sonnenaufgang
    ABEND = calendar.timegm((2026, 3, 20, 18, 5, 0))      # gerade unter 3° gesunken

    def setUp(self):
        self.e = E.pruefen({})
        self.s = ST.Streams(lambda: self.e)

    def strom(self, **k):
        return dict({"art": "video", "name": "x", "kategorie": "neu", "breite": 0.0, "laenge": 0.0, "aktiv": True}, **k)

    def test_hell_ab_minutengenau(self):
        h = ST.hell_ab(0, 0, 3, self.MORGEN)
        self.assertGreater(h, self.MORGEN + 3600)
        self.assertGreaterEqual(ST.sonnenhoehe(0, 0, h), 3)
        self.assertLess(ST.sonnenhoehe(0, 0, h - 60), 3)
        self.assertEqual(ST.hell_ab(0, 0, 3, self.MORGEN + 6 * 3600), self.MORGEN + 6 * 3600)   # schon Tag
        self.assertIsNone(ST.hell_ab(89.9, 0, 3, calendar.timegm((2026, 12, 21, 12, 0, 0))))   # Polarnacht

    def test_angebotene_aufloesung(self):
        seite = 'x var ytInitialPlayerResponse = {"streamingData": {"adaptiveFormats": [{"height": 480}, {"height": 1080}, ' \
                '{"mimeType": "audio/mp4"}]}};var meta = {};'
        self.assertEqual(ST.angebotene_hoehe(seite), 1080)
        self.assertIsNone(ST.angebotene_hoehe("kaputt"))
        self.assertIsNone(ST.angebotene_hoehe("ytInitialPlayerResponse = {nicht json"))
        self.assertEqual([ST.stufe_aus_hoehe(h) for h in (2160, 1080, 720, 480, 144, None)],
                         ["hd2160", "hd1080", "hd720", "large", "tiny", None])

    def test_zustaende(self):
        tag = self.MORGEN + 6 * 3600
        qc = {"a": {"video_id": "a", "live": True, "hoehe": 1080, "geprueft": tag},
              "q": {"video_id": "q", "live": True, "hoehe": 480, "geprueft": tag},
              "n": {"video_id": "n", "live": False, "geprueft": tag}}
        st = {"p": {"strikes": 1, "zeit": tag - 600}, "g": {"strikes": 3}}
        z = lambda sid, s, t=tag: self.s._zustand(sid, s, self.e, qc, st, t)[0]
        self.assertEqual(z("a", self.strom()), "bereit")
        self.assertEqual(z("q", self.strom()), "qualitaet")
        self.assertEqual(z("q", self.strom(geschuetzt=True)), "bereit")
        self.assertEqual(z("n", self.strom()), "nicht_live")
        self.assertEqual(z("p", self.strom()), "pause")
        self.assertEqual(z("p", self.strom(), tag + 3 * 3600), "bereit")          # Pause (sperre_h 2) vorbei
        self.assertEqual(z("g", self.strom()), "gesperrt")
        self.assertEqual(z("a", self.strom(breite=None, laenge=None)), "ohne_ort")
        self.assertEqual(z("k", self.strom(art="kanal")), "ungeprueft")
        self.assertEqual(z("a", self.strom(aktiv=False)), "inaktiv")
        zn, an = self.s._zustand("a", self.strom(), self.e, qc, st, self.MORGEN)
        self.assertEqual((zn, an["nachlauf"]), ("nacht", False))
        self.assertGreater(an["hell_ab"], self.MORGEN)
        self.assertTrue(self.s._zustand("a", self.strom(), self.e, qc, st, self.ABEND)[1]["nachlauf"])
        self.assertFalse(self.s._zustand("q", self.strom(), self.e, qc, st, self.ABEND)[1]["nachlauf"])  # war nicht bereit

    def test_pruefplan_vorrang(self):
        jetzt = calendar.timegm((2026, 3, 20, 6, 0, 0))        # 0°/0°: in ~20 min hell; 90°O: Tag; 90°W: Nacht
        d = {"streams": {"bald": self.strom(), "tag": self.strom(laenge=90.0), "frisch": self.strom(laenge=90.0),
                         "nacht": self.strom(laenge=-90.0), "nacht_frisch": self.strom(laenge=-90.0),
                         "ohne": self.strom(breite=None, laenge=None)}}
        qc = {"bald": {"geprueft": jetzt - 3600}, "tag": {"geprueft": jetzt - 3 * 3600}, "frisch": {"geprueft": jetzt - 60},
              "nacht": {"geprueft": jetzt - 7 * 3600}, "nacht_frisch": {"geprueft": jetzt - 3600}}
        self.assertEqual([sid for sid, _ in self.s._pruefplan(d, self.e, qc, jetzt)], ["bald", "tag", "nacht"])

    def test_grenze_zaehlt_nur_tag(self):
        tag = self.MORGEN + 6 * 3600
        st = {f"t{i}": self.strom(herkunft="entdeckt", zuletzt_gefunden=f"2026-03-1{i}") for i in range(3)}
        st.update({f"n{i}": self.strom(laenge=180.0, herkunft="entdeckt", zuletzt_gefunden=f"2026-03-0{i + 1}") for i in range(2)})
        st["o"] = self.strom(breite=None, laenge=None, herkunft="entdeckt", zuletzt_gefunden="2026-03-19")
        st["f"] = self.strom(laenge=90.0, herkunft="fest")
        self.assertEqual(ST.Streams.ueberzaehlig(st, 2, self.e["video"], tag), ["t0"])   # Nacht/ohne Ort zählen nicht
        alt = ST.MAX_GEFUNDEN_GESAMT
        try:
            ST.MAX_GEFUNDEN_GESAMT = 4
            # 6 gefundene, höchstens 4: zuerst der ohne Ort, dann der am längsten nicht mehr gefundene
            self.assertEqual(sorted(ST.Streams.ueberzaehlig(st, 10, self.e["video"], tag)), ["n0", "o"])
        finally:
            ST.MAX_GEFUNDEN_GESAMT = alt

    def test_vorabpruefung(self):
        jetzt = time.time()
        ST.schreib(ST.STREAMS, {"streams": {"aaaaaaaaaaa": self.strom(), "bbbbbbbbbbb": self.strom()}, "abgelehnt": []})
        ST.schreib(ST.CACHE, {"quellen": {"aaaaaaaaaaa": {"video_id": "aaaaaaaaaaa", "live": True, "geprueft": jetzt - 60},
                                          "bbbbbbbbbbb": {"video_id": "bbbbbbbbbbb", "live": True, "geprueft": jetzt - 3600}}})
        gesehen = []
        self.s._pruefen = lambda a, anlass="pruefung": gesehen.extend(sid for sid, _ in a) or len(a)
        self.assertFalse(self.s.vormerken(["kaputt", 5]))
        self.assertTrue(self.s.vormerken(["aaaaaaaaaaa", "bbbbbbbbbbb"]))
        self.assertEqual(self.s.vorpruefen(), 1)
        self.assertEqual(gesehen, ["bbbbbbbbbbb"])                   # frisch geprüfte nicht noch einmal
        self.s.vor_zeiten = [time.time()] * ST.VOR_MAX                # Grenze je 5 min erreicht
        self.s.vormerken(["bbbbbbbbbbb"])
        self.assertEqual(self.s.vorpruefen(), 0)

    def test_liste_nur_bereit_und_nachlauf(self):
        ST.schreib(ST.STREAMS, {"streams": {"aaaaaaaaaaa": self.strom(), "bbbbbbbbbbb": self.strom(breite=None, laenge=None)},
                                "abgelehnt": []})
        ST.schreib(ST.CACHE, {"quellen": {"aaaaaaaaaaa": {"video_id": "aaaaaaaaaaa", "live": True, "hoehe": 1080, "geprueft": 1}}})
        alt = ST.time.time
        try:
            ST.time.time = lambda: self.ABEND
            l = self.s.liste_bauen()
            self.assertEqual([(x["video_id"], x["nachlauf"]) for x in l], [("aaaaaaaaaaa", True)])
            ST.time.time = lambda: self.ABEND + 3600
            self.assertEqual(self.s.liste_bauen(), [])
            self.assertEqual(self.s.zustaende["bbbbbbbbbbb"]["zustand"], "ohne_ort")
        finally:
            ST.time.time = alt


class Allgemein0311(unittest.TestCase):
    """Seit 0.31.1: allgemeine Störung – Strikes der Serie zurücknehmen, währenddessen keine neuen."""

    def setUp(self):
        self.e = E.pruefen({})
        self.s = ST.Streams(lambda: self.e)
        ST.schreib(ST.STREAMS, {"streams": {}, "abgelehnt": []})
        ST.schreib(ST.STRIKES, {"ccccccccccc": {"strikes": 1, "gruende": ["2026-10-01 10:00 puffert"]}})

    def test_serie_zuruecknehmen(self):
        for v in ("aaaaaaaaaaa", "bbbbbbbbbbb"):
            self.assertTrue(self.s.strike(v, "aufloesung"))
        self.assertTrue(self.s.strike("ddddddddddd", "puffert"))
        self.assertFalse(self.s.allgemein_melden("quatsch"))
        self.assertTrue(self.s.allgemein_melden("aufloesung"))
        st = self.s.strikes()
        for v in ("aaaaaaaaaaa", "bbbbbbbbbbb"):
            self.assertEqual(st[v]["strikes"], 0)
            self.assertNotIn("zeit", st[v])                            # keine Pause mehr
            self.assertTrue(st[v]["gruende"][-1].endswith("aufloesung (allgemein)"))
        self.assertEqual(st["ddddddddddd"]["strikes"], 1)               # anderer Grund bleibt
        self.assertEqual(st["ccccccccccc"]["strikes"], 1)               # alter Strike bleibt
        self.assertEqual(self.s.allgemein_aktiv()["grund"], "aufloesung")
        # währenddessen zählt derselbe Grund nicht, ein anderer schon
        self.s.strike("eeeeeeeeeee", "aufloesung")
        self.s.strike("fffffffffff", "steht")
        st = self.s.strikes()
        self.assertEqual(st["eeeeeeeeeee"]["strikes"], 0)
        self.assertTrue(st["eeeeeeeeeee"]["gruende"][-1].endswith("(allgemein)"))
        self.assertEqual(st["fffffffffff"]["strikes"], 1)
        # erneute Meldung nimmt nichts doppelt zurück
        self.s.allgemein_melden("aufloesung")
        self.assertEqual(self.s.strikes()["ddddddddddd"]["strikes"], 1)
        self.assertTrue(self.s.allgemein_melden("aufloesung", ende=True))
        self.assertIsNone(self.s.allgemein_aktiv())

    def test_wache_beendet(self):
        self.s.allgemein_melden("aufloesung")
        m = {"id": "aaaaaaaaaaa", "zustand": 1, "stufe": "medium"}
        self.s.wache_melden(m, None)
        self.assertIsNotNone(self.s.allgemein_aktiv())               # 360p: weiter gestört
        self.s.wache_melden(dict(m, stufe="hd1080"), None)
        self.assertIsNotNone(self.s.allgemein_aktiv())               # gut, aber noch keine Minute
        self.s.allgemein["gut_seit"] -= ST.ALLGEMEIN_GUT_S
        self.s.wache_melden(dict(m, stufe="hd1080"), None)
        self.assertIsNone(self.s.allgemein_aktiv())

    def test_ohne_meldung_vorbei(self):
        self.s.allgemein_melden("puffert")
        self.s.allgemein["zeit"] -= ST.ALLGEMEIN_GUELTIG_S + 1
        self.assertIsNone(self.s.allgemein_aktiv())
        self.s.strike("aaaaaaaaaaa", "puffert")
        self.assertEqual(self.s.strikes()["aaaaaaaaaaa"]["strikes"], 1)


class OhneGlobalenVideoschalter0311(unittest.TestCase):
    def test_aus_gilt_fuer_jeden_fernseher(self):
        s = E.pruefen({"video": {"aktiv": False}, "fernseher": [{"id": "tv", "video": True}, {"id": "tv2", "video": True}]})
        self.assertTrue(s["video"]["aktiv"])
        self.assertEqual([t["video"] for t in s["fernseher"]], [False, False])
        s = E.pruefen({"fernseher": [{"id": "tv", "video": True}]})
        self.assertEqual([t["video"] for t in s["fernseher"]], [True])


class Kategorien037(unittest.TestCase):
    """Seit 0.37: Kategorien editierbar – eigene anlegen, eingebaute ändern, löschen, einsortieren."""

    def setUp(self):
        self.e = E.pruefen({})
        self.s = ST.Streams(lambda: self.e)
        ST.schreib(ST.STRIKES, {})
        ST.schreib(ST.CACHE, {"quellen": {}, "pause_bis": 0})

    def eigene(self, **k):
        return dict({"id": "kraniche", "name": "Kraniche", "gruppe": "tiere", "begriffe": ["crane live cam"],
                     "woerter": ["crane", "kranich"]}, **k)

    def test_pruefen(self):
        ks = E.pruefen({"kategorien": [self.eigene()]})["kategorien"]
        self.assertEqual([k["id"] for k in ks], E.KATEGORIEN + ["kraniche"])           # eingebaute kommen wieder dazu
        self.assertFalse(ks[-1]["eingebaut"])
        self.assertTrue(ks[0]["eingebaut"])
        with self.assertRaises(E.Fehler):
            E.pruefen({"kategorien": [self.eigene(name="")]})                         # eigene braucht Namen
        with self.assertRaises(E.Fehler):
            E.pruefen({"kategorien": [self.eigene(woerter=["(kaputt"])]})              # ungültiges Muster
        with self.assertRaises(E.Fehler):
            E.pruefen({"kategorien": [self.eigene(), self.eigene()]})                  # doppelt
        with self.assertRaises(E.Fehler):
            E.pruefen({"kategorien": [self.eigene(id=f"k{i:02d}") for i in range(E.KAT_MAX)]})
        with self.assertRaises(E.Fehler):
            E.pruefen({"kategorien": [self.eigene(begriffe=[f"b{i}" for i in range(E.KAT_BEGRIFFE_MAX + 1)])]})   # Anfragen begrenzt
        neu = E.pruefen({"kategorien": [{"id": "neu", "begriffe": ["x"], "woerter": ["y"]}]})["kategorien"]
        self.assertEqual(next(k for k in neu if k["id"] == "neu")["begriffe"], [])     # „neu“ ohne Suche

    def test_standard_folgt_updates(self):
        e = E.pruefen({})
        safari = next(k for k in e["kategorien"] if k["id"] == "safari")
        self.assertTrue(safari["standard"])
        alt = json.loads(json.dumps(e))                                             # Datei einer älteren Version
        next(k for k in alt["kategorien"] if k["id"] == "safari")["woerter"] = ["elephant"]
        self.assertEqual(next(k for k in E.pruefen(alt)["kategorien"] if k["id"] == "safari")["woerter"], safari["woerter"])
        geaendert = json.loads(json.dumps(e))                                       # vom Nutzer geändert (ohne Merker)
        k = next(k for k in geaendert["kategorien"] if k["id"] == "safari")
        k.pop("standard"); k["woerter"] = ["elephant"]
        neu = next(k for k in E.pruefen(geaendert)["kategorien"] if k["id"] == "safari")
        self.assertEqual((neu["woerter"], neu["standard"]), (["elephant"], False))
        self.assertEqual(next(k for k in E.pruefen(E.pruefen(geaendert))["kategorien"] if k["id"] == "safari")["woerter"], ["elephant"])

    def test_fernseher_und_global(self):
        e = E.pruefen({"kategorien": [self.eigene()], "video": {"kategorien_aus": ["kraniche", "weg"], "kategorien_bekannt": E.KATEGORIEN},
                       "fernseher": [{"id": "tv", "kategorien_aus": ["kraniche", "weg"]}]})
        self.assertEqual(e["video"]["kategorien_aus"], ["kraniche"])
        self.assertEqual(e["fernseher"][0]["kategorien_aus"], ["kraniche"])
        e2 = E.pruefen(dict(e, kategorien=[]))                                       # gelöscht: Verweise verschwinden
        self.assertEqual(e2["video"]["kategorien_aus"], [])
        self.assertEqual(e2["fernseher"][0]["kategorien_aus"], [])
        e3 = E.pruefen({"kategorien": [self.eigene()], "video": {"takt_min": 3, "kategorien_bekannt": E.KATEGORIEN}})
        self.assertNotIn("kraniche", e3["video"]["kategorien_aus"])                   # neue eigene startet an

    def test_suche_und_einsortieren(self):
        self.e = E.pruefen({"kategorien": [self.eigene()]})
        ST.schreib(ST.STREAMS, {"streams": {
            "alt00000001": {"kategorie": "neu", "herkunft": "entdeckt", "titel": "Grizzly bear live cam Alaska", "name": "x",
                            "zuletzt_gefunden": time.strftime("%Y-%m-%d")},
            "alt00000002": {"kategorie": "neu", "herkunft": "entdeckt", "titel": "Bear cam", "name": "x", "kategorie_fest": True,
                            "zuletzt_gefunden": time.strftime("%Y-%m-%d")},
            "alt00000003": {"kategorie": "neu", "herkunft": "fest", "titel": "Bear cam", "name": "x"},
            "alt00000004": {"kategorie": "geloescht", "herkunft": "fest", "titel": "irgendwas", "name": "x"}}, "abgelehnt": []})
        treffer = {"crane live cam": [("kkkkkkkkkkk", "Sandhill crane nest live cam"), ("lllllllllll", "Construction site live")],
                   "bird feeder live cam": [("vvvvvvvvvvv", "Bird feeder live cam Cornell")]}
        self.s._suche = lambda b: treffer.get(b, [])
        alt = ST.oembed
        try:
            ST.oembed = lambda vid: True
            self.s.suchen()
        finally:
            ST.oembed = alt
        d = self.s.alle()["streams"]
        self.assertEqual(d["kkkkkkkkkkk"]["kategorie"], "kraniche")
        self.assertNotIn("lllllllllll", d)                                             # Titel ohne Wörter der Kategorie
        self.assertEqual(d["vvvvvvvvvvv"]["kategorie"], "vogel")                       # Tiersuche: einsortiert
        self.assertEqual(d["alt00000001"]["kategorie"], "baer")                        # alter Fund aus „neu“
        self.assertEqual(d["alt00000002"]["kategorie"], "neu")                         # von Hand gesetzt: bleibt
        self.assertEqual(d["alt00000003"]["kategorie"], "neu")                         # feste: bleiben
        self.assertEqual(d["alt00000004"]["kategorie"], "neu")                         # Kategorie gibt es nicht mehr

    def test_loeschen_verschiebt(self):
        self.e = E.pruefen({"kategorien": [self.eigene()]})
        ST.schreib(ST.STREAMS, {"streams": {"kkkkkkkkkkk": {"kategorie": "kraniche", "herkunft": "fest", "name": "x"}}, "abgelehnt": []})
        self.e = E.pruefen(dict(self.e, kategorien=[k for k in self.e["kategorien"] if k["id"] != "kraniche"]))
        self.assertEqual(self.s.einsortieren({"kraniche": "vogel"}), 1)
        self.assertEqual(self.s.alle()["streams"]["kkkkkkkkkkk"]["kategorie"], "vogel")

    def test_ohne_tag_eigene(self):
        self.e = E.pruefen({"kategorien": [self.eigene(id="mond", name="Mond", gruppe="themen", ohne_tag=True)]})
        jetzt = time.time()
        ST.schreib(ST.STREAMS, {"streams": {"mmmmmmmmmmm": {"art": "video", "name": "Mond", "kategorie": "mond",
                                                            "breite": None, "laenge": None, "aktiv": True}}, "abgelehnt": []})
        ST.schreib(ST.CACHE, {"quellen": {"mmmmmmmmmmm": {"video_id": "mmmmmmmmmmm", "live": True, "hoehe": 1080, "geprueft": jetzt}}})
        self.assertEqual([x["video_id"] for x in self.s.liste_bauen()], ["mmmmmmmmmmm"])

    def test_kurzname_nie_leer(self):
        self.assertEqual(ST.Streams.kurzname("LIVE - Earth from space"), "Earth from space")
        self.assertEqual(ST.Streams.kurzname("🔴 LIVE | Planet Earth from the ISS"), "Planet Earth from the ISS")
        self.assertEqual(ST.Streams.kurzname("Nubble Lighthouse, York – LIVE"), "Nubble Lighthouse, York")

    def test_aendern_von_hand(self):
        ST.schreib(ST.STREAMS, {"streams": {"kkkkkkkkkkk": {"kategorie": "neu", "herkunft": "entdeckt", "name": "x"}}, "abgelehnt": []})
        self.s.aendern("kkkkkkkkkkk", {"kategorie": "gibtsnicht"})
        self.assertEqual(self.s.alle()["streams"]["kkkkkkkkkkk"]["kategorie"], "neu")
        self.s.aendern("kkkkkkkkkkk", {"kategorie": "zoo"})
        self.assertTrue(self.s.alle()["streams"]["kkkkkkkkkkk"]["kategorie_fest"])


class Themen032(unittest.TestCase):
    """Seit 0.32: Themen ohne Tiere – neu bei bestehenden Installationen aus, eigene Suche, Weltraum ohne Tag/Nacht."""

    def setUp(self):
        self.e = E.pruefen({})
        self.s = ST.Streams(lambda: self.e)

    def test_neue_kategorien_bei_alter_installation_aus(self):
        self.assertEqual(E.pruefen({})["video"]["kategorien_aus"], [])                 # neue Installation: alles an
        alt = E.pruefen({"video": {"takt_min": 3, "kategorien_aus": ["affen"]}})      # von vor 0.32
        self.assertEqual(alt["video"]["kategorien_aus"], ["affen"] + E.THEMEN_KATEGORIEN)
        alt["video"]["kategorien_aus"].remove("stadt")                                # Nutzer schaltet Städte ein
        self.assertNotIn("stadt", E.pruefen(alt)["video"]["kategorien_aus"])           # bleibt an
        self.assertEqual({k["id"] for k in E.pruefen({})["kategorien"] if k["gruppe"] == "themen"}, set(E.THEMEN_KATEGORIEN))

    def test_suche_je_thema(self):
        self.e["video"]["kategorien_aus"] = ["bahn"]
        ST.schreib(ST.STREAMS, {"streams": {}, "abgelehnt": []})
        ST.schreib(ST.STRIKES, {})
        ST.schreib(ST.CACHE, {"quellen": {}, "pause_bis": 0})
        gefragt = []
        treffer = {"times square live cam": [("aaaaaaaaaaa", "Times Square LIVE cam New York"),
                                             ("eeeeeeeeeee", "Times Square crossroads live"),
                                             ("fffffffffff", "Times Square 1560 Broadway live"),
                                             ("bbbbbbbbbbb", "lofi city beats radio")],
                   "iss live earth from space": [("ccccccccccc", "ISS Live – Earth from space")],
                   "waterhole live cam": [("ddddddddddd", "Waterhole cam Kruger")]}
        def suche(b):
            gefragt.append(b)
            return treffer.get(b, [])
        self.s._suche = suche
        alt = ST.oembed
        try:
            ST.oembed = lambda vid: True
            self.s.suchen()
        finally:
            ST.oembed = alt
        d = self.s.alle()["streams"]
        self.assertEqual(d["aaaaaaaaaaa"]["kategorie"], "stadt")
        self.assertIsNotNone(d["aaaaaaaaaaa"]["breite"])                               # Ort aus der Liste der Einstellungen
        self.assertEqual(self.s.ort("Maho Beach St Maarten LIVE"), (18.04, -63.12))     # genaue Orte
        self.assertEqual(self.s.ort("Los Angeles Live Cam · Venice Beach"), (34.01, -118.49))
        self.assertEqual(self.s.ort("Mount Etna Volcano, Sicily, Italy"), (37.75, 14.99))
        self.assertIsNone(self.s.ort("Beach Live Stream on a small island"))
        for titel in ("Ocean Ambience 4K Waves Sounds", "The Wedge Raw Footage | loop", "Maria's Store Cam6 Davao City"):
            self.assertTrue(ST.THEMEN_AUSSCHLUSS.search(titel), titel)
        self.assertNotIn("bbbbbbbbbbb", d)                                             # Musik aussortiert
        self.assertEqual(sum(1 for x in "aef" if x * 11 in d), 2)                         # höchstens 2 vom selben Ort
        self.assertEqual(d["ccccccccccc"]["kategorie"], "weltraum")
        self.assertEqual(d["ddddddddddd"]["kategorie"], "safari")                      # seit 0.37 einsortiert
        self.assertFalse(any(b in gefragt for b in E.KATEGORIEN_STANDARD["bahn"]["begriffe"]))   # ausgeschaltet: keine Anfragen

    def test_themen_eigene_grenze(self):
        heute = time.strftime("%Y-%m-%d")
        st = {"ddddddddddd": {"kategorie": "neu", "breite": 0.0, "laenge": 0.0, "herkunft": "entdeckt", "zuletzt_gefunden": heute}}
        for i in range(ST.THEMA_MAX + 2):                                             # 10 Weltraum-Streams, ohne Ort
            st[f"w{i:010d}"] = {"kategorie": "weltraum", "breite": None, "herkunft": "entdeckt",
                                "zuletzt_gefunden": f"2026-10-{10 + i:02d}"}
        v = dict(self.e["video"], nur_tag=False)
        raus = ST.Streams.ueberzaehlig(st, 1, v)
        self.assertEqual(sorted(raus), ["w0000000000", "w0000000001"])               # die ältesten zwei über der Grenze
        self.assertNotIn("ddddddddddd", raus)                                         # Tier-Platz nicht belegt

    def test_weltraum_ohne_ort_und_nacht(self):
        jetzt = time.time()
        ST.schreib(ST.STREAMS, {"streams": {"ccccccccccc": {"art": "video", "name": "ISS", "kategorie": "weltraum",
                                                            "breite": None, "laenge": None, "aktiv": True}}, "abgelehnt": []})
        ST.schreib(ST.CACHE, {"quellen": {"ccccccccccc": {"video_id": "ccccccccccc", "live": True, "hoehe": 1080, "geprueft": jetzt}}})
        ST.schreib(ST.STRIKES, {})
        self.assertEqual([x["video_id"] for x in self.s.liste_bauen()], ["ccccccccccc"])


class VideoHerkunft061(unittest.TestCase):
    def test_geschaeftsvorlagen_nur_eigene_medien(self):
        vs = {v["id"]: v for v in L.vorlagen("de")}
        for vid in ("praxis", "firma", "hotel", "fitness"):
            v = [e for e in vs[vid]["elemente"] if e["typ"] == "video"]
            self.assertTrue(v and all(e["optionen"]["herkunft"] == "medien" for e in v), vid)
        for vid in ("fenster", "videogross", "nurvideo"):
            self.assertTrue(all(e["optionen"]["herkunft"] == "kanal" for e in vs[vid]["elemente"] if e["typ"] == "video"), vid)

    def test_pruefung(self):
        l = {"id": "test061", "name": "Test", "elemente": [{"id": "video", "typ": "video", "x": 0, "y": 0, "w": 10, "h": 6}]}
        self.assertEqual(L.pruefe_layout(l)["elemente"][0]["optionen"]["herkunft"], "kanal")   # alte Layouts unverändert
        l["elemente"][0]["optionen"] = {"herkunft": "youtube"}
        with self.assertRaises(M.Meldung):
            L.pruefe_layout(l)

    def test_hinweise_wegklicken(self):
        self.assertEqual(E.pruefen({})["hinweise_aus"], [])
        self.assertEqual(E.pruefen({"hinweise_aus": ["musik", "youtube", "musik", "<b>"]})["hinweise_aus"], ["musik", "youtube"])
        self.assertEqual(E.pruefen({"hinweise_aus": "musik"})["hinweise_aus"], [])
        e = E.zusammenfuehren(E.pruefen({}), {"hinweise_aus": ["youtube"]})
        self.assertEqual(E.pruefen(e)["hinweise_aus"], ["youtube"])

    def test_hinweise_sichtbar(self):
        wurzel = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        lese = lambda *p: open(os.path.join(wurzel, *p), encoding="utf-8").read()
        self.assertIn("YouTube erlaubt nur die private", lese("cockpit", "signagecast", "live.js"))
        self.assertIn("videoRecht", __import__("oberflaeche").tv_js())
        self.assertIn('rechtHinweis("musik", T.radioRecht)', __import__("oberflaeche").tv_js())
        # seit der README-Regel (2026-12-03) stehen die Rechtstexte in docs/LEGAL*.md – gleich streng geprüft, und beide
        # READMEs müssen dorthin verlinken
        self.assertIn("**Musik und Ton in der Öffentlichkeit:**", lese("docs", "LEGAL.de.md"))
        self.assertIn("ASCAP", lese("docs", "LEGAL.md"))
        self.assertIn('rechtHinweis("musik", L.musik)', lese("cockpit", "signagecast", "live.js"))
        self.assertIn("## YouTube and commercial use", lese("docs", "LEGAL.md"))
        self.assertIn("## YouTube und gewerbliche Nutzung", lese("docs", "LEGAL.de.md"))
        self.assertIn("(docs/LEGAL.md)", lese("README.md"))
        self.assertIn("(docs/LEGAL.de.md)", lese("README.de.md"))
        self.assertIn('quelle = "medien" if any(', __import__("dienst_ganz").quelltext())


class YoutubeApi063(unittest.TestCase):
    """Seit 0.63: Suche und Prüfung über die YouTube Data API, wenn ein Schlüssel eingetragen ist; sonst wie bisher."""
    K = "AIza" + "x" * 35

    def setUp(self):
        self.e = E.pruefen({})
        self.s = ST.Streams(lambda: self.e)
        ST.schreib(ST.STRIKES, {})
        ST.schreib(ST.CACHE, {"quellen": {}, "pause_bis": 0})
        self.anfragen = []
        ST._verbrauch_geladen = True                  # Zähler unabhängig von anderen Tests (seit 0.64.1 gespeichert)
        with ST.api_sperre:
            ST.api_verbrauch.update(tag=ST._pazifik_tag(), einheiten=0)
        if os.path.exists(ST.VERBRAUCH):
            os.remove(ST.VERBRAUCH)

    def fake(self, antworten):
        """urlopen-Ersatz: liefert je API-Art (videos/search) eine Antwort, merkt sich alle Adressen."""
        from unittest import mock
        import io
        def auf(req, timeout=None):
            url = req.full_url if hasattr(req, "full_url") else req
            self.anfragen.append(url)
            art = url.split("/youtube/v3/")[1].split("?")[0] if "/youtube/v3/" in url else "seite"
            a = antworten[art]
            if isinstance(a, Exception):
                raise a
            return io.BytesIO(json.dumps(a).encode())
        return mock.patch("urllib.request.urlopen", auf)

    def test_einstellung_geheim(self):
        self.assertEqual(E.pruefen({})["suche"]["api_schluessel"], "")
        self.assertEqual(E.pruefen({"suche": {"api_schluessel": self.K}})["suche"]["api_schluessel"], self.K)
        with self.assertRaises(E.Fehler):
            E.pruefen({"suche": {"api_schluessel": "kurz"}})
        with self.assertRaises(E.Fehler):
            E.pruefen({"suche": {"api_schluessel": self.K + "&x=1"}})
        d = __import__("dienst_ganz").quelltext()
        self.assertIn('suche=dict(e["suche"], api_schluessel=Q.MASKE', d)          # maskiert in der Verwaltung
        self.assertIn('suche=dict(e["suche"], api_schluessel=""),', d)              # nicht in Sicherungen ohne Geheimnisse

    def test_pruefen_ueber_api(self):
        self.e["suche"]["api_schluessel"] = self.K
        auftraege = [("aaaaaaaaaaa", {"art": "video"}), ("bbbbbbbbbbb", {"art": "video"}), ("ccccccccccc", {"art": "video"})]
        ST.schreib(ST.CACHE, {"quellen": {"aaaaaaaaaaa": {"video_id": "aaaaaaaaaaa", "hoehe": 1080}}, "pause_bis": 0})
        antw = {"videos": {"items": [
            {"id": "aaaaaaaaaaa", "snippet": {"liveBroadcastContent": "live", "title": "A"}, "status": {"embeddable": True, "privacyStatus": "public"}},
            {"id": "bbbbbbbbbbb", "snippet": {"liveBroadcastContent": "live"}, "status": {"embeddable": False, "privacyStatus": "public"}},
            {"id": "ccccccccccc", "snippet": {"liveBroadcastContent": "none"}, "status": {"embeddable": True, "privacyStatus": "public"}}]}}
        with self.fake(antw):
            self.assertEqual(self.s._pruefen(auftraege), 3)
        self.assertEqual(len(self.anfragen), 1)                                         # alle in einer Anfrage
        self.assertTrue(all("googleapis.com" in u for u in self.anfragen))              # keine YouTube-Seite
        q = ST.lies(ST.CACHE, {})["quellen"]
        self.assertTrue(q["aaaaaaaaaaa"]["live"])
        self.assertEqual(q["aaaaaaaaaaa"]["hoehe"], 1080)                               # bekannte Auflösung bleibt
        self.assertFalse(q["bbbbbbbbbbb"]["live"])                                      # nicht einbettbar
        self.assertFalse(q["ccccccccccc"]["live"])                                      # nicht live

    def test_kontingent_pausiert_bis_morgen(self):
        import urllib.error, io
        self.e["suche"]["api_schluessel"] = self.K
        f = urllib.error.HTTPError("u", 403, "x", {}, io.BytesIO(json.dumps({"error": {"errors": [{"reason": "quotaExceeded"}]}}).encode()))
        with self.fake({"videos": f}):
            self.assertEqual(self.s._pruefen([("aaaaaaaaaaa", {"art": "video"})]), 0)
        self.assertGreater(ST.lies(ST.CACHE, {})["pause_bis"], time.time() + 60)
        self.assertEqual(self.s.uebersicht()["abruf"]["fehler"], "quotaExceeded")
        self.assertNotIn("key=", json.dumps(self.s.status))                            # Schlüssel nie im Status

    def test_suche_ueber_api(self):
        self.e["suche"]["api_schluessel"] = self.K
        self.e["suche"]["begriffe"] = ["bear live cam"]
        for k in self.e["kategorien"]:
            k["begriffe"] = []
        antw = {"search": {"items": [{"id": {"videoId": "ddddddddddd"}, "snippet": {"title": "Brown Bear Live Cam &amp; River"}}]},
                "videos": {"items": []}}
        with self.fake(antw):
            r = self.s.suchen()
        self.assertTrue(r["api"])
        self.assertTrue(all("googleapis.com" in u for u in self.anfragen))
        self.assertIn("eventType=live", self.anfragen[0])
        self.assertIn("videoEmbeddable=true", self.anfragen[0])
        self.assertIn("ddddddddddd", self.s.alle()["streams"])
        self.assertEqual(self.s.alle()["streams"]["ddddddddddd"]["titel"], "Brown Bear Live Cam & River")   # HTML-Entitäten aufgelöst

    def test_ohne_schluessel_unveraendert(self):
        with self.fake({"seite": "<html>"}):
            try:
                self.s._pruefen([("aaaaaaaaaaa", {"art": "video"})])
            except Exception:
                pass
        self.assertFalse(any("googleapis.com" in u for u in self.anfragen))
        self.assertEqual(self.s.uebersicht()["abruf"]["weg"], "seiten")


class YoutubeImStream063(unittest.TestCase):
    """Seit 0.63: je Kanal „YouTube auch im Stream-Modus“ (Standard an = unverändert), nur die Stream-Kette ist betroffen."""
    W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def lese(self, *p):
        with open(os.path.join(self.W, *p), encoding="utf-8") as f:
            return f.read()

    def test_standard_an(self):
        self.assertTrue(E.pruefen({})["fernseher"][0]["youtube_im_stream"])
        e = E.pruefen({"fernseher": [{"id": "tv", "name": "TV", "youtube_im_stream": False}]})
        self.assertFalse(e["fernseher"][0]["youtube_im_stream"])
        alt = E.pruefen({"fernseher": [{"id": "tv", "name": "TV"}]})          # alte Einstellungen ohne Feld: an
        self.assertTrue(alt["fernseher"][0]["youtube_im_stream"])

    def test_nur_kette(self):
        self.assertIn("?tv=$TV&kette=1", self.lese("render", "tv-render.sh"))
        self.assertIn('(KETTE ? "&kette=1" : "")', self.lese("www", "seite.js"))
        d = __import__("dienst_ganz").quelltext()
        self.assertIn('ohne_youtube = kette and not t.get("youtube_im_stream", True)', d)
        self.assertIn('kette=(qs.get("kette") or [""])[0] == "1"', d)
        self.assertNotIn("kette=1", self.lese("render", "hdmi.py"))          # HDMI am Server ist kein Weitergeben
        tv = __import__("oberflaeche").tv_js()
        self.assertIn('rechtHinweis("stream", T.streamRecht)', tv)
        self.assertIn('youtube_im_stream: w("youtube_im_stream").checked', tv)
        self.assertIn("stream", E.HINWEISE)


class AbrufProtokoll064(unittest.TestCase):
    """Seit 0.64: jede YouTube-Abfrage im Abruf-Protokoll (mit Suchbegriff), Suche nie doppelt, Kontingent, Fehlerarten."""
    K = "AIza" + "x" * 35

    def setUp(self):
        self.e = E.pruefen({})
        self.e["suche"]["api_schluessel"] = self.K
        self.e["suche"]["begriffe"] = ["bear live cam", "wolf live cam"]
        for k in self.e["kategorien"]:
            k["begriffe"] = []
        self.s = ST.Streams(lambda: self.e)
        self.gemeldet = []
        self.s.melden = lambda a, d: self.gemeldet.append((a, d))
        ST.schreib(ST.STRIKES, {}); ST.schreib(ST.CACHE, {"quellen": {}, "pause_bis": 0}); ST.schreib(ST.ABRUF_LOG, {"eintraege": []})
        ST._verbrauch_geladen = True
        with ST.api_sperre:
            ST.api_verbrauch.update(tag=ST._pazifik_tag(), einheiten=0)

    def fake(self, antw):
        return YoutubeApi063.fake(self, antw)

    def tearDown(self):
        with ST.api_sperre:
            ST.api_verbrauch.update(tag="", einheiten=0)
        if os.path.exists(ST.VERBRAUCH):
            os.remove(ST.VERBRAUCH)

    def test_suchbegriffe_im_protokoll(self):
        self.anfragen = []
        antw = {"search": {"items": [{"id": {"videoId": "eeeeeeeeeee"}, "snippet": {"title": "Grizzly Bear Live Cam"}}]}}
        with self.fake(antw):
            r = self.s.suchen("hand")
        log = ST.abruf_liste()
        such = [x for x in log if x["art"] == "suche"]
        self.assertEqual(sorted(x["was"] for x in such), ["bear live cam", "wolf live cam"])
        self.assertTrue(all(x["einheiten"] == 100 and x["anlass"] == "hand" and x["weg"] == "api" for x in such))
        self.assertTrue(any(x.get("neu") for x in such))                      # neue Streams beim Begriff vermerkt
        self.assertEqual(len(r["neu"]), 1)
        a, d = self.gemeldet[-1]
        self.assertEqual(a, "suche_fertig")
        self.assertIn("bear live cam", d); self.assertIn("wolf live cam", d); self.assertIn("von Hand", d)
        self.assertNotIn(self.K, json.dumps(log) + d)                          # Schlüssel nie im Protokoll

    def test_neue_gleich_wieder_aussortiert(self):
        """Höchstzahl erreicht: ein neuer Stream wird beim Aufräumen sofort wieder entfernt – darf nicht abstürzen."""
        self.e["suche"]["max"] = 0
        self.anfragen = []
        with self.fake({"search": {"items": [{"id": {"videoId": "hhhhhhhhhhh"}, "snippet": {"title": "Black Bear Live Cam"}}]}}):
            r = self.s.suchen("nacht")
        self.assertIn("gefunden", r)
        self.assertEqual(self.gemeldet[-1][0], "suche_fertig")

    def test_zaehler_uebersteht_neustart(self):
        """Seit 0.64.1: der Tagesverbrauch steht in api-verbrauch.json und wird nach einem Neustart übernommen."""
        ST._verbrauch_zaehlen(300)
        self.assertEqual(ST.lies(ST.VERBRAUCH, {})["einheiten"], 300)
        ST.api_verbrauch.update(tag="", einheiten=0); ST._verbrauch_geladen = False      # wie nach einem Neustart
        self.assertEqual(ST.api_rest(), ST.API_KONTINGENT - 300)
        ST.schreib(ST.VERBRAUCH, {"tag": "2000-01-01", "einheiten": 9000})                  # gestern: gilt nicht
        ST.api_verbrauch.update(tag="", einheiten=0); ST._verbrauch_geladen = False
        self.assertEqual(ST.api_rest(), ST.API_KONTINGENT)
        ST._verbrauch_zaehlen(voll=True)                                                    # Google: Kontingent leer
        self.assertEqual(ST.api_rest(), 0)

    def test_nie_doppelt(self):
        self.s.such_sperre.acquire()
        try:
            self.assertTrue(self.s.suchen("hand")["laeuft"])
        finally:
            self.s.such_sperre.release()

    def test_kontingent(self):
        with ST.api_sperre:
            ST.api_verbrauch["einheiten"] = ST.API_KONTINGENT - 150             # reicht für einen Begriff
        self.anfragen = []
        with self.fake({"search": {"items": []}}):
            r = self.s.suchen("hand")
        self.assertEqual(r["uebersprungen"], 1)
        self.assertEqual(len([u for u in self.anfragen if "/search?" in u]), 1)
        with ST.api_sperre:
            ST.api_verbrauch["einheiten"] = ST.API_KONTINGENT - 50
        with self.fake({}):
            self.assertEqual(self.s.suchen("hand")["fehler"], "kontingent")

    def test_fehlerarten(self):
        import urllib.error, io
        def f(grund):
            return urllib.error.HTTPError("u", 403, "x", {}, io.BytesIO(json.dumps({"error": {"errors": [{"reason": grund}]}}).encode()))
        self.anfragen = []
        with self.fake({"videos": f("rateLimitExceeded")}):
            self.s._pruefen([("aaaaaaaaaaa", {"art": "video"})])
        kurz = ST.lies(ST.CACHE, {})["pause_bis"] - time.time()
        self.assertTrue(10 * 60 < kurz <= 15 * 60 + 5)                        # nur 15 min
        ST.schreib(ST.CACHE, {"quellen": {}, "pause_bis": 0})
        with self.fake({"videos": f("quotaExceeded")}):
            self.s._pruefen([("aaaaaaaaaaa", {"art": "video"})])
        jetzt = time.time()                                    # bis Mitternacht Pazifikzeit (+5 min), egal wie spät es ist
        self.assertAlmostEqual(ST.lies(ST.CACHE, {})["pause_bis"], (jetzt - 8 * 3600) // 86400 * 86400 + 86400 + 8 * 3600 + 300, delta=5)
        self.assertIn("quotaExceeded", ST.abruf_liste()[0]["fehler"])
        ab = self.s.uebersicht()["abruf"]
        self.assertEqual(ab["suche_kosten"], 200)
        self.assertGreater(ab["pause_bis"], time.time())


class LiveVideos056(unittest.TestCase):
    """Seit 0.56: Bereich „Live-Videos“ (live.js) – Seiten, Weiterleitungen, keine doppelten globalen Namen."""

    def lesen(self, f):
        with open(os.path.join(os.path.dirname(__file__), "..", "cockpit", "signagecast", f), encoding="utf-8") as d:
            return d.read()

    def test_seiten_und_weiterleitung(self):
        idx, tv = self.lesen("index.html"), __import__("oberflaeche").tv_js()
        self.assertLess(idx.index("live.js"), idx.index("tv.js"))          # live.js vor tv.js (SEITEN braucht die Funktionen)
        # seit 0.65 (UI-Regel): Live-Videos = Sammlung + Themen, Automatik ist eine Einstellungs-Kachel, Einspieler unter Medien
        self.assertIn('["live", ["streams", "kategorien"]]', tv)
        self.assertIn('["medien", ["medien", "galerie", "einspieler", "wiedergabe"]]', tv)   # Wiedergabe seit 0.84
        self.assertIn('["automatik", ["automatik"]]', tv)
        self.assertIn('suche: "automatik", video: "automatik", live: "streams"', tv)
        for f in ("liveKopf", "streamsSeite", "kategorienSeite", "automatikSeite"):
            self.assertIn(f"async function {f}(", self.lesen("live.js"))

    def test_alle_teile_streng(self):
        """Seit 0.72.2 (Verwaltung in Teilen): jede Datei läuft im strengen Modus wie zuvor tv.js."""
        for f in __import__("oberflaeche").DATEIEN:
            with self.subTest(f):
                self.assertRegex(self.lesen(f), r'(?m)^"use strict";$')

    def test_bausteine_vor_den_seiten(self):
        """Seit 0.72.2: gemeinsame Bausteine (UI-Regel) zuerst geladen; Detail-Reiter nur noch über reiterLeiste."""
        O = __import__("oberflaeche")
        self.assertEqual(O.DATEIEN[0], "bausteine.js")
        for f in O.DATEIEN[1:]:
            with self.subTest(f):
                self.assertNotRegex(self.lesen(f), r'<nav class="kanal-reiter">\$\{[^}]*\.map\(\((\w)\) => `<button type="button" data-')

    def test_keine_doppelten_namen(self):
        import re
        namen = {}
        for f in __import__("oberflaeche").DATEIEN:                      # seit 0.72.2 alle Teile der Verwaltung
            for m in re.finditer(r"^(?:async function|function|const|let|class)\s+([A-Za-z_$][\w$]*)", self.lesen(f), re.M):
                self.assertNotIn(m.group(1), namen, f"{m.group(1)} in {f} und {namen.get(m.group(1))}")
                namen[m.group(1)] = f


if __name__ == "__main__":
    unittest.main()
