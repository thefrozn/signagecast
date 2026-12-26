# Laufschrift (seit 0.96): Die Stream-Aufnahme bleibt bei 25 Bildern/s. 30 hätte die 60 gezeichneten Bilder der TV-Seite
# glatt aufgehen lassen (bei 25 springt die Schrift abwechselnd um 4 und 6 px), schaffte aber bei 4K aus 1440p mit Foto-
# Hintergrund nur 28,5 Bilder/s mit vielen doppelten Bildern – schlechter als 25 (Release-Test 2026-12-26, Nutzer: zurück
# auf 25, ruckelfreier Stream als eigener Schritt). Die Laufschrift selbst bleibt zeitbasiert und nur über transform,
# Tempo unverändert ~120 px/s. Gemessen prüft der Release-Test (laufschrift.sh): Stream ohne Doppelbilder und Messlücken,
# Direktmodus ohne Bilder über 50 ms. Hier nur, was im Quelltext feststeht. Nur Standardbibliothek.
import os, re, unittest

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lesen(*p):
    return open(os.path.join(BASIS, *p), encoding="utf-8").read()


class Aufnahme(unittest.TestCase):
    def test_25_bilder_und_keyframe_alle_2_s(self):
        s = lesen("render", "tv-render.sh")
        self.assertEqual(s.count("-framerate 25 "), 2)         # mit und ohne eigenen Tonprozess
        self.assertEqual(s.count(" -g 50 "), 2)                # Schlüsselbild alle 2 s
        self.assertNotRegex(s, r"-framerate (?!25 )")

    def test_bildrate_ueberall_gleich(self):
        # alle Aufnahmen des Skripts mit derselben Bildrate, kein zweiter Weg mit anderer Rate
        s = lesen("render", "tv-render.sh")
        self.assertEqual(set(re.findall(r"-framerate (\S+)", s)), {"25"})

    def test_warnschwellen_unter_der_bildrate(self):
        s = lesen("app", "kette.py")
        werte = [int(x) for x in re.findall(r'fps_seite"\]? ?(?:\) or 0\))? ?[<>]=? ?(\d+)', s)]
        werte += [int(x) for x in re.findall(r"len\(br\) < (\d+)", s)]
        self.assertTrue(werte)
        self.assertTrue(all(18 <= w < 25 for w in werte), werte)
        for d in ("texte-de.js", "texte-en.js"):
            t = lesen("cockpit", "signagecast", d)
            self.assertIn("25", re.search(r'ziel: "[^"]*"', t).group(0))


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
