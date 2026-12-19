# Go-Live 0.93.1 (2026-12-19): je Fund ein Test, der vor der Korrektur rot war. Nur Fehler- und Sicherheitskorrekturen.
import os, sys, tempfile, threading, unittest, urllib.error, urllib.request
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())


class LiveVorschauNurSeite(unittest.TestCase):
    """Die Weiterleitung der Live-Vorschau (/tvseite/ auf 19090) liefert nur, was die Vorschau braucht – keine Aufrufe
    oder Durchsagen (Texte und Ton) an beliebige angemeldete Konten."""

    def test_durchsage_nicht_ueber_vorschau(self):
        import verwaltung as V
        gerufen = []

        class Antwort:
            status, headers = 200, {"Content-Type": "application/json"}
            def read(self): return b"{}"
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def offen(req, timeout=None):
            gerufen.append(req.full_url)
            return Antwort()
        srv = V.Server(("127.0.0.1", 0), V.Bearbeiter)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with mock.patch.object(V.Bearbeiter, "sitzung", lambda self: ("s", "konto")), \
                 mock.patch.object(V.urllib.request, "urlopen", offen):
                basis = f"http://127.0.0.1:{srv.server_address[1]}/tvseite"
                for pfad in ("/durchsage.json?tv=tv&stand=", "/durchsage/0123456789ab.wav", "/durchsage/gong.wav"):
                    try:
                        code = urllib.request.build_opener(urllib.request.HTTPHandler).open(basis + pfad, timeout=5).status
                    except urllib.error.HTTPError as f:
                        code = f.code
                    self.assertEqual(code, 404, pfad)
                self.assertEqual(gerufen, [])                       # nie zum Datendienst durchgereicht
        finally:
            srv.shutdown(); srv.server_close()


class ImportBegrenzt(unittest.TestCase):
    """Fehlertoleranter Import (Vorschau-Entwurf, Prüfen, KI): eine riesige Liste ungültiger Animationen oder Optionen
    erzeugt nicht je Eintrag einen Hinweis (Speicher), das Ergebnis bleibt dasselbe."""

    def test_animationen_begrenzt(self):
        import animationen as ANI
        aus, hinweise = ANI.import_liste([{}] * 50000, "1 (uhr)")
        self.assertEqual(aus, [])
        self.assertLessEqual(len(hinweise), len(ANI.TYPEN) + 1)

    def test_optionen_begrenzt(self):
        import layouts as L
        opt = {f"x{i}": 1 for i in range(50000)}
        l, hinweise = L.import_pruefen({"name": "t", "elemente": [{"typ": "uhr", "x": 0, "y": 0, "w": 4, "h": 4, "optionen": opt}]})
        self.assertLessEqual(len(hinweise), 10)
        self.assertEqual(len(l["elemente"]), 1)


class UnendlicheZahl(unittest.TestCase):
    """Ein unendlicher Zahlenwert (1e999) in einer Animation gibt eine Fehlermeldung statt eines Abbruchs ohne Antwort."""

    def test_unendlich(self):
        import animationen as ANI
        from meldung import Meldung
        for w in (float("inf"), float("-inf")):
            with self.assertRaises(Meldung):
                ANI._ganz(w, "dauer_ms", 0, 10000)
        aus, hinweise = ANI.import_liste([{"typ": "erscheinen", "effekt": "einblenden", "dauer_ms": float("inf")}], "1 (uhr)")
        self.assertEqual((aus, len(hinweise)), ([], 1))


class KaputterGeraetebericht(unittest.TestCase):
    """Ein Gerät mit unsinnigen Werten im Bericht legt die Geräteliste nicht für alle lahm."""

    def test_hinweise_ohne_absturz(self):
        import api_geraete as AG, player as PL
        g = {"id": "ab12cd34", "tv": "tv", "modell": "pi45", "anzeige_modus": "stream"}
        tv = {"id": "tv", "aufloesung": 1080}
        for bericht in ({"temperatur": "x"}, {"modell": 123}, {"plattform": "pc", "temperatur": [1]}):
            with mock.patch.dict(PL.stand, {g["id"]: {"bericht": bericht}}), \
                 mock.patch.object(AG, "einst", lambda: {"fernseher": [tv], "layouts": []}):
                self.assertIsInstance(AG.player_hinweise(g), list, bericht)


class DirektOhneKette(unittest.TestCase):
    """Ein Gerät im Direktmodus kann nicht als Stream-Kette seines Kanals auftreten (Hinweise der Kette bleiben deren)."""

    def test_kette_ausgefiltert(self):
        import webhook as W, player as PL, fernwartung as FW
        gesehen = []
        class H:
            path = "/daten.json?tv=tv&kette=1&h265=1"
            client_address = ("192.0.2.5", 1)
            def weiterleiten(self, port, ziel, **k):
                gesehen.append(ziel)
        with mock.patch.object(PL, "browser_ip", lambda g, ip: None), mock.patch.object(FW, "zustand", lambda gid: None):
            try:
                W.WebhookBearbeiter.anzeige(H(), {"id": "g1"}, {"id": "tv"})
            finally:
                PL.direkt_abruf.pop("g1", None)
        self.assertEqual(len(gesehen), 1)
        self.assertNotIn("kette=", gesehen[0])
        self.assertIn("tv=tv", gesehen[0])


class PultNichtZwischenspeichern(unittest.TestCase):
    """JSON-Antworten auf 8890 (u. a. Pult mit Namen) verbieten das Zwischenspeichern selbst (no-store)."""

    def test_no_store(self):
        import io, webhook as W
        class H:
            kopf = []
            wfile = io.BytesIO()
            def send_response(self, c): pass
            def send_header(self, k, v): self.kopf.append((k, v))
            def end_headers(self): pass
        h = H()
        W.WebhookBearbeiter.antwort(h, 200, {"ok": True})
        self.assertIn(("Cache-Control", "no-store"), h.kopf)


def seite_js():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "www", "seite.js"), encoding="utf-8") as f:
        return f.read()


class StimmungNetzfehler(unittest.TestCase):
    """Stimmung: ein kurzer Netzfehler beim Laden ist kein „Gerät kann den Clip nicht“ – neuer Versuch statt Standbild."""

    def test_netzfehler_neuer_versuch(self):
        js = seite_js()
        fehler = js[js.index('vid.addEventListener("error"'):js.index("STIMMUNG_FEHLER.add(clip);")]
        self.assertRegex(fehler, r"vid\.error && vid\.error\.code === 2\) \{ spaeter\(\); return; \}")
        self.assertLess(fehler.index("code === 2"), fehler.index("fetch("))


class StimmungFehlerVergessen(unittest.TestCase):
    """Stimmung: läuft ein als nicht abspielbar gemeldeter Clip wieder, wird die Meldung zurückgenommen."""

    def test_playing_nimmt_meldung_zurueck(self):
        js = seite_js()
        bau = js[js.index("function stimmungBauen"):js.index("const STIMMUNG_FEHLER")]
        self.assertIn('vid.addEventListener("playing", () => STIMMUNG_FEHLER.delete(clip));', bau)


class MediamtxOhneSpeicherabbild(unittest.TestCase):
    """Die Stream-Kette (MediaMTX samt Render-Kette, zeigt Aufrufe) schreibt wie der Datendienst keine Speicherabbilder."""

    def test_limit_core(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "render", "signagecast-mediamtx.service"), encoding="utf-8") as f:
            self.assertIn("\nLimitCORE=0\n", f.read())


if __name__ == "__main__":
    unittest.main()
