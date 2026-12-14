# Tests aus dem Audit (Sprint 7, 0.92.x): je Fund ein Test, der vor der Behebung rot war. Fund-Nummern wie in
# docs/AUDIT-2026-12.md. Statische Prüfungen für die TV-Seite und die Verwaltung (kein JavaScript-Interpreter im Test).
import os, re, sys, tempfile, unittest

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASIS, "app"))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())


def lesen(*teile):
    return open(os.path.join(BASIS, *teile), encoding="utf-8").read()


class S2TextAusHomeAssistant(unittest.TestCase):
    """S2: zahl() gab Werte, die keine Zahl sind, roh zurück; „Räume“, „Kachel“, „Vorhersage“ und das Diagramm setzen das
    Ergebnis per innerHTML ein – ein HA-Text-Zustand mit HTML lief als Skript (auch in der Vorschau der Verwaltung)."""
    def test_zahl_maskiert_text(self):
        m = re.search(r"const zahl = \(w, nachkomma\) => \{\n(.*?)\n\};", lesen("www", "seite.js"), re.S)
        self.assertTrue(m)
        rumpf = m.group(1)
        kein_wert = next(z for z in rumpf.splitlines() if "isNaN(n)" in z)
        self.assertIn("esc(", kein_wert)


if __name__ == "__main__":
    unittest.main()
