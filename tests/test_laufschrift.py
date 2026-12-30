# Laufschrift (seit 0.96): Die Stream-Aufnahme bleibt bei 25 Bildern/s. 30 hätte die 60 gezeichneten Bilder der TV-Seite
# glatt aufgehen lassen (bei 25 springt die Schrift abwechselnd um 4 und 6 px), schaffte aber bei 4K aus 1440p mit Foto-
# Hintergrund nur 28,5 Bilder/s mit vielen doppelten Bildern – schlechter als 25 (Release-Test 2026-12-26, Nutzer: zurück
# auf 25). Seit 0.97 rückt die Schrift im Stream stattdessen im Takt der Aufnahme weiter (Klasse Takt). Die Laufschrift selbst bleibt zeitbasiert und nur über transform,
# Tempo unverändert ~120 px/s. Gemessen prüft der Release-Test (laufschrift.sh): Stream ohne Doppelbilder und Messlücken,
# Direktmodus ohne Bilder über 50 ms. Hier nur, was im Quelltext feststeht. Nur Standardbibliothek.
import os, re, subprocess, sys, tempfile, unittest
from unittest import mock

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


class Takt(unittest.TestCase):
    """Seit 0.97: Laufschrift und Teilchen im Stream im Takt der Aufnahme; ohne Takt alles wie bisher."""
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
        os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
        import dienst_ganz                                     # noqa: F401 – legt app/ in den Suchpfad

    def lese_takt(self, inhalt):
        import kette
        echt = open
        def auf(p, *a, **k):
            if str(p) != "/dev/shm/signagecast-takt-tv":
                return echt(p, *a, **k)
            if inhalt is None:
                raise FileNotFoundError(p)
            return mock.mock_open(read_data=inhalt)()
        with mock.patch("builtins.open", auf):
            return kette.takt("tv")

    def test_takt_nur_bei_brauchbarem_start(self):
        t = self.lese_takt("1798531704.530729\n")
        self.assertEqual(t["ms"], 40)
        self.assertAlmostEqual(t["start_ms"], 1798531704530.729, places=2)
        for kaputt in (None, "", "N/A", "0.000000", "-5", "nan", "inf"):
            self.assertIsNone(self.lese_takt(kaputt), kaputt)

    def test_skript_behaelt_nur_den_start_und_reicht_fehler_weiter(self):
        s = lesen("render", "tv-render.sh")
        block = re.search(r"\( (while IFS= read -r z; do case \$z in\n.*?esac; done) \) < \"\$MFIFO\"", s, re.S).group(1)
        with tempfile.TemporaryDirectory() as o:
            ziel = os.path.join(o, "takt")
            ein = ("[info] Input #0, x11grab, from ':99':\n[info]   Duration: N/A, start: 1798531704.530729, bitrate: 1 kb/s\n"
                   "[info] Input #1, lavfi, from 'x':\n[info]   Duration: N/A, start: 0.000000, bitrate: 1 kb/s\n"
                   "[info]   Duration: N/A, start: 1798531999.000000, bitrate: 1 kb/s\n[x11grab @ 0x1] [warning] egal\n[hevc_vaapi @ 0x1] [error] kaputt\n")
            r = subprocess.run(["sh", "-c", block], input=ein, text=True, capture_output=True, env=dict(os.environ, TAKT=ziel))
            self.assertEqual(open(ziel).read(), "1798531704.530729\n")
            self.assertEqual(r.stderr, "[hevc_vaapi @ 0x1] [error] kaputt\n")
        self.assertEqual(s.count("-loglevel level+info"), 2)
        self.assertEqual(s.count('2> "$MFIFO" & FF=$!'), 2)

    def test_abstand_passt_zur_bildrate(self):
        self.assertEqual(self.lese_takt("1798531704.5")["ms"] * 25, 1000)

    def test_nur_in_der_kette(self):
        self.assertIn('takt(t["id"]) if kette else None', lesen("app", "tvseite.py"))
        s = lesen("www", "seite.js")
        self.assertIn("if (!KETTE || !t ||", s)
        self.assertIn("function laufTakt() { return schneeStufe ? null : TAKT; }", s)   # bei Schnee frei wie bis 0.96
        self.assertIn("  if (takt) {\n", s)
        p = lesen("www", "partikel.js")
        self.assertIn("takt ? im_takt : bild_zeichnen", p)
        self.assertEqual(p, lesen("cockpit", "signagecast", "partikel.js"))

    def test_helligkeit_blendet_kurz(self):
        """Bis 0.96 blendete der Hintergrund seine Helligkeit 60 s lang (auch nach jedem Laden): eine Minute Ruckeln."""
        css = re.sub(r"/\*.*?\*/", "", lesen("www", "stil.css"), flags=re.S)
        zeiten = [float(z) * (1 if e == "s" else .001) for z, e in re.findall(r"\bfilter\s+([\d.]+)(m?s)\b", css)]
        self.assertTrue(zeiten)
        self.assertLessEqual(max(zeiten), 3)

    def test_lasthinweis_beim_schnee(self):
        self.assertEqual(lesen("cockpit", "signagecast", "layout-daten.js").count("              last: "), 2)
        self.assertIn("${l.schneefall ? `<p class=\"leise\" id=\"lSchneeLast\">", lesen("cockpit", "signagecast", "layout.js"))


if __name__ == "__main__":
    unittest.main()
