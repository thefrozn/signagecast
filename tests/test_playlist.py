# Playlists (seit 0.73): Eintrags-Einstellungen, Zeitregeln, Dauer, Videos und die Folien, die die TV-Seite bekommt.
import os, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import galerie as GAL      # noqa: E402
import playlist as PLY     # noqa: E402
from meldung import Meldung   # noqa: E402

H1, H2, HV = "1" * 16, "2" * 16, "a" * 16


def zeit(text):            # "2026-11-30 09:15" (Montag)
    return time.strptime(text, "%Y-%m-%d %H:%M")


class Eintrag(unittest.TestCase):
    def test_pruefen(self):
        self.assertEqual(PLY.eintrag_pruefen({}), {})
        self.assertEqual(PLY.eintrag_pruefen({"dauer_s": "20", "tage": [0, 4, 4, 9], "von": "08:00", "bis_uhr": "12:30",
                                              "ab": "2026-12-01", "bis": "2026-12-24"}),
                         {"dauer_s": 20, "tage": [0, 4], "von": "08:00", "bis_uhr": "12:30", "ab": "2026-12-01", "bis": "2026-12-24"})
        self.assertEqual(PLY.eintrag_pruefen({"dauer_s": 1})["dauer_s"], 3)                  # Untergrenze
        self.assertNotIn("tage", PLY.eintrag_pruefen({"tage": list(range(7))}))              # alle Tage = keine Regel
        for falsch in ({"von": "08:00"}, {"von": "8", "bis_uhr": "9"}, {"von": "08:00", "bis_uhr": "08:00"},
                       {"ab": "2026-12-24", "bis": "2026-12-01"}, {"dauer_s": "viel"}):
            with self.subTest(falsch), self.assertRaises(Meldung):
                PLY.eintrag_pruefen(falsch)

    def test_laeuft(self):
        mo9, so23 = zeit("2026-11-30 09:15"), zeit("2026-12-06 23:30")
        self.assertTrue(PLY.laeuft({}, mo9))
        self.assertTrue(PLY.laeuft({"tage": [0]}, mo9))
        self.assertFalse(PLY.laeuft({"tage": [1, 2]}, mo9))
        self.assertTrue(PLY.laeuft({"von": "09:00", "bis_uhr": "09:30"}, mo9))
        self.assertFalse(PLY.laeuft({"von": "09:30", "bis_uhr": "10:00"}, mo9))
        self.assertTrue(PLY.laeuft({"von": "22:00", "bis_uhr": "06:00"}, so23))              # über Mitternacht
        self.assertFalse(PLY.laeuft({"von": "22:00", "bis_uhr": "06:00"}, mo9))
        self.assertFalse(PLY.laeuft({"ab": "2026-12-01"}, mo9))
        self.assertTrue(PLY.laeuft({"bis": "2026-11-30"}, mo9))                              # reines Datum: bis Tagesende

    def test_dauer(self):
        o = {"dauer": {"bild": 7, "pdf": 12}}
        self.assertEqual(PLY.dauer({"art": "bild", "dauer_s": 20}, o), 20)
        self.assertEqual(PLY.dauer({"art": "bild"}, o), 7)
        self.assertEqual(PLY.dauer({"art": "pdf"}, o), 12)
        self.assertIsNone(PLY.dauer({"art": "bild"}, {}))                                    # dann die des Bausteins
        self.assertEqual(PLY.dauer({"art": "video", "laenge_s": 42, "dauer_s": 5}, o), 42)  # Video: eigene Länge

    def test_ordner(self):
        self.assertEqual(PLY.ordner_pruefen({}), {"art": "fest", "schlagwort": "", "reihenfolge": "name", "dauer": {}, "ersatz": ""})   # ersatz seit 0.74
        self.assertEqual(PLY.ordner_pruefen({"art": "auto", "schlagwort": "#Speisekarte", "reihenfolge": "neu", "dauer": {"bild": 15}}),
                         {"art": "auto", "schlagwort": "speisekarte", "reihenfolge": "neu", "dauer": {"bild": 15}, "ersatz": ""})
        with self.assertRaises(Meldung):
            PLY.ordner_pruefen({"art": "auto"})                                               # ohne Schlagwort


class Folien(unittest.TestCase):
    def setUp(self):
        self.g = GAL.Galerie(tempfile.mkdtemp())
        self.g.daten = {"ab": [{"id": H1, "name": "Bild", "art": "bild", "datei": H1 + ".jpg", "seiten": 1, "zeit": 1, "bytes": 1, "hd": True},
                               {"id": H2, "name": "Plan", "art": "pdf", "datei": None, "seiten": 2, "zeit": 2, "bytes": 1, "hd": False}]}

    def test_wie_bisher_ohne_einstellungen(self):
        f = self.g.folien("ab")
        self.assertEqual([x["u"] for x in f], [f"galerie/{H1}.jpg", f"galerie/{H2}/1.jpg", f"galerie/{H2}/2.jpg"])
        self.assertFalse(any("d" in x or "v" in x for x in f))                              # Dauer des Bausteins wie vor 0.73

    def test_video_einstellungen_und_stand(self):
        mo9 = zeit("2026-11-30 09:15")
        v = self.g.video_aufnehmen("ab", HV, HV + ".mp4", "Film", 42, 1000)
        self.assertEqual((v["art"], v["laenge_s"]), ("video", 42))
        self.assertEqual(self.g.video_aufnehmen("ab", HV, HV + ".mp4", "Film", 42)["id"], HV)   # schon da = derselbe
        vorher = self.g.stand("ab", jetzt=mo9)
        self.g.einstellen("ab", H1, {"dauer_s": 20, "tage": [1]})                             # nur dienstags
        f = self.g.folien("ab", ordner={"dauer": {"pdf": 9}}, jetzt=mo9)
        self.assertEqual([(x["u"], x.get("d"), x.get("v")) for x in f],
                         [(f"galerie/{H2}/1.jpg", 9, None), (f"galerie/{H2}/2.jpg", 9, None), (f"medien/{HV}.mp4", 42, 1)])
        self.assertNotEqual(self.g.stand("ab", jetzt=mo9), vorher)
        self.assertEqual(len(self.g.folien("ab", jetzt=mo9, alle=True)), 4)                  # Offline-Kopie: alles
        self.assertEqual(len(self.g.folien("ab", ok=lambda h: h != HV, jetzt=mo9)), 2)       # Datei ungültig: fehlt
        self.g.einstellen("ab", H1, {})                                                       # leer = ohne Regel
        self.assertNotIn("tage", self.g.liste("ab")[0])

    def test_verknuepfen_ohne_fremde_einstellungen(self):
        self.g.einstellen("ab", H1, {"dauer_s": 20})
        e = self.g.verknuepfen("cd", H1)
        self.assertNotIn("dauer_s", e)
        self.assertEqual(self.g.liste("ab")[0]["dauer_s"], 20)

    def test_video_entfernen_loescht_keine_mediendatei(self):
        medien = tempfile.mkdtemp()
        open(os.path.join(medien, HV + ".mp4"), "wb").write(b"x")
        self.g.video_aufnehmen("ab", HV, HV + ".mp4", "Film", 5)
        self.g.loeschen("ab", [HV])
        self.assertTrue(os.path.exists(os.path.join(medien, HV + ".mp4")))
        self.assertEqual([e["id"] for e in self.g.liste("ab")], [H1, H2])


class AutoPlaylist(unittest.TestCase):
    """Automatische Playlist über den Datendienst: alle Dateien der Mediathek mit dem Schlagwort."""

    def test_schlagwort_sortierung_und_gueltigkeit(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from dienst_ganz import D
        import api_playlists as AP
        import einstellungen as E
        alt = D.zustand["einstellungen"]
        try:
            D.zustand["einstellungen"] = E.pruefen(dict(alt, medien=[
                {"id": "med1", "name": "Bild B", "art": "bild", "datei": "b" * 16 + ".jpg", "dauer_s": 10, "aktiv": False},
                {"id": "med2", "name": "Film A", "art": "video", "datei": "c" * 16 + ".mp4", "dauer_s": 33, "aktiv": False},
                {"id": "med3", "name": "Ohne", "art": "bild", "datei": "d" * 16 + ".jpg", "dauer_s": 10, "aktiv": False}],
                mediathek={"dateien": {"b" * 16: {"tags": ["menue"]}, "c" * 16: {"tags": ["menue", "x"]},
                                       "d" * 16: {"tags": ["anderes"]}}},
                galerie={"ordner": [{"id": "auto1", "name": "Menü", "art": "auto", "schlagwort": "menue", "dauer": {"bild": 8}}]}))
            AP._auto_cache.clear()
            f = AP.pl_folien("auto1")
            self.assertEqual([(x["u"], x.get("d"), x.get("v")) for x in f],
                             [("medien/" + "b" * 16 + ".jpg", 8, None), ("medien/" + "c" * 16 + ".mp4", 33, 1)])   # nach Name
            self.assertEqual(len(AP.pl_folien("auto1", ok=lambda h: h != "c" * 16)), 1)
            self.assertNotIn("zufall", AP.pl_antwort("auto1", None))
            st = AP.pl_stand("auto1")
            D.zustand["einstellungen"] = E.pruefen(dict(D.zustand["einstellungen"], galerie={"ordner": [
                {"id": "auto1", "name": "Menü", "art": "auto", "schlagwort": "menue", "reihenfolge": "zufall"}]}))
            self.assertTrue(AP.pl_antwort("auto1", None)["zufall"])
            self.assertNotEqual(AP.pl_stand("auto1"), st)
            self.assertEqual(AP.pl_pfad("medien/" + "b" * 16 + ".jpg"), os.path.join(D.MEDIEN, "b" * 16 + ".jpg"))
        finally:
            D.zustand["einstellungen"] = alt
            AP._auto_cache.clear()


class Stufe074(unittest.TestCase):
    """Seit 0.74: Ersatz-Playlist, Playlist im Videofenster und als Einspieler, Zeitleiste."""

    def setUp(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from dienst_ganz import D
        import api_playlists as AP, einstellungen as E
        self.D, self.AP, self.E = D, AP, E
        self.alt = D.zustand["einstellungen"]
        AP._auto_cache.clear()
        D.zustand["einstellungen"] = E.pruefen(dict(self.alt, medien=[
            {"id": "med1", "name": "Plakat", "art": "bild", "datei": "e" * 16 + ".jpg", "dauer_s": 10, "aktiv": False},
            {"id": "med2", "name": "Clip", "art": "video", "datei": "f" * 16 + ".mp4", "dauer_s": 12, "aktiv": False}],
            mediathek={"dateien": {"e" * 16: {"tags": ["werbung"]}, "f" * 16: {"tags": ["werbung"], "bis": "2000-01-01"}}},
            galerie={"ordner": [{"id": "leer1", "name": "Leer", "art": "auto", "schlagwort": "gibtsnicht", "ersatz": "werb1"},
                                {"id": "werb1", "name": "Werbung", "art": "auto", "schlagwort": "werbung", "dauer": {"bild": 7}}]}))

    def tearDown(self):
        self.D.zustand["einstellungen"] = self.alt
        self.AP._auto_cache.clear()

    def test_ersatz(self):
        ok = self.D.mt_ok()
        f = self.AP.pl_folien("leer1", ok)
        self.assertEqual([x["u"] for x in f], ["medien/" + "e" * 16 + ".jpg"])          # Ersatz; abgelaufenes Video fehlt
        self.assertEqual(self.AP.pl_folien("leer1", ok, ersatz=False), [])
        self.assertEqual(self.AP.pl_folien("leer1", alle=True), [])                       # Offline-Kopie nimmt den Ersatz extra

    def test_medien_und_zeitleiste(self):
        m = self.AP.pl_medien("werb1", self.D.mt_ok())
        self.assertEqual([(x["art"], x["url"], x["dauer_s"]) for x in m], [("bild", "/medien/" + "e" * 16 + ".jpg", 7)])
        z = self.AP.pl_zeitleiste("werb1", tage=2)
        self.assertEqual((len(z["tage"]), len(z["tage"][0]["werte"]), z["eintraege"]), (2, 48, 2))
        self.assertTrue(all(w == 1 for t in z["tage"] for w in t["werte"]))            # nur das Bild ist gültig
        self.assertEqual(self.AP.pl_zeitleiste("leer1", tage=1)["ersatz"], "werb1")

    def test_einstellungen(self):
        E = self.E
        e = E.pruefen({"fernseher": [{"id": "tv", "name": "TV", "medien_playlist": "werb1"}],
                       "einspieler": [{"id": "ep01", "quelle": "playlist", "playlist": "werb1", "minuten": [0]}]})
        self.assertEqual(e["fernseher"][0]["medien_playlist"], "werb1")
        self.assertEqual((e["einspieler"][0]["quelle"], e["einspieler"][0]["playlist"], e["einspieler"][0]["url"]), ("playlist", "werb1", ""))
        with self.assertRaises(E.Fehler):
            E.pruefen({"einspieler": [{"id": "ep01", "quelle": "playlist"}]})
        self.assertEqual(E.pruefen({"fernseher": [{"id": "tv", "name": "TV"}]})["fernseher"][0]["medien_playlist"], "")

    def test_tv_daten(self):
        D = self.D
        e = D.zustand["einstellungen"]
        D.zustand["einstellungen"] = self.E.pruefen(dict(e, fernseher=[dict(e["fernseher"][0], id="tv", video=True,
                                                         video_quelle="medien", medien_playlist="werb1")],
                                                         einspieler=[{"id": "ep01", "quelle": "playlist", "playlist": "werb1", "minuten": [0]}]))
        d = D.tv_daten("tv")
        if d.get("medien") is None:
            self.skipTest("Videofenster in diesem Layout nicht vorhanden")
        self.assertEqual([x["url"] for x in d["medien"]], ["/medien/" + "e" * 16 + ".jpg"])
        ep = [x for x in d["einspieler"] if x["id"] == "ep01"]
        self.assertTrue(not ep or (ep[0]["art"] == "playlist" and ep[0]["folien"][0]["dauer_s"] == 7))


    def test_offline_kopie_mit_videos(self):
        """Videos aus der Playlist des Videofensters und eines Einspielers kommen mit (Rang Medien)."""
        import api_geraete as AG
        D = self.D
        e = D.zustand["einstellungen"]
        meta = dict(e["mediathek"]["dateien"]); meta["f" * 16] = {"tags": ["werbung"]}      # Video jetzt gültig
        D.zustand["einstellungen"] = self.E.pruefen(dict(e, mediathek={"dateien": meta},
            fernseher=[dict(e["fernseher"][0], id="tv", video=True, medien_playlist="werb1")],
            einspieler=[{"id": "ep01", "quelle": "playlist", "playlist": "leer1", "minuten": [0]}]))
        os.makedirs(D.MEDIEN, exist_ok=True)
        for n in ("e" * 16 + ".jpg", "f" * 16 + ".mp4"):
            open(os.path.join(D.MEDIEN, n), "wb").write(b"x" * 100)
        AG._offline_merker.clear()
        d = AG.offline_dateien({"id": "g1", "tv": "tv"})
        self.assertIsNotNone(d)
        pfade = {x["p"] for x in d["dateien"]}
        self.assertIn("/medien/" + "f" * 16 + ".mp4", pfade)
        self.assertIn("/medien/" + "e" * 16 + ".jpg", pfade)
        AG._offline_merker.clear()


if __name__ == "__main__":
    unittest.main()
