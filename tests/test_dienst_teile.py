# Aufbau des Datendienstes (seit 0.72.2): dienst.py ist nur der Einstieg, der Dienst steht in Teilen je Ding der UI-Regel.
import os, re, subprocess, sys, tempfile, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HIER), "app")
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))   # wie die übrigen Tests
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import TEILE   # noqa: E402


class DienstTeile(unittest.TestCase):
    def test_jeder_teil_laesst_sich_zuerst_importieren(self):
        """Die Teile importieren sich gegenseitig am Dateiende – das muss in jeder Reihenfolge klappen."""
        for t in TEILE:
            with self.subTest(t), tempfile.TemporaryDirectory() as d:
                r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {APP!r}); import {t}; import dienst; "
                                    "import http_basis; print(len(http_basis.ROUTER.exakt))"],
                                   capture_output=True, text=True, timeout=120,
                                   env=dict(os.environ, SC_DATEN=os.path.join(d, "daten"), SC_EINSTELLUNGEN=os.path.join(d, "e.json")))
                self.assertEqual(r.returncode, 0, r.stderr[-1500:])
                self.assertGreater(int(r.stdout.strip()), 100)

    def test_nur_der_einstieg_importiert_http_basis(self):
        """http_basis lädt beim Start alle Routen-Mixins – wer daraus importiert, baut einen Kreis beim Laden."""
        for t in TEILE:
            if t != "dienst":
                with self.subTest(t):
                    self.assertNotRegex(open(os.path.join(APP, t + ".py"), encoding="utf-8").read(), r"(?m)^from http_basis import")

    def test_teile_hoechstens_800_zeilen(self):
        for t in TEILE:
            with self.subTest(t):
                self.assertLessEqual(open(os.path.join(APP, t + ".py"), encoding="utf-8").read().count("\n"), 800)

    def test_routen_eindeutig_und_vorhanden(self):
        import http_basis
        for (methode, pfad), name in http_basis.ROUTER.exakt.items():
            with self.subTest(pfad):
                self.assertTrue(callable(getattr(http_basis.Bearbeiter, name, None)), name)
        for methode in ("GET", "POST"):
            self.assertTrue(callable(getattr(http_basis.Bearbeiter, http_basis.ROUTER.rest[methode])))


if __name__ == "__main__":
    unittest.main()
