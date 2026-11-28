# Seit 0.72.3 (Sprint 0, Ziel 3): Die Zahl der Tests darf nicht sinken – beim Aufteilen oder Umbauen geht keiner verloren.
import os, unittest

MINDESTENS = 670          # Stand 0.72.3 ohne diesen Test; nur erhöhen, nie senken


class Anzahl(unittest.TestCase):
    def test_nicht_weniger_tests(self):
        alle = unittest.defaultTestLoader.discover(os.path.dirname(os.path.abspath(__file__)), pattern="test_*.py")

        def zaehlen(s):
            return sum(zaehlen(x) for x in s) if isinstance(s, unittest.TestSuite) else 1
        n = zaehlen(alle) - 1     # ohne diesen Test
        self.assertGreaterEqual(n, MINDESTENS)
