# README-Regel (docs/README-RULES.md, seit 2026-12-03): README.md und README.de.md bleiben ein kurzes Schaufenster.
# Geprüft: Wortzahl, Überschriften, Badges, die vier Links, feste Reihenfolge, Zeile „Neu in“ mit der aktuellen Version,
# Hauptbild (16:9, 1600 px, animiertes WebP ≤ 3 MB plus Standbild-JPG unter 400 KB, Alternativtext), Galerie, keine weiteren Tabellen, alle Links/Bilder/Anker da;
# dazu die Doku-Startseite docs/README.md mit genau vier Gruppen. Nur Standardbibliothek.
import json, os, re, struct, unittest, urllib.parse

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = open(os.path.join(BASIS, "VERSION")).read().strip()
KURZ = "v" + ".".join(VERSION.split(".")[:2])                     # „v0.87“
SPRACHEN = {
    "README.md": {"neu": "New in", "abschnitte": ["Try it", "What it does", "Learn more"], "sonst": "Deutsch",
                  "links": ["Live demo", "Install", "Docs", "Deutsch"], "rest": "Proxmox, Raspberry Pi, ISO, NAS",
                  "gruppen": ["Get started", "How-to", "Reference", "Understand"], "versprechen": ("self-hosted", "no cloud", "no subscription")},
    "README.de.md": {"neu": "Neu in", "abschnitte": ["Ausprobieren", "Was es kann", "Mehr erfahren"], "sonst": "English",
                     "links": ["Live-Demo", "Installieren", "Doku", "English"], "rest": "Proxmox, Raspberry Pi, ISO, NAS",
                     "gruppen": ["Loslegen", "Aufgaben lösen", "Nachschlagen", "Verstehen"], "versprechen": ("selbst gehostet", "ohne Cloud", "ohne Abo")},
}
MAX_WOERTER, MAX_UEBERSCHRIFTEN, MAX_BADGES, MAX_PUNKTE, MAX_GALERIE = 800, 10, 3, 8, 4


def lesen(*p):
    with open(os.path.join(BASIS, *p), encoding="utf-8") as f:
        return f.read()


def ohne_code(t):
    return re.sub(r"```.*?```", "", t, flags=re.S)


def woerter(t):
    t = ohne_code(t)
    t = re.sub(r'alt="[^"]*"', " ", t)                         # Alternativtexte zählen nicht
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)
    t = re.sub(r"\]\([^)]*\)", "] ", t)
    t = re.sub(r"`[^`]*`", " x ", t)
    return len(re.findall(r"[0-9A-Za-zÄÖÜäöüß][\w'’.-]*", t))


def slug(titel):
    """Anker wie bei GitHub: klein, Satzzeichen weg (außer - und _), Leerzeichen → -."""
    t = re.sub(r"<[^>]+>|[*`]", "", titel).strip().lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def anker(datei):
    t = ohne_code(open(datei, encoding="utf-8").read())
    return {slug(m) for m in re.findall(r"^#{1,6} +(.+?) *$", t, flags=re.M)} | set(re.findall(r'<a (?:name|id)="([^"]+)"', t))


def bildgroesse(pfad):
    """(breite, höhe) für JPG und WebP – ohne Bildbibliothek."""
    with open(pfad, "rb") as f:
        d = f.read()
    if d[:2] == b"\xff\xd8":
        i = 2
        while i < len(d):
            m, n = d[i + 1], struct.unpack(">H", d[i + 2:i + 4])[0]
            if m in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", d[i + 5:i + 9])
                return w, h
            i += 2 + n
    if d[:4] == b"RIFF" and d[8:12] == b"WEBP":
        art = d[12:16]
        if art == b"VP8X":
            return 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
        if art == b"VP8 ":
            return struct.unpack("<H", d[26:28])[0] & 0x3FFF, struct.unpack("<H", d[28:30])[0] & 0x3FFF
        if art == b"VP8L":
            b = int.from_bytes(d[21:25], "little")
            return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
    raise ValueError(f"{pfad}: weder JPG noch WebP")


# Im Release-Paket (git archive) fehlen die Doku-Bilder absichtlich (.gitattributes export-ignore) – dann nur Text prüfen
MIT_BILDERN = os.path.isdir(os.path.join(BASIS, "docs", "img"))


class ReadmeRegel(unittest.TestCase):
    def pruefe(self, name):
        s = SPRACHEN[name]
        t = lesen(name)
        roh = ohne_code(t)
        # 2. Grenzen
        self.assertLessEqual(woerter(t), MAX_WOERTER, f"{name}: zu viele Wörter")
        ueber = re.findall(r"^(#{1,6}) ", roh, flags=re.M)
        self.assertLessEqual(len(ueber), MAX_UEBERSCHRIFTEN, f"{name}: zu viele Überschriften")
        self.assertTrue(all(len(h) <= 2 for h in ueber), f"{name}: mehr als 2 Ebenen")
        self.assertFalse(re.search(r"^\|", roh, flags=re.M), f"{name}: Markdown-Tabelle")
        self.assertEqual(roh.count("<table"), 1, f"{name}: nur die Galerie darf eine Tabelle sein")
        self.assertNotIn("<details", roh)
        # 1. Reihenfolge: Logo, Satz, Badges, vier Links, Hauptbild, „Neu in“, Abschnitte
        stellen = [roh.index("signagecast-wortmarke"), roh.index("<strong>"), roh.index("shields.io"),
                   roh.index(f">{s['links'][0]}<"), roh.index("docs/img/hauptbild/"), roh.index(f"{s['neu']} {KURZ}:")]
        stellen += [roh.index(f"## {a}") for a in s["abschnitte"]]
        stellen.append(roh.index("<table"))
        self.assertEqual(stellen[:-1], sorted(stellen[:-1]), f"{name}: Reihenfolge der Abschnitte")
        self.assertTrue(roh.index(f"## {s['abschnitte'][1]}") < roh.index("<table") < roh.index(f"## {s['abschnitte'][2]}"),
                        f"{name}: Galerie gehört zwischen „Was es kann“ und „Mehr erfahren“")
        self.assertLess(roh.index("signagecast-wortmarke"), 400, f"{name}: vor dem Logo steht etwas")
        satz = re.search(r"<strong>(.*?)</strong>", roh).group(1)
        self.assertLessEqual(len(satz.split()), 15, f"{name}: Satz zu lang")
        for v in s["versprechen"]:
            self.assertIn(v.lower(), satz.lower(), f"{name}: Satz nennt „{v}“ nicht")
        badges = re.findall(r'<img src="https://(?:img\.shields\.io|github\.com/[^"]*badge\.svg)', roh)
        self.assertLessEqual(len(badges), MAX_BADGES)
        kopf = roh[roh.index(f">{s['links'][0]}<") - 300:roh.index("docs/img/hauptbild/")]
        kopf = kopf[kopf.index("<p"):]
        self.assertEqual(re.findall(r"<b>([^<]+)</b>", kopf), s["links"], f"{name}: genau vier Links")
        # 5. Hauptbild mit „Neu in“ der aktuellen Version (eine Zeile)
        zeile = next(z for z in roh.splitlines() if f"{s['neu']} " in z)
        self.assertIn(f"{s['neu']} {KURZ}:", zeile, f"{name}: „{s['neu']}“ nennt nicht {KURZ}")
        self.assertIn("CHANGELOG.md", zeile)
        self.assertEqual(roh.count(f"{s['neu']} v"), 1)
        # 6. Ausprobieren: genau ein Installationsbefehl (Docker) und die Zeile mit den anderen Wegen
        aus = t[t.index(f"## {s['abschnitte'][0]}"):t.index(f"## {s['abschnitte'][1]}")]
        bloecke = re.findall(r"```.*?```", aus, flags=re.S)
        self.assertEqual(len(bloecke), 1, f"{name}: genau ein Befehl")
        self.assertIn("docker run", bloecke[0])
        self.assertEqual(len(re.findall(r"```", t)), 2, f"{name}: weitere Code-Blöcke")
        self.assertIn(s["rest"], aus)
        # 7. Was es kann: höchstens 8 Punkte, je eine Zeile
        kann = roh[roh.index(f"## {s['abschnitte'][1]}"):roh.index("<table")]
        punkte = re.findall(r"^- .+$", kann, flags=re.M)
        self.assertTrue(1 <= len(punkte) <= MAX_PUNKTE, f"{name}: {len(punkte)} Punkte")
        self.assertFalse(re.search(r"^ {2,}\S", kann, flags=re.M), f"{name}: Punkte über mehrere Zeilen")
        # 8. Galerie: höchstens 4 Bilder, alle gleiches Format (16:9)
        galerie = re.findall(r'<img src="([^"]+)" alt="([^"]+)"', roh[roh.index("<table"):roh.index("</table>")])
        self.assertTrue(1 <= len(galerie) <= MAX_GALERIE)
        for pfad, alt in galerie if MIT_BILDERN else []:
            w, h = bildgroesse(os.path.join(BASIS, pfad))
            self.assertAlmostEqual(w / h, 16 / 9, delta=0.02, msg=f"{pfad}: nicht 16:9")
            self.assertTrue(alt.strip())
        # 9. Mehr erfahren: die vier Gruppen der Doku
        mehr = roh[roh.index(f"## {s['abschnitte'][2]}"):]
        self.assertEqual(re.findall(r"^- \*\*([^:*]+):\*\*", mehr, flags=re.M), s["gruppen"])
        return t

    def test_englisch(self):
        self.pruefe("README.md")

    def test_deutsch(self):
        self.pruefe("README.de.md")

    def test_gleiche_bilder_und_reihenfolge(self):
        """7.: gleiche Bilder (nur -en/-de) und gleiche Gliederung in beiden Sprachen."""
        bilder = lambda t: [re.sub(r"-(en|de)\.", ".", p) for p in re.findall(r'<img src="(docs/[^"]+)"', t)]   # noqa: E731
        en, de = lesen("README.md"), lesen("README.de.md")
        self.assertEqual(bilder(en), bilder(de))
        self.assertEqual(len(re.findall(r"^## ", en, flags=re.M)), len(re.findall(r"^## ", de, flags=re.M)))

    @unittest.skipUnless(MIT_BILDERN, "Release-Paket ohne Doku-Bilder")
    def test_hauptbild(self):
        """8.: Hauptbild 16:9, 1600 px breit, Alternativtext; höchstens die letzten vier im Repo. Seit 2026-12-09 animiert:
        <picture> mit animiertem WebP (höchstens 3 MB) und Standbild-JPG (unter 400 KB) für „weniger Bewegung“."""
        for name in SPRACHEN:
            m = re.search(r'<picture><source media="\(prefers-reduced-motion: reduce\)" srcset="(docs/img/hauptbild/[^"]+)">'
                          r'<img src="(docs/img/hauptbild/[^"]+)" alt="([^"]*)"[^>]*></picture>', lesen(name))
            self.assertTrue(m, f"{name}: Hauptbild ohne <picture> mit Standbild für „weniger Bewegung“")
            still, pfad, alt = m.groups()
            sprache = "en" if name == "README.md" else "de"
            self.assertEqual(pfad, f"docs/img/hauptbild/{KURZ}-{sprache}.webp")
            self.assertEqual(still, f"docs/img/hauptbild/{KURZ}-{sprache}.jpg")
            for datei, grenze in ((pfad, 3072), (still, 400)):
                w, h = bildgroesse(os.path.join(BASIS, datei))
                self.assertEqual(w, 1600, datei)
                self.assertAlmostEqual(w / h, 16 / 9, delta=0.01, msg=datei)
                self.assertLess(os.path.getsize(os.path.join(BASIS, datei)), grenze * 1024, datei)
            self.assertGreater(len(alt.split()), 4, f"{name}: Alternativtext fehlt")
        # Nachtrag 2026-12-04: Messwerte der Montage (werkzeug/hauptbild.py) liegen neben dem Bild
        werte = json.load(open(os.path.join(BASIS, "docs", "img", "hauptbild", f"{KURZ}-pruefung.json"), encoding="utf-8"))
        for sprache in ("de", "en"):
            w = werte[sprache]
            self.assertGreaterEqual(w["bildschirm_anteil"], 0.40, f"{sprache}: Bildschirm unter 40 % der Breite")
            self.assertLessEqual(w["vergroesserung"], 1.25, f"{sprache}: Raumfoto zu stark vergrößert")
            self.assertGreaterEqual(w["kleinste_schrift_prozent"], 1.5, f"{sprache}: kleinste Schrift unter 1,5 %")
            self.assertGreaterEqual(w["groesste_schrift_prozent"], 2.0, f"{sprache}: größte Schrift unter 2 %")
            self.assertLessEqual(w["verzerrung_prozent"], 2.0, f"{sprache}: TV-Seite verzerrt")
            self.assertFalse(w["fehler"], f"{sprache}: {w['fehler']}")
            # Nachtrag 2026-12-09: ausgeloste Effekte, nahtlose Schleife 6–8 s, Bewegung nur im Fernseher
            self.assertEqual(sorted(w["animation"]), ["betonung", "erscheinen", "verschwinden"], f"{sprache}: Effekte fehlen")
            a = w["animiert"]
            self.assertTrue(5900 <= a["dauer_ms"] <= 8100 and a["schleife"], f"{sprache}: Schleife {a['dauer_ms']} ms")
            self.assertGreater(a["bewegung"], 0.004, f"{sprache}: keine sichtbare Animation")
            self.assertLessEqual(a["bewegung_aussen"], 0.0005, f"{sprache}: Bewegung außerhalb des Fernsehers")
            self.assertLessEqual(a["naht"], 0.0005, f"{sprache}: Schleife nicht nahtlos")
        versionen = {re.sub(r"-(en|de)\.\w+$", "", n) for n in os.listdir(os.path.join(BASIS, "docs", "img", "hauptbild"))
                     if n.endswith((".jpg", ".webp"))}
        self.assertLessEqual(len(versionen), 4, "nur die letzten vier Hauptbilder bleiben im Repo")

    def test_links_bilder_anker(self):
        """6.: alle lokalen Links und Bilder existieren, Anker ebenfalls (README und Doku-Startseite)."""
        for name in ("README.md", "README.de.md", os.path.join("docs", "README.md")):
            t = lesen(name)
            ordner = os.path.dirname(os.path.join(BASIS, name))
            ziele = re.findall(r'\]\(([^)\s]+)\)', t) + re.findall(r'(?:href|src|srcset)="([^"]+)"', t)
            for z in ziele:
                if re.match(r"[a-z]+:", z) or z.startswith("#"):
                    if z.startswith("#"):
                        self.assertIn(z[1:], anker(os.path.join(BASIS, name)), f"{name}: Anker {z}")
                    continue
                pfad, _, frag = urllib.parse.unquote(z).partition("#")
                datei = os.path.normpath(os.path.join(ordner, pfad))
                if not MIT_BILDERN and re.search(r"\.(jpg|jpeg|png|gif|webp)$", datei):
                    continue
                self.assertTrue(os.path.exists(datei), f"{name}: {z} fehlt")
                if frag and datei.endswith(".md"):
                    self.assertIn(frag, anker(datei), f"{name}: Anker {z}")

    def test_doku_startseite_vier_gruppen(self):
        t = lesen("docs", "README.md")
        self.assertEqual(re.findall(r"^## (.+)$", t, flags=re.M)[:4], SPRACHEN["README.md"]["gruppen"])
        self.assertEqual(re.findall(r"^\*\*(.+)\*\*$", t, flags=re.M), SPRACHEN["README.de.md"]["gruppen"])
        for seite in ("README-RULES.md", "README-RULES.de.md", "LEGAL.md", "LEGAL.de.md", "FEATURES.md", "FEATURES.de.md"):
            self.assertIn(f"({seite})", t, f"docs/README.md verlinkt {seite} nicht")


if __name__ == "__main__":
    unittest.main()
