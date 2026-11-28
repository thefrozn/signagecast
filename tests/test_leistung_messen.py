# werkzeug/leistung_messen.py --direkt (seit 0.72.4, Sprint 0 Ziel 4): Vergleichsregeln im Direktmodus.
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "werkzeug"))
import leistung_messen as LM   # noqa: E402


def m(cpu, ram, fps=60.0, ruckler=0):
    return {"modus": "direkt", "summe": {"cpu": cpu, "ram_mb": ram}, "bilder": {"fps": fps, "ueber50ms": ruckler}}


class Direktvergleich(unittest.TestCase):
    def test_gleich_und_rauschen(self):
        self.assertEqual(LM.vergleichen_direkt(m(74.9, 587), m(74.9, 587)), [])
        self.assertEqual(LM.vergleichen_direkt(m(74.9, 587), m(79.0, 630, 59.0, 2)), [])      # unter den Grenzen

    def test_schlechter(self):
        self.assertEqual(len(LM.vergleichen_direkt(m(74.9, 587), m(90.0, 587))), 1)           # CPU +20 %
        self.assertEqual(len(LM.vergleichen_direkt(m(74.9, 587), m(74.9, 700))), 1)           # RAM +19 %
        self.assertEqual(len(LM.vergleichen_direkt(m(74.9, 587), m(74.9, 587, 50.0))), 1)     # Bilder/s −17 %
        self.assertEqual(len(LM.vergleichen_direkt(m(74.9, 587), m(74.9, 587, 60.0, 4))), 1)  # Ruckler 0 → 4
        self.assertEqual(len(LM.vergleichen_direkt(m(74.9, 587), m(90.0, 700, 50.0, 9))), 4)

    def test_kleine_werte_brauchen_mindestabstand(self):
        self.assertEqual(LM.vergleichen_direkt(m(10.0, 100), m(14.0, 140)), [])               # +40 %, aber < 5 Punkte / 50 MB

    def test_alte_dateien_von_direkt_messen(self):
        alt = {"name": "v055-s0basis", "modus": "direkt", "cpu_prozent": 74.9, "ram_mb": 587, "bilder_s": {"fps": 60.05, "ueber50ms": 0}}
        self.assertEqual(LM.vergleichen_direkt(alt, m(75.1, 593, 60.05)), [])
        self.assertEqual(LM.vergleichen_direkt(alt, m(95.0, 593, 60.05)), ["CPU 74.9 % -> 95.0 %"])

    def test_stream_regeln_unveraendert(self):
        a = {"summe": {"cpu": 94.9, "ram_mb": 876}, "fernseher": {"tv": {"doppelt": 0, "verloren": 0}}}
        self.assertEqual(LM.vergleichen(a, {"summe": {"cpu": 109.5, "ram_mb": 983}, "fernseher": {}}),
                         ["CPU 94.9 % -> 109.5 %", "RAM 876 MB -> 983 MB"])
