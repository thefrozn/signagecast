# Atomares Schreiben von JSON-Dateien (seit 0.72.1): app/jsondatei.py und dass alle Stellen des Servers es nutzen.
import glob, json, os, re, sys, tempfile, threading, unittest
from unittest import mock

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
sys.path.insert(0, APP)
import jsondatei as JD   # noqa: E402


class JsonDatei(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp()
        self.pfad = os.path.join(self.ordner, "daten.json")
        self.alt = json.dumps({"alt": "unverändert", "liste": list(range(50))}, ensure_ascii=False, indent=1).encode()
        open(self.pfad, "wb").write(self.alt)

    def reste(self):
        return sorted(n for n in os.listdir(self.ordner) if n != "daten.json")

    def test_schreibt_wie_json_dump(self):
        d = {"ä": [1, 2, {"b": None}], "z": "ß"}
        for args in ({}, {"ensure_ascii": False, "indent": 1}, {"ensure_ascii": False, "separators": (",", ":")}):
            JD.schreiben(self.pfad, d, **args)
            with tempfile.TemporaryFile("w+", encoding="utf-8") as f:
                json.dump(d, f, **args)
                f.seek(0)
                self.assertEqual(open(self.pfad, encoding="utf-8").read(), f.read())
        self.assertEqual(self.reste(), [])

    def test_abbruch_mitten_im_schreiben(self):
        """Abnahme Ziel 1: bricht das Schreiben ab (Platte voll, Absturz beim fsync), bleibt die alte Datei unversehrt."""
        echt = os.fsync
        aufrufe = []

        def kaputt(fd):
            aufrufe.append(fd)
            raise OSError(28, "No space left on device")
        with mock.patch.object(JD.os, "fsync", kaputt):
            with self.assertRaises(OSError):
                JD.schreiben(self.pfad, {"neu": "x" * 100_000})
        self.assertTrue(aufrufe)                       # wirklich beim Schreiben abgebrochen, nicht vorher
        self.assertEqual(open(self.pfad, "rb").read(), self.alt)
        self.assertEqual(self.reste(), [])             # keine halbe .tmp-Datei liegen gelassen
        self.assertIs(os.fsync, echt)

    def test_abbruch_beim_schreiben_der_daten(self):
        class Kaputt:
            def write(self, *a):
                raise OSError(5, "Input/output error")
        with mock.patch.object(JD.os, "fdopen", lambda fd, *a, **k: _Huelle(fd, Kaputt())):
            with self.assertRaises(OSError):
                JD.roh_schreiben(self.pfad, "{}")
        self.assertEqual(open(self.pfad, "rb").read(), self.alt)
        self.assertEqual(self.reste(), [])

    def test_nicht_serialisierbar_laesst_alte_datei(self):
        with self.assertRaises(TypeError):
            JD.schreiben(self.pfad, {"x": object()})
        self.assertEqual(open(self.pfad, "rb").read(), self.alt)
        self.assertEqual(self.reste(), [])

    def test_rest_eines_abbruchs_und_rechte(self):
        open(self.pfad + ".tmp", "w").write("halb")    # Rest eines Stromausfalls
        os.chmod(self.pfad + ".tmp", 0o644)
        JD.schreiben(self.pfad, {"neu": 1}, 0o600)
        self.assertEqual(json.load(open(self.pfad)), {"neu": 1})
        self.assertEqual(os.stat(self.pfad).st_mode & 0o777, 0o600)
        self.assertEqual(self.reste(), [])
        maske = os.umask(0o022)
        try:
            JD.schreiben(self.pfad, {"neu": 2})       # ohne Angabe wie open(): 0o666 abzüglich umask
        finally:
            os.umask(maske)
        self.assertEqual(os.stat(self.pfad).st_mode & 0o777, 0o644)

    def test_gleichzeitig_aus_vielen_threads(self):
        fehler = []

        def los(i):
            try:
                for _ in range(20):
                    JD.schreiben(self.pfad, {"i": i, "daten": "x" * 5000})
            except Exception as f:
                fehler.append(f)
        ts = [threading.Thread(target=los, args=(i,)) for i in range(8)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(fehler, [])
        self.assertIn(json.load(open(self.pfad))["i"], range(8))
        self.assertEqual(self.reste(), [])

    def test_alle_stellen_nutzen_den_helfer(self):
        """Kein Modul des Servers schreibt JSON-Dateien mehr selbst (json.dump in eine Datei, eigenes os.replace für .json)."""
        for f in glob.glob(os.path.join(APP, "*.py")):
            if f.endswith("jsondatei.py"):
                continue
            q = open(f, encoding="utf-8").read()
            with self.subTest(os.path.basename(f)):
                self.assertNotRegex(q, r"json\.dump\(")
                self.assertNotRegex(q, r'open\([^)]*\.json[^)]*,\s*"w')


class _Huelle:
    def __init__(self, fd, ziel):
        self.fd, self.ziel = fd, ziel

    def __enter__(self):
        return self.ziel

    def __exit__(self, *a):
        os.close(self.fd)
        return False


if __name__ == "__main__":
    unittest.main()
