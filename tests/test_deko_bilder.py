# Saison-Deko als KI-Bilder (seit 0.96): jedes Objekt in zwei Größen und unter 300 KB, Herkunft und Prüfsumme je Datei in
# docs/LIZENZEN-DEKO.md, Kugeln rund (1:1 ± 2 %), nie verzerrt dargestellt, Farbe bei Bildern ausgeblendet, Offline-Kopie
# vollständig, bestehende Layouts laden fehlerfrei.
import hashlib, json, math, os, re, shutil, subprocess, sys, unittest
from collections import defaultdict, deque

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, os.path.join(WURZEL, "app"))
import layouts as L    # noqa: E402
import offline as OF   # noqa: E402

DEKO = os.path.join(WURZEL, "www", "deko")
SVG = {"tannenbaum", "tannenbaum_flach"}                     # Fluent Emoji (MIT), siehe test_saison
BILDER = [o for o in L.DEKO_OBJEKTE if o not in SVG and o != "jahreszahl"]


def lesen(*teile):
    with open(os.path.join(WURZEL, *teile), encoding="utf-8") as f:
        return f.read()


def masse(pfad):
    aus = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", pfad],
                         capture_output=True, text=True, check=True).stdout.strip()
    return tuple(map(int, aus.split(",")))


class Dateien(unittest.TestCase):
    def test_jedes_objekt_in_zwei_groessen_unter_300kb(self):
        for o in BILDER:
            for n in (o, o + "-klein"):
                with self.subTest(n):
                    p = os.path.join(DEKO, n + ".webp")
                    self.assertTrue(os.path.exists(p))
                    self.assertLess(os.path.getsize(p), 300_000)
                    with open(p, "rb") as f:
                        kopf = f.read(16)
                    self.assertEqual((kopf[:4], kopf[8:12]), (b"RIFF", b"WEBP"))
        self.assertLess(os.path.getsize(os.path.join(DEKO, "jahr-gold.webp")), 300_000)

    def test_nichts_uebrig(self):
        erwartet = {f"{o}{g}.webp" for o in BILDER for g in ("", "-klein")} | {"jahr-gold.webp", "tannenbaum.svg",
                                                                                  "tannenbaum-flach.svg", "LICENSE-fluentui-emoji"}
        self.assertEqual(set(os.listdir(DEKO)), erwartet)       # keine alten Zeichnungen, nichts Unbekanntes

    @unittest.skipUnless(shutil.which("ffprobe"), "ffprobe fehlt")
    def test_masse_wie_in_der_seite(self):
        js = lesen("www", "seite.js")
        tab = json.loads(re.sub(r"(\w+):", r'"\1":', re.search(r"const DEKO_KI = (\{.*?\});", js, re.S).group(1)))
        self.assertEqual(sorted(tab), sorted(BILDER))
        for o in BILDER:
            with self.subTest(o):
                g, k = masse(os.path.join(DEKO, o + ".webp")), masse(os.path.join(DEKO, o + "-klein.webp"))
                self.assertEqual(list(g), tab[o])
                self.assertLessEqual(abs(k[0] - g[0] // 2), 1)                       # klein = halbe Breite
                self.assertLess(abs(k[0] / k[1] - g[0] / g[1]) / (g[0] / g[1]), 0.02)   # gleiches Seitenverhältnis

    def test_herkunft_und_pruefsumme_je_datei(self):
        doku = lesen("docs", "LIZENZEN-DEKO.md")
        for n in sorted(x for x in os.listdir(DEKO) if x.endswith(".webp")):
            with self.subTest(n):
                with open(os.path.join(DEKO, n), "rb") as f:
                    summe = hashlib.sha256(f.read()).hexdigest()
                zeile = next((z for z in doku.splitlines() if z.startswith(f"| `www/deko/{n}` |")), "")
                self.assertIn(f"`{summe}`", zeile, "Prüfsumme in docs/LIZENZEN-DEKO.md nachziehen")
                self.assertRegex(zeile, r"gpt-image-2 \(medium, \d+x\d+\), 1min\.AI, 20\d\d-\d\d-\d\d")
                self.assertGreater(len(zeile.rsplit("|", 2)[1].strip()), 40)            # Prompt steht da
        for x in ("## English", "## Deutsch", "commercially", "kommerziell", "THIRD_PARTY_NOTICES.md"):
            self.assertIn(x, doku)
        self.assertNotRegex(doku, r"(?i)user_?id|team_?id|api[-_ ]?key|Bearer")   # keine Konto- oder Schlüsseldaten

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
    def test_kugeln_rund(self):
        # Je Kugel (zusammenhängende deckende Fläche): breiteste Zeile gegen die Höhe, aus den Zeilen breiter als der halbe
        # Durchmesser auf den ganzen Kreis hochgerechnet – Kappe und Faden sind schmaler und zählen nicht.
        for n in ("kugeln", "kugeln-klein"):
            p = os.path.join(DEKO, n + ".webp")
            w, h = masse(p)
            roh = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True, check=True).stdout
            m = bytearray(1 if roh[4 * i + 3] > 200 else 0 for i in range(w * h))
            gesehen, verhaeltnisse = bytearray(w * h), []
            for s in range(w * h):
                if not m[s] or gesehen[s]:
                    continue
                q, zeilen = deque([s]), defaultdict(int)
                gesehen[s] = 1
                while q:
                    p_ = q.popleft()
                    x, y = p_ % w, p_ // w
                    zeilen[y] += 1
                    for d in ((p_ - 1) if x else -1, (p_ + 1) if x < w - 1 else -1, p_ - w, p_ + w):
                        if 0 <= d < w * h and m[d] and not gesehen[d]:
                            gesehen[d] = 1
                            q.append(d)
                if sum(zeilen.values()) < 0.02 * w * h:
                    continue
                dm = max(zeilen.values())
                hoch = sum(1 for z in zeilen.values() if z > 0.5 * dm) / math.sqrt(1 - 0.25)
                verhaeltnisse.append(dm / hoch)
            with self.subTest(n):
                self.assertEqual(len(verhaeltnisse), 3)
                for v in verhaeltnisse:
                    self.assertAlmostEqual(v, 1, delta=0.02)

    def test_offline_kopie_vollstaendig(self):
        da = {a for a, _ in OF.www_dateien(os.path.join(WURZEL, "www"))}
        for n in os.listdir(DEKO):
            if not n.startswith("LICENSE"):
                self.assertIn("/deko/" + n, da)


class Darstellung(unittest.TestCase):
    def test_nie_verzerrt(self):
        css = lesen("www", "stil.css")
        teil = css[css.index("/* Saison-Deko (seit 0.95)"):css.index("@media (prefers-reduced-motion: reduce) { .typ-saisondeko")]
        self.assertIn("object-fit: contain", teil)                         # Einzelbilder behalten ihr Seitenverhältnis
        self.assertIn("background: center top / auto 100% repeat-x", teil)   # Ränder wiederholt, nie gestreckt
        self.assertNotRegex(teil, r"object-fit: (fill|cover)|background-size: 100% 100%")
        js = lesen("www", "seite.js")
        bau = js[js.index("function dekoBauen"):js.index("// Neujahrszahl")]
        self.assertNotIn("preserveAspectRatio", bau)
        self.assertEqual(re.search(r"const DEKO_RAND = (\[.*?\]);", js).group(1), '["lichterkette", "girlande"]')

    def test_bewegung_nur_transform_und_deckkraft(self):
        css = lesen("www", "stil.css")
        teil = css[css.index("/* Saison-Deko (seit 0.95)"):]
        for name, inhalt in re.findall(r"@keyframes (deko-[\w-]+) \{(.*?)\} \}", teil):
            with self.subTest(name):
                self.assertNotRegex(inhalt, r"filter|background|width|height|left|top")

    def test_farbe_bei_bildern_ausgeblendet(self):
        js = lesen("cockpit", "signagecast", "layout.js")
        self.assertEqual(json.loads(re.search(r"const DEKO_FARBIG = (\[.*?\]);", js).group(1)), list(L.DEKO_FARBIG))
        self.assertIn('if (k === "farbe" && !DEKO_FARBIG.includes(o.objekt)) return `<p class="leise">${esc(D.bildFarbe)}</p>`;', js)
        self.assertEqual(L.DEKO_FARBIG, ("tannenbaum_flach",))
        for sp in ("Farbe: Dieses Objekt ist ein fertiges Bild", "Colour: this object is a finished picture"):
            self.assertIn(sp, lesen("cockpit", "signagecast", "layout-daten.js"))

    def test_neue_objekte_und_haengen(self):
        self.assertEqual(L.DEKO_GRUPPEN["weihnachten"][-2:], ("tannenzweig", "girlande"))
        for o in ("girlande", "tannenzweig"):
            with self.subTest(o):
                e = L.pruefe_layout({"id": "x1", "elemente": [{"id": "d", "typ": "saisondeko", "x": 0, "y": 0, "w": 9, "h": 9,
                                                              "optionen": {"objekt": o, "spiegeln": "waagrecht"}}]})["elemente"][0]
                self.assertEqual(e["optionen"]["spiegeln"], "waagrecht")
                with self.assertRaises(L.Meldung):                    # nie senkrecht: Kugel und Zweig hängen nach unten
                    L.pruefe_layout({"id": "x1", "elemente": [{"id": "d", "typ": "saisondeko", "x": 0, "y": 0, "w": 9, "h": 9,
                                                              "optionen": {"objekt": o, "spiegeln": "senkrecht"}}]})

    def test_bestehende_layouts_laden_fehlerfrei(self):
        # ein Layout aus 0.95 mit jedem alten Objekt und eigener Farbe: lädt unverändert (Farbe bleibt gespeichert)
        alt = [o for o in L.DEKO_OBJEKTE if o not in ("tannenzweig", "girlande")]
        el = [{"id": f"d{i}", "typ": "saisondeko", "x": 0, "y": 0, "w": 10, "h": 3,
               "optionen": {"gruppe": next(g for g, v in L.DEKO_GRUPPEN.items() if o in v), "objekt": o, "farbe": "#123456",
                            "bewegung": True, "spiegeln": "keins"}} for i, o in enumerate(alt)]
        l = L.pruefe_layout({"id": "alt", "elemente": json.loads(json.dumps(el))})
        self.assertEqual([e["optionen"] for e in l["elemente"]], [e["optionen"] for e in el])
        neu, hinweise = L.import_pruefen({"id": "alt", "elemente": json.loads(json.dumps(el))})   # auch als Datei übernommen
        self.assertEqual(hinweise, [])
        self.assertEqual([e["optionen"] for e in neu["elemente"]], [e["optionen"] for e in el])


if __name__ == "__main__":
    unittest.main()
