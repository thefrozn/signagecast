# Bootbild (seit 0.94): Logo vom Kernel bis zum ersten Bild auf Pi-Player, PC-Player, Kompakt-Image und Server-ISO,
# Logo statt Schwarz in den Statusbildschirmen des Agenten, Ladebild der TV-Seite, Fehlerseite nach Frist.
import importlib.util, json, os, re, subprocess, sys, tempfile, time, unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, HIER)
from agent_hilfe import ersetzt, lade   # noqa: E402

BB = os.path.join(WURZEL, "player", "bootbild")
PLY = os.path.join(BB, "plymouth")


def lies(*teile):
    with open(os.path.join(WURZEL, *teile), encoding="utf-8") as f:
        return f.read()


class Dateien(unittest.TestCase):
    def test_bootbild_klein_und_vollstaendig(self):
        namen = set(os.listdir(PLY))
        self.assertTrue({"signagecast.plymouth", "signagecast.script", "logo.png"} <= namen)
        self.assertEqual(sorted(n for n in namen if n.startswith("glanz-")), [f"glanz-{i:03d}.png" for i in range(125)])
        groesse = sum(os.path.getsize(os.path.join(PLY, n)) for n in namen)
        self.assertLess(groesse, 900_000)          # mit den beim Bau erzeugten Logo-Videos (~70 KB) unter 1 MB
        self.assertFalse([n for n in os.listdir(BB) if n.endswith(".mp4")])   # Videos entstehen erst beim Image-Bau

    def test_logo_dateien_in_groesse(self):
        logo = os.path.join(WURZEL, "docs", "logo")
        for n, grenze in (("signagecast-logo-poliert-512.png", 300_000), ("signagecast-wortmarke-poliert-hell.png", 300_000),
                          ("signagecast-wortmarke-poliert-dunkel.png", 300_000), ("signagecast-wortmarke-poliert-hell.webp", 2_000_000),
                          ("signagecast-wortmarke-poliert-dunkel.webp", 2_000_000),
                          ("signagecast-vorschau.jpg", 300_000)):
            self.assertLess(os.path.getsize(os.path.join(logo, n)), grenze, n)
        for n in ("signagecast-logo.svg", "signagecast-wortmarke.svg", "signagecast-wortmarke-dunkel.svg"):
            self.assertTrue(os.path.exists(os.path.join(logo, n)), n)       # Originale bleiben
        self.assertLess(os.path.getsize(os.path.join(WURZEL, "www", "bilder", "laden-logo.png")), 300_000)

    def test_kein_hinweis_auf_tasten(self):
        s = open(os.path.join(PLY, "signagecast.script"), encoding="utf-8").read()
        code = "\n".join(z.split("#")[0] for z in s.splitlines())          # nur Code, keine Kommentare
        self.assertNotRegex(code.lower(), r"esc|taste|drück|press|key")
        self.assertNotIn("SetKeyboardInputFunction", code)               # Esc bleibt bei Plymouth (Startmeldungen)
        self.assertEqual(code.count("Image.Text("), 1)                   # Text nur für Meldungen (Fehlerseite)
        self.assertIn("Plymouth.SetMessageFunction(meldung)", code)


class Images(unittest.TestCase):
    def test_kernelzeile_mit_splash(self):
        for datei in (("player", "bauen.sh"), ("kompakt", "bauen.sh")):
            z = [l for l in lies(*datei).splitlines() if "loglevel=3" in l]
            self.assertEqual(len(z), 1, datei)
            self.assertIn(" splash plymouth.ignore-serial-consoles ", z[0], datei)
        grub = lies("player", "pc", "bauen.sh")
        normal = re.search(r'menuentry "SignageCast Player" \{\n\s*linux ([^\n]+)', grub).group(1)
        meldungen = re.search(r'menuentry "SignageCast Player \(Startmeldungen\)" \{\n\s*linux ([^\n]+)', grub).group(1)
        self.assertIn(" splash ", normal)
        self.assertNotIn("splash", meldungen)                             # Eintrag mit Startmeldungen bleibt (Esc)
        self.assertIn("bootbild/einrichten.sh player", lies("player", "pc", "einrichten.sh"))
        self.assertIn("bootbild/einrichten.sh player", lies("player", "bauen.sh"))
        self.assertIn("bootbild/einrichten.sh kompakt", lies("kompakt", "bauen.sh"))
        iso = lies("iso", "spaet.sh")
        self.assertIn("bootbild/einrichten.sh server", iso)
        self.assertRegex(iso, r"if in-target sh [^\n]*einrichten\.sh server; then")   # Fehler bricht nie die Installation ab
        self.assertIn("plymouth", lies("iso", "preseed.cfg"))

    def test_einrichten(self):
        e = lies("player", "bootbild", "einrichten.sh")
        self.assertIn('if [ "$ART" != server ]; then', e)
        self.assertIn("systemctl mask plymouth-quit.service plymouth-quit-wait.service", e)
        # nicht in die Initramfs (sonst +30 MB, PC-Player +2,4 s Startzeit) – Stub vor der Installation des Pakets
        self.assertLess(e.index("--add /usr/share/initramfs-tools/hooks/plymouth"), e.index("apt-get install"))
        self.assertIn("--divert /usr/share/initramfs-tools/plymouth-hook.signagecast-aus", e)   # nicht im Hook-Ordner
        self.assertLess(e.index("for d in scripts/init-premount scripts/init-bottom scripts/panic; do"), e.index("apt-get install"))
        self.assertIn('> "/etc/initramfs-tools/$d/plymouth"', e)
        self.assertIn("systemctl enable signagecast-bootfrist.timer", e)
        t = lies("player", "bootbild", "signagecast-bootfrist.timer")
        self.assertIn("OnBootSec=3min", t)
        v = lies("player", "bootbild", "videos.sh")
        self.assertIn("-frames:v 125", v)
        self.assertIn("ffmpeg", lies(".github", "workflows", "player.yml"))


class Frist(unittest.TestCase):
    """bootfrist.sh mit einem Plymouth-Ersatz: Fehlerseite nur, wenn das Bootbild nach der Frist noch steht und niemand
    übernommen hat – Logo, ein Satz, die Adresse der Verwaltung."""

    def lauf(self, sprache="de", marken=(), laeuft=True, lebt_alter=None, art="player"):
        d = tempfile.mkdtemp()
        bin_ = os.path.join(d, "bin")
        os.makedirs(bin_)
        protokoll = os.path.join(d, "aufrufe")
        p = os.path.join(bin_, "plymouth")
        with open(p, "w") as f:
            f.write(f'#!/bin/sh\necho "$@" >> {protokoll}\n[ "$1" = --ping ] && exit {0 if laeuft else 1}\nexit 0\n')
        os.chmod(p, 0o755)
        lauf_ = os.path.join(d, "lauf")
        os.makedirs(lauf_)
        for m in marken:
            open(os.path.join(lauf_, m), "w").close()
        if lebt_alter is not None:
            m = os.path.join(lauf_, "agent-lebt")
            open(m, "w").close()
            t = time.time() - lebt_alter
            os.utime(m, (t, t))
        konfig = os.path.join(d, "signagecast.json")
        with open(konfig, "w") as f:
            json.dump({"server": "http://192.0.2.5:8890", "sprache": sprache, "id": "x"}, f)
        env = dict(os.environ, PATH=bin_ + ":" + os.environ["PATH"], SC_LAUF=lauf_, SC_KONFIGE=os.path.join(d, "fehlt.json") + ":" + konfig)
        r = subprocess.run(["sh", os.path.join(BB, "bootfrist.sh"), art], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        aufrufe = []
        if os.path.exists(protokoll):
            with open(protokoll) as f:
                aufrufe = f.read().splitlines()
        return [a for a in aufrufe if a.startswith("display-message")], lauf_

    def test_fehlerseite_nach_frist(self):
        m, lauf_ = self.lauf()
        self.assertEqual(m, ["display-message --text=SignageCast konnte nicht starten.",
                             "display-message --text=Verwaltung: https://192.0.2.5:19090"])
        self.assertTrue(os.path.exists(os.path.join(lauf_, "bootfrist-gezeigt")))
        m, _ = self.lauf(sprache="en")
        self.assertEqual(m, ["display-message --text=SignageCast could not start.",
                             "display-message --text=Admin: https://192.0.2.5:19090"])

    def test_keine_fehlerseite(self):
        self.assertEqual(self.lauf(marken=("bootbild-frei",))[0], [])          # Agent/Startbildschirm hat übernommen
        self.assertEqual(self.lauf(marken=("bootfrist-gezeigt",))[0], [])      # nur einmal
        self.assertEqual(self.lauf(laeuft=False)[0], [])                       # kein Bootbild mehr
        self.assertEqual(self.lauf(lebt_alter=5)[0], [])                       # Agent lebt (z. B. Fernseher aus)
        self.assertEqual(len(self.lauf(lebt_alter=300)[0]), 2)                 # Agent seit 5 min still

    def test_kompakt_eigene_adresse(self):
        m, _ = self.lauf(art="kompakt")
        self.assertEqual(m[0], "display-message --text=SignageCast konnte nicht starten.")
        self.assertRegex(m[1], r"^display-message --text=Verwaltung: https://\S+:19090$")


class Agent(unittest.TestCase):
    def anzeige(self, videos=True):
        a = lade()
        d = tempfile.mkdtemp()
        if videos:
            for n in ("status.mp4", "einrichtung.mp4"):
                open(os.path.join(d, n), "w").close()
        an = a.anzeige.Anzeige()
        befehle = []
        an.befehl = lambda *args, warten=True: befehle.append(args)
        return a, an, d, befehle

    def test_status_vor_dem_logo(self):
        a, an, d, b = self.anzeige()
        with ersetzt(BOOTBILD=d):
            an.zeigen(["Verbinde mit dem Server …", "Wartezimmer"])
        self.assertIn(("set_property", "loop-file", "inf"), b)
        self.assertIn(("loadfile", f"{d}/status.mp4", "replace"), b)
        osd = [x for x in b if x[0] == "osd-overlay"][0][3]
        self.assertIn("\\pos(960,660)\\fs38", osd)                     # klein unter dem Logo
        self.assertIn("Verbinde mit dem Server …", osd)

    def test_einrichtung_unveraendert_lesbar(self):
        """Kopplungscode, „nicht eingerichtet“ usw.: gleicher Text, gleiche Größe und Lage wie bis 0.93 – nur das kleine
        Logo oben kommt dazu."""
        a, an, d, b = self.anzeige()
        zeilen = ["Code: 123 456", "In der SignageCast-Verwaltung …", "Der Code gilt 10 Minuten …", "Pi 4 · LAN"]
        with ersetzt(BOOTBILD=d):
            an.zeigen(zeilen, art="einrichtung")
        self.assertIn(("loadfile", f"{d}/einrichtung.mp4", "replace"), b)
        osd = [x for x in b if x[0] == "osd-overlay"][0][3]
        self.assertIn("{\\an5\\pos(960,540)\\fs64\\bord0\\shad0\\b1}Code: 123 456", osd)
        for i, z in enumerate(zeilen[1:]):
            self.assertIn(f"{{\\an5\\pos(960,{640 + 60 * i})\\fs38\\bord0\\shad0}}{z}", osd)

    def test_qr_bildschirme_wie_bisher(self):
        a, an, d, b = self.anzeige()
        def qrencode(*x, **k):
            open(x[2], "w").close()
            return (0, "")
        with ersetzt(BOOTBILD=d, lauf=qrencode, LAUF=d):
            an.zeigen(["WLAN einrichten", "Netz: SignageCast-1234", "Passwort: abcd"], qr="WIFI:T:WPA;S:SignageCast-1234;P:abcd;;")
        self.assertIn(("loadfile", f"{d}/qr.png", "replace"), b)
        self.assertFalse([x for x in b if x[0] == "loadfile" and x[1].endswith(".mp4")])
        osd = [x for x in b if x[0] == "osd-overlay"][0][3]
        self.assertIn("Passwort: abcd", osd)
        self.assertIn("Netz: SignageCast-1234", osd)

    def test_schwarz_wenn_aus_oder_ohne_videos(self):
        a, an, d, b = self.anzeige()
        with ersetzt(BOOTBILD=d):
            an.zeigen([""])                                            # Bildschirm laut Zeitplan aus
        self.assertIn(("stop",), b)
        a, an, d, b = self.anzeige(videos=False)                      # Images bis 0.93
        with ersetzt(BOOTBILD=d):
            an.zeigen(["Verbinde mit dem Server …"])
        self.assertIn(("stop",), b)
        self.assertFalse([x for x in b if x[0] == "loadfile"])

    def test_logo_nie_ueber_inhalt(self):
        a, an, d, b = self.anzeige()
        with ersetzt(BOOTBILD=d):
            an.zeigen(["SignageCast startet …"])
            b.clear()
            an.eigenschaft = lambda n: None
            an.spielen("http://server:8888/kanal/index.m3u8")
        self.assertEqual(b[0], ("osd-overlay", 1, "none", ""))         # Statuszeile weg
        self.assertIn(("set_property", "loop-file", "no"), b)           # Logo-Schleife aus
        self.assertEqual(b[-1], ("loadfile", "http://server:8888/kanal/index.m3u8", "replace"))

    def test_bootbild_frei(self):
        a = lade()
        d = tempfile.mkdtemp()
        aufrufe = []

        def fake(*befehl, **k):
            aufrufe.append(befehl)
            return (0, "")
        with ersetzt(lauf=fake, LAUF=d):
            a.anzeige.bootbild_frei()
        self.assertEqual(aufrufe, [("plymouth", "--ping"), ("plymouth", "quit", "--retain-splash")])
        self.assertTrue(os.path.exists(os.path.join(d, "bootbild-frei")))
        aufrufe.clear()
        with ersetzt(lauf=lambda *b, **k: (aufrufe.append(b), (1, ""))[1], LAUF=d):
            a.anzeige.bootbild_frei()                                  # ohne Plymouth: nichts weiter
        self.assertEqual(aufrufe, [("plymouth", "--ping")])

    def test_uebergabe_vor_mpv_und_cage(self):
        q = lies("player", "agent", "anzeige.py")
        mpv = q[q.index("    def starten(self, optionen):"):q.index("    def _fehlerausgabe(self, proc):")]
        self.assertLess(mpv.index("bootbild_frei()"), mpv.index("subprocess.Popen("))
        b = q[q.index("class Browser"):]
        b = b[b.index("    def starten(self, url, optionen, sprache):"):]
        self.assertLess(b.index("bootbild_frei()"), b.index("subprocess.Popen("))
        p = lies("player", "agent", "player.py")
        self.assertIn("if bootbild_laeuft():", p)
        self.assertIn('open(LAUF + "/agent-lebt", "w").close()', p)

    def test_agent_version(self):
        self.assertEqual(lade().VERSION, "2.9")


class Kompakt(unittest.TestCase):
    def test_startbildschirm_unveraendert_und_bootbild_weg(self):
        spec = importlib.util.spec_from_file_location("kompakt_bootbild", os.path.join(WURZEL, "kompakt", "kompakt.py"))
        K = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(K)

        class Sy:
            def lesen(self, n):
                return "Start-Pw-123" if n == "startpasswort" else None

        class Hs:
            an, ssid, pw, fehler = True, "SignageCast-ab12", "geheim-77", ""
        K.adressen = lambda: []
        bild = K.startbildschirm(Sy(), Hs())
        for teil in ("SignageCast-ab12", "geheim-77", "http://10.42.0.1", "Startpasswort / start password: Start-Pw-123", "tvadmin"):
            self.assertIn(teil, bild)
        K.adressen = lambda: ["192.0.2.9"]
        self.assertIn("https://192.0.2.9:19090", K.startbildschirm(Sy(), Hs()))
        aufrufe = []
        with mock.patch.object(K, "lauf", lambda *b, **k: aufrufe.append(b)), \
                mock.patch.object(K.shutil, "which", lambda n: "/usr/bin/" + n):
            K.konsole("a")
            K.konsole("b")
        self.assertEqual([a for a in aufrufe if a[0] == "plymouth"], [("plymouth", "quit")])    # einmal, vor dem Text


class Readme(unittest.TestCase):
    def test_logo_poliert_mit_standbild(self):
        for name in ("README.md", "README.de.md"):
            r = lies(name)
            kopf = r[:r.index("<strong>")]
            self.assertIn('<source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" '
                          'srcset="docs/logo/signagecast-wortmarke-poliert-dunkel.png">', kopf, name)
            self.assertIn('<source media="(prefers-reduced-motion: reduce)" srcset="docs/logo/signagecast-wortmarke-poliert-hell.png">', kopf, name)
            self.assertIn('<img src="docs/logo/signagecast-wortmarke-poliert-hell.png" alt="SignageCast"', kopf, name)
            # Standbild-Quellen vor den animierten: der Browser nimmt die erste passende
            self.assertLess(kopf.index("poliert-dunkel.png"), kopf.index("poliert-dunkel.webp"), name)
            self.assertLess(kopf.index("poliert-hell.png"), kopf.index("poliert-hell.webp"), name)


class TvSeite(unittest.TestCase):
    def test_ladebild(self):
        html = lies("www", "index.html")
        self.assertIn('<div id="laden" aria-hidden="true">', html)
        css = lies("www", "stil.css")
        self.assertIn('url("bilder/laden-logo.png")', css)
        self.assertRegex(css, r"prefers-reduced-motion: reduce\) \{ #laden-glanz::before \{ animation: none")
        js = lies("www", "seite.js")
        # weg beim ersten echten Bild: direkt nach Aufbau und Füllen der Fläche, zwei Bilder später
        self.assertRegex(js, r"if \(!d\.layout\.schwarz\) \{ hintergrund\(d\.layout\); fuellen\(\); \}\n    ladebildWeg\(\);")
        self.assertIn("requestAnimationFrame(() => requestAnimationFrame(() => l.remove()))", js)
        self.assertIn('if (VORSCHAU_LAYOUT || ENTWURF || VORSCHAU) { const l = document.getElementById("laden"); if (l) l.remove(); }', js)


if __name__ == "__main__":
    unittest.main()
