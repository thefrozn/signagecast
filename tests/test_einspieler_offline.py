# Tests für SignageCast – Einspieler aus Playlists auch offline (seit 0.81, www/player.js). Ohne JS-Laufzeit im Test:
# geprüft wird, dass die Stellen im Quelltext stehen; das Verhalten prüft der Browser-Test vor dem Release (CHANGELOG).
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import os, re, unittest

JS = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "www", "player.js"), encoding="utf-8").read()


def methode(name):
    m = re.search(r"\n  " + name + r"\([^)]*\) \{[^\n]*\n(.*?)\n  \}\n", JS, re.S)
    assert m, name
    return m.group(1)


class EinspielerOffline081(unittest.TestCase):
    def test_faellig_kennt_nur_lokal(self):
        f = methode("faellig")
        self.assertIn('if (nurLokal && e.art !== "playlist") continue;', f)
        self.assertLess(f.index("nurLokal &&"), f.index("this.gespielt[schluessel] = 1"))   # Netz-Einspieler nicht als gespielt merken

    def test_offline_vor_dem_naechsten_medium(self):
        e = methode("ersatzTick")
        self.assertLess(e.index("this.einspielerEnde()"), e.index("this.faellig(true)"))   # Netz-Einspieler enden weiter
        self.assertLess(e.index("this.faellig(true)"), e.index("this.medienStart(m)"))

    def test_tick_offline_nur_playlist(self):
        t = methode("tick")
        self.assertIn("this.faellig(this.offline)", t)
        self.assertIn("this.faelligPruefen(this.offline)", t)
        self.assertNotIn("!this.aus && !this.offline)", t)

    def test_playlist_einspieler_tragen_ihre_art(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "tvseite.py"), encoding="utf-8").read()
        self.assertIn('"art": "playlist", "folien": f', src)


if __name__ == "__main__":
    unittest.main()
