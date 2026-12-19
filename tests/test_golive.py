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


if __name__ == "__main__":
    unittest.main()
