# Tests für SignageCast – System: Leistung, SBOM, Zu erledigen, Internet, Installation, Player-Images, Demo, Neuladen, Oberfläche ohne Inline-Styles (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import calendar, datetime, json, os, re, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # Test-Helfer dienst_ganz, oberflaeche (seit 0.72.2)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import einstellungen as E   # noqa: E402
import layouts as L         # noqa: E402
import meldung as M         # noqa: E402
import medien as MED        # noqa: E402
import quellen as Q         # noqa: E402
import sicherung as S       # noqa: E402
import streams as ST        # noqa: E402


class Leistung(unittest.TestCase):
    """Seit 0.29: Aufnahmegröße je Fernseher, Standard Full HD, Durchsagen per Long-Polling, Chromium ohne llvmpipe."""

    def test_aufnahme_und_standard(self):
        t = E.pruefen({})["fernseher"][0]
        self.assertEqual((t["aufloesung"], t["aufnahme"], t["bitrate_mbit"]), (1080, 1080, 8))
        self.assertEqual(E.pruefen({"fernseher": [{"id": "tv", "aufnahme": 720}]})["fernseher"][0]["aufnahme"], 720)
        with self.assertRaises(E.Fehler) as f:
            E.pruefen({"fernseher": [{"id": "tv", "aufnahme": 2160}]})
        self.assertEqual(f.exception.code, "e_aufnahme")
        self.assertIn("e_aufnahme", M.DE)

    def test_render_skript(self):
        basis = os.path.join(os.path.dirname(__file__), "..")
        sh = open(os.path.join(basis, "render", "tv-render.sh"), encoding="utf-8").read()
        for x in ('W=${AUFNAHME% *}', "--force-device-scale-factor=$FAKTOR", 'GPU=an', "--disable-background-networking"):
            self.assertIn(x, sh)
        py = __import__("dienst_ganz").quelltext()
        self.assertIn('f"AUFNAHME=\\"{aw} {ah}\\"\\n"', py)
        self.assertIn("ds_melden()", py[py.index("def alarm_beenden"):py.index("def alarm_fuer")])
        erw = open(os.path.join(basis, "render", "h264-fluessig", "inhalt.js"), encoding="utf-8").read()
        for x in ("MediaSource.isTypeSupported = ", "canPlayType = ", "av01"):
            self.assertIn(x, erw)                     # seit 0.29.1: VP9/AV1 gar nicht anbieten
        js = open(os.path.join(basis, "www", "seite.js"), encoding="utf-8").read()
        self.assertIn('"&stand="', js)
        self.assertNotIn("}, 2000);", js[js.index("durchsagenHolen") - 300:])


class Sbom(unittest.TestCase):
    """Seit 0.30: SBOM (CycloneDX) aus werkzeug/komponenten.json – muss zu THIRD_PARTY_NOTICES.md (bis 0.91 NOTICE.md) und den Installationsskripten passen."""
    BASIS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

    def lesen(self, *p):
        return open(os.path.join(self.BASIS, *p), encoding="utf-8").read()

    def test_komponenten_wie_notice_und_skripte(self):
        k = {x["id"]: x for x in json.loads(self.lesen("werkzeug", "komponenten.json"))["komponenten"]}
        notice = self.lesen("THIRD_PARTY_NOTICES.md")
        for x in k.values():
            self.assertIn(x["version"], notice, x["name"])
            for p in x["pfade"]:
                self.assertTrue(os.path.exists(os.path.join(self.BASIS, p)), p)
        mtx = k["mediamtx"]["version"]
        self.assertIn(f"MTX_VERSION={mtx}", self.lesen("installieren.sh"))
        self.assertIn(f"ARG MTX_VERSION={mtx}", self.lesen("Dockerfile"))
        self.assertIn(f'"{k["hlsjs"]["version"]}"', self.lesen("www", "hls", "hls.light.min.js"))
        self.assertIn(f'v={k["mdi"]["version"]}', self.lesen("www", "mdi", "css", "materialdesignicons.min.css"))

    def test_paket_sbom(self):
        sys.path.insert(0, os.path.join(self.BASIS, "werkzeug"))
        import sbom
        b = sbom.paket("9.9.9", None)
        self.assertEqual((b["bomFormat"], b["specVersion"]), ("CycloneDX", "1.5"))
        namen = {c["name"] for c in b["components"]}
        for n in ("MediaMTX", "hls.js", "chromium", "ffmpeg", "cockpit-ws"):
            self.assertIn(n, namen)
        self.assertTrue(all(c.get("hashes") for c in b["components"] if c["bom-ref"] in ("mdi", "qrcode", "hlsjs")))
        self.assertEqual(len({c["bom-ref"] for c in b["components"]}), len(b["components"]))
        self.assertEqual(sbom.paket("9.9.9", None)["serialNumber"], b["serialNumber"])        # wiederholbar

    def test_pi_sbom(self):
        sys.path.insert(0, os.path.join(self.BASIS, "werkzeug"))
        import sbom
        with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False) as f:
            f.write("mpv\t0.35.1-4\tarm64\t\nlibc6\t2.36-9+rpt2\tarm64\tglibc\nlibc6\t2.36-9+rpt2\tarm64\tglibc\n")
        b = sbom.pi("9.9.9", f.name, "raspios.img.xz")
        os.unlink(f.name)
        self.assertEqual([c["name"] for c in b["components"]], ["libc6", "mpv"])
        self.assertEqual(b["components"][0]["purl"], "pkg:deb/debian/libc6@2.36-9+rpt2?arch=arm64&distro=debian-13")

    def test_player_quelle_ignoriert_sbom(self):
        self.assertIn('not n.endswith(".cdx.json")', self.lesen("app", "player.py"))


class Todo035(unittest.TestCase):
    """Seit 0.35: Einträge von „Zu erledigen“ ausblenden – Tipp dauerhaft, Update je Version, Warnung bis das Problem weg war."""
    def setUp(self):
        import todo as TD
        self.TD, self.pfad = TD, os.path.join(tempfile.mkdtemp(), "todo.json")
        self.l = TD.Liste(self.pfad)

    def test_arten(self):
        art = self.TD.art
        for k, a in (("sicherung", "tipp"), ("benachrichtigung", "tipp"), ("software", "tipp"), ("update:v0.35.0", "update"),
                     ("update:0.35.1", "update"), ("ha", "warn"), ("wetter", "warn"), ("allgemein", "warn"), ("sicherung_fehler", "warn"),
                     ("bn_fehler", "warn"), ("player:0123abcd", "warn"), ("bildrate:tv", "warn"), ("doppelt:kueche2", "warn")):
            self.assertEqual(art(k), a, k)
        for k in ("passwort", "", None, 5, "player:xyz", "bildrate:TV", "update:neu", "ha ", "x" * 50, "../todo"):
            self.assertIsNone(art(k), k)                 # Startpasswort und Unbekanntes lassen sich nicht ausblenden
        self.assertFalse(self.l.ausblenden("passwort"))

    def test_tipp_bleibt_update_je_version(self):
        l = self.l
        self.assertTrue(l.ausblenden("sicherung") and l.ausblenden("update:v0.35.0"))
        for _ in range(3):
            l.pruefen(set(), "v0.35.0")
        self.assertEqual(l.liste(), ["sicherung", "update:v0.35.0"])
        l.pruefen(set(), "v0.36.0")                       # neue Version: Hinweis kommt wieder, Tipp bleibt weg
        self.assertEqual(l.liste(), ["sicherung"])
        self.assertEqual(self.TD.Liste(self.pfad).liste(), ["sicherung"])   # gespeichert
        self.assertTrue(l.einblenden("sicherung"))
        self.assertFalse(l.einblenden("sicherung"))
        self.assertEqual(l.liste(), [])

    def test_warnung_bis_problem_weg(self):
        l = self.l
        l.ausblenden("player:0123abcd")
        l.ausblenden("ha")
        for _ in range(5):                                # Problem besteht weiter: bleibt ausgeblendet
            l.pruefen({"player:0123abcd", "ha"}, None)
        self.assertEqual(l.liste(), ["ha", "player:0123abcd"])
        l.pruefen({"ha"}, None)                           # einmal weg: noch nicht (Aussetzer)
        l.pruefen({"ha", "player:0123abcd"}, None)        # wieder da: Zähler zurück
        l.pruefen({"ha"}, None)
        self.assertIn("player:0123abcd", l.liste())
        self.assertEqual(l.pruefen({"ha"}, None), ["player:0123abcd"])   # zweimal hintereinander weg: freigegeben
        self.assertEqual(l.liste(), ["ha"])

    def test_sicherung_und_kaputte_datei(self):
        self.l.ausblenden("software")
        roh = self.l.als_bytes()
        neu = self.TD.Liste(os.path.join(tempfile.mkdtemp(), "todo.json"))
        neu.einspielen(roh)
        self.assertEqual(neu.liste(), ["software"])
        neu.einspielen(b'{"aus": {"passwort": {"art": "tipp"}, "ha": {"art": "warn"}, "x": 1}}')
        self.assertEqual(neu.liste(), ["ha"])             # Unbekanntes aus Sicherungen wird verworfen
        neu.einspielen(b"kaputt")
        self.assertEqual(neu.liste(), ["ha"])
        open(self.pfad, "w").write("{kaputt")
        self.assertEqual(self.TD.Liste(self.pfad).liste(), [])

    def test_obergrenze(self):
        for i in range(self.TD.MAX):
            self.assertTrue(self.l.ausblenden(f"player:{i:08x}"))
        self.assertFalse(self.l.ausblenden("ha"))


class Netz038(unittest.TestCase):
    """Seit 0.38: Internet erreichbar? Zwei Fehlschläge in Folge = offline, ein Erfolg = wieder online."""

    def test_zustaende(self):
        import netz as NZ
        alt = NZ.NOCHMAL_S
        NZ.NOCHMAL_S = 0
        try:
            antworten = iter([False, True, False, False, True])
            w = NZ.Wache(pruefen=lambda timeout=5: next(antworten))
            self.assertTrue(w.einmal())                 # erst falsch, Wiederholung klappt -> online
            self.assertFalse(w.offline)
            self.assertFalse(w.einmal())                # zweimal falsch -> offline
            self.assertTrue(w.offline)
            self.assertIsNotNone(w.stand()["seit"])
            self.assertFalse(w.jetzt_online())          # offline: ohne Prüfung False
            self.assertTrue(w.einmal())                 # ein Erfolg genügt
            self.assertEqual(w.stand(), {"offline": False, "seit": None})
        finally:
            NZ.NOCHMAL_S = alt


class Installation062(unittest.TestCase):
    """Doku „What the installation changes“ muss zu installieren.sh passen (Pakete, Dienste)."""
    W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    lese = staticmethod(lambda *p: open(os.path.join(Installation062.W, *p), encoding="utf-8").read())

    def test_pakete_dokumentiert(self):
        sh, doku = self.lese("installieren.sh"), self.lese("docs", "INSTALL.md")
        m = re.search(r"^apt-get install [^\n]*?--no-install-recommends(.*?)>/dev/null", sh, re.S | re.M)
        pakete = [p for p in re.split(r"[\s\\]+", m.group(1)) if p and not p.startswith("fonts-")]
        self.assertGreater(len(pakete), 20)
        fehlt = [p for p in pakete if p not in doku]
        self.assertEqual(fehlt, [], "in docs/INSTALL.md nachtragen")

    def test_dienste_dokumentiert(self):
        doku = self.lese("docs", "INSTALL.md")
        for n in os.listdir(os.path.join(self.W, "render")):
            if n.endswith((".service", ".path")):
                self.assertIn(n.rsplit(".", 1)[0], doku, n)

    def test_kein_festes_startpasswort(self):
        sh, ct = self.lese("installieren.sh"), self.lese("proxmox", "ct.sh")
        self.assertNotIn("STARTPW=tvadmin", sh)
        self.assertNotIn("initial password tvadmin", ct)
        self.assertIn("/root/signagecast-startpasswort", sh)
        self.assertIn("signagecast-startpasswort.path", sh)
        self.assertIn("SC_PASSWORT_DATEI", ct)

    def test_deinstallation(self):
        d = self.lese("werkzeug", "deinstallieren.sh")
        for n in os.listdir(os.path.join(self.W, "render")):
            if n.endswith((".service", ".path")):
                self.assertIn(n, d, n)
        self.assertIn("--alles", d)
        self.assertIn("tar -czf", d)              # Sicherung vor dem Löschen
        for weg in ("Proxmox VE", "Docker / Podman", "QNAP", "Synology", "Windows (Docker Desktop)", "Windows (WSL)"):
            self.assertIn(weg, self.lese("docs", "INSTALL.md"))


class BasisVeraltet047(unittest.TestCase):
    """Seit 0.47: ein Grundimage, das älter ist als SignageCast, meldet sich unter „Zu erledigen“ und auf „Einrichten“."""

    def test_vergleich_und_hinweis(self):
        import copy
        from dienst_ganz import D   # setzt ersetzte Namen in allen Teilen des Datendienstes
        import player as PL
        import todo as TD
        alt = PL.basis_meta
        try:
            PL.basis_meta = lambda art="pi": {"version": "0.42.0", "groesse": 1, "erstellt": "2026-11-10"} if art == "pi" else None
            self.assertEqual(PL.basis_veraltet("0.46.0"), "0.42.0")
            self.assertEqual(PL.basis_veraltet("0.46.0", "pc"), None)          # kein PC-Image geladen
            for v in ("0.42.0", "0.41.9", "dev", "", "0.42"):
                self.assertIsNone(PL.basis_veraltet(v), v)
            self.assertEqual(PL.basis_veraltet("0.100.0"), "0.42.0")          # Zahlen, nicht Text vergleichen
            PL.basis_stand["pi"]["phase"] = "laedt"
            self.assertIsNone(PL.basis_veraltet("0.46.0"))                    # während des Ladens still
            PL.basis_stand["pi"]["phase"] = ""
            i = PL.basis_info("pi", "0.46.0")
            self.assertTrue(i["veraltet"])
            self.assertEqual(i["server"], "0.46.0")
            self.assertFalse(PL.basis_info("pi", "0.42.0")["veraltet"])
            v = D.VERSION
            D.VERSION = "0.47.0"
            try:
                w = [x for x in D.todo_warnungen(copy.deepcopy(E.STANDARD)) if x["key"].startswith("player_basis")]
            finally:
                D.VERSION = v
            self.assertEqual(w, [{"key": "player_basis:pi:0.47.0", "art": "pi", "alt": "0.42.0", "neu": "0.47.0"}])
            self.assertEqual(TD.art(w[0]["key"]), "warn")                      # ausblendbar, je SignageCast-Version
            for k in ("player_basis:pi", "player_basis:xx:0.47.0", "player_basis:pc:0.47"):
                self.assertIsNone(TD.art(k), k)
        finally:
            PL.basis_meta = alt


class Demo064(unittest.TestCase):
    """Seit 0.64: statische Live-Demo (werkzeug/demo_bauen.py) – baut aus dem aktuellen Code, ohne fremde Abrufe."""
    W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def lese(self, *p):
        with open(os.path.join(self.W, *p), encoding="utf-8") as f:
            return f.read()

    def test_bauen(self):
        sys.path.insert(0, os.path.join(self.W, "werkzeug"))
        import demo_bauen
        ziel = os.path.join(tempfile.mkdtemp(), "site")
        d = demo_bauen.bauen(ziel)
        self.assertEqual(d["reihenfolge"], ["wohnzimmer", "praxis", "imbiss", "hotel"])
        for v in d["reihenfolge"]:
            for s in ("de", "en"):
                x = d["vorlagen"][v][s]
                self.assertTrue(x["layout"]["elemente"], v)
                for e in x["layout"]["elemente"]:
                    if e["typ"] == "video":
                        self.assertEqual(e["optionen"]["herkunft"], "medien", v)      # nie YouTube
                    if e["typ"] in ("kamera", "webcam", "webseite", "apibild", "sender"):
                        self.fail(f"{v}: Baustein {e['typ']} braucht Netz oder Server")
                    if e["typ"] == "apiwert":
                        self.assertTrue(x["api"][e["id"]]["da"], e["id"])
                    if e["typ"] == "raeume":
                        for r in e["optionen"]["liste"]:
                            self.assertIn(r["entity"], x["werte"])
        seite = open(os.path.join(ziel, "tv", "index.html"), encoding="utf-8").read()
        self.assertLess(seite.index("demo-netz.js"), seite.index("qrcode.js"))
        self.assertIn("connect-src 'self'", seite)
        self.assertNotIn('href="/', seite)
        for f in ("index.html", "demo.js", "demo.css", ".nojekyll", "tv/demo-daten.json", "tv/seite.js", "tv/bilder/stile/natur-tag.jpg",
                  "logo/wortmarke.webp", "logo/wortmarke.png", "tv/bilder/laden-logo.png"):
            self.assertTrue(os.path.exists(os.path.join(ziel, f)), f)
        self.assertFalse(os.path.exists(os.path.join(ziel, "tv", "pult.html")))
        self.assertIn('<source media="(prefers-reduced-motion: reduce)" srcset="logo/wortmarke.png"><img class="logo" src="logo/wortmarke.webp"',
                      open(os.path.join(ziel, "index.html"), encoding="utf-8").read())     # seit 0.94: Logo animiert, sonst Standbild
        # keine fremden Adressen in dem, was der Browser lädt (Links zum Repo in der Hülle sind nur Verweise)
        for f in ("tv/index.html", "tv/demo-netz.js", "demo.js", "demo.css", "tv/stil.css"):
            text = open(os.path.join(ziel, f), encoding="utf-8").read()
            self.assertFalse(re.search(r"(src|href)=[\"']https?://|url\([\"']?https?://|@import", text), f)
        self.assertNotRegex(open(os.path.join(ziel, "index.html"), encoding="utf-8").read(), r"<(script|link|img)[^>]+(src|href)=\"https?://")

    def test_daten_wie_dienst(self):
        """Gegen Veralten: jedes Feld, das tv_daten() an die TV-Seite liefert, setzt auch demo-netz.js."""
        import ast
        baum = ast.parse(__import__("dienst_ganz").quelltext())
        f = next(n for n in baum.body if isinstance(n, ast.FunctionDef) and n.name == "tv_daten")
        ret = [n for n in ast.walk(f) if isinstance(n, ast.Return) and isinstance(n.value, ast.Call)][-1].value
        felder = {k.arg for k in ret.keywords if k.arg} | {"wetter", "vorhersage", "werte"}
        js = self.lese("demo", "demo-netz.js")
        fehlt = sorted(x for x in felder if not re.search(r"\b" + x + r"\b\s*[:,}]", js))
        self.assertEqual(fehlt, [], "neue Felder von tv_daten() in demo/demo-netz.js ergänzen")

    def test_echte_seite_unveraendert(self):
        self.assertNotIn("demo", self.lese("www", "index.html").lower())
        self.assertNotIn("demo-netz", self.lese("www", "seite.js"))


class NeuLaden0281(unittest.TestCase):
    """Seit 0.28.1: TV-Seite lädt nach einem Update neu; statische Dateien mit Cache-Control: no-cache."""

    def test_seite_vergleicht_version(self):
        basis = os.path.join(os.path.dirname(__file__), "..")
        js = open(os.path.join(basis, "www", "seite.js"), encoding="utf-8").read()
        self.assertIn("d.version !== seitenVersion", js)
        py = __import__("dienst_ganz").quelltext()
        self.assertIn("version=VERSION,", py[py.index("def tv_daten"):])
        self.assertIn('super().send_header("Cache-Control", "no-cache")', py)


class OhneInlineStyle0451(unittest.TestCase):
    """Cockpit (style-src 'self') blockiert style="…" im HTML – die Verwaltung nutzt Klassen bzw. element.style (seit 0.45.1)."""

    def test_kein_style_attribut_und_strenge_richtlinie(self):
        basis = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        ordner = os.path.join(basis, "cockpit", "signagecast")
        for n in sorted(os.listdir(ordner)):
            if n.endswith((".js", ".html")):
                with open(os.path.join(ordner, n), encoding="utf-8") as f:
                    for nr, z in enumerate(f, 1):
                        if not z.lstrip().startswith("//"):
                            self.assertNotRegex(z, r"""\sstyle=["'$]""", f"{n}:{nr}")
        import verwaltung
        self.assertNotIn("unsafe-inline", verwaltung.CSP)
        self.assertNotIn("style=", verwaltung.ANMELDUNG)


if __name__ == "__main__":
    unittest.main()
