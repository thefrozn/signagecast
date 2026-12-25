# Laufschrift ruckelfrei (seit 0.96): Die Stream-Aufnahme läuft mit 30 Bildern/s, damit die 60 gezeichneten Bilder der
# TV-Seite glatt aufgehen (bei 25 sprang die Schrift abwechselnd um 2 und 3 gezeichnete Bilder). Die Laufschrift selbst
# bleibt zeitbasiert und nur über transform (Direktmodus ohne Rechnen je Bild), Tempo unverändert ~120 px/s – bestehende
# Layouts laufen gleich schnell. Die gemessenen Grenzen (Sprung ≤ 1 px im Stream, keine Bilder > 50 ms im Direktmodus)
# prüft der Release-Test (laufschrift.sh); hier nur, was im Quelltext feststeht. Nur Standardbibliothek.
import os, re, unittest

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lesen(*p):
    return open(os.path.join(BASIS, *p), encoding="utf-8").read()


class Aufnahme(unittest.TestCase):
    def test_30_bilder_und_keyframe_alle_2_s(self):
        s = lesen("render", "tv-render.sh")
        self.assertIn("\nFPS=30\n", s)
        self.assertEqual(s.count("-framerate $FPS"), 2)        # mit und ohne eigenen Tonprozess
        self.assertEqual(s.count("-g $((FPS * 2)) "), 2)
        self.assertNotRegex(s, r"-framerate \d")
        self.assertNotRegex(s, r"-g \d")

    def test_60_durch_bildrate_ganzzahlig(self):
        fps = int(re.search(r"\nFPS=(\d+)\n", lesen("render", "tv-render.sh")).group(1))
        self.assertEqual(60 % fps, 0)

    def test_warnschwellen_unter_der_bildrate(self):
        s = lesen("app", "kette.py")
        werte = [int(x) for x in re.findall(r'fps_seite"\]? ?(?:\) or 0\))? ?[<>]=? ?(\d+)', s)]
        werte += [int(x) for x in re.findall(r"len\(br\) < (\d+)", s)]
        self.assertTrue(werte)
        self.assertTrue(all(20 <= w < 30 for w in werte), werte)
        for d in ("texte-de.js", "texte-en.js"):
            t = lesen("cockpit", "signagecast", d)
            self.assertNotIn("25", re.search(r'ziel: "[^"]*"', t).group(0))


class Laufband(unittest.TestCase):
    def test_tempo_unveraendert(self):
        s = lesen("www", "seite.js")
        self.assertIn('sp.style.animationDuration = Math.max(8, weg / 120) + "s";', s)

    def test_nur_transform_und_zeitbasiert(self):
        css = lesen("www", "stil.css")
        for typ in ("typ-text", "typ-apiliste"):
            regel = re.search(r"\." + typ + r"\.laufband span \{([^}]*)\}", css).group(1)
            self.assertIn("will-change: transform", regel)
            self.assertIn("animation: laufband linear infinite", regel)
            self.assertEqual(re.findall(r"\b(?:left|margin-left)\s*:\s*([^;]+)", regel), ["0"])   # Lage fest, nur transform bewegt
        bild = re.search(r"@keyframes laufband \{([^@]*?)\}\s*\}", css).group(1)
        self.assertNotRegex(bild, r"\b(left|right|margin|width)\s*:")


if __name__ == "__main__":
    unittest.main()
