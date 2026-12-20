# Tests für SignageCast – Geräte: Raspberry-Pi-Player, Direktmodus, Kopplung, PC-Player (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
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
from hilfen import secrets_pub   # noqa: E402


class Player023(unittest.TestCase):
    """Raspberry-Pi-Player: Image je Gerät, signierte Meldungen, WLAN-Schlüssel."""
    def setUp(self):
        import player as PL
        self.PL, d = PL, tempfile.mkdtemp()
        PL.DATEI, PL.ORDNER, PL.GRUND = os.path.join(d, "player.json"), os.path.join(d, "p"), os.path.join(d, "p", "basis")
        PL.daten.clear()
        PL.daten.update(PL._leer())

    def grundimage(self):
        """Kleines Image (8 MiB) mit Platzhalter wie aus player/bauen.sh."""
        import lzma
        PL, marke = self.PL, "SCPH-test"
        platz = b"".join((f"{marke}-{i:04d}".ljust(511) + "\n").encode() for i in range(32))
        img = bytearray(os.urandom(1 << 20)) + bytes(6 << 20) + bytearray(os.urandom(1 << 20))
        img[3 << 20:(3 << 20) + len(platz)] = platz
        os.makedirs(PL.GRUND)
        open(os.path.join(PL.GRUND, "x.img.xz"), "wb").write(lzma.compress(bytes(img)))
        json.dump({"art": "signagecast-player-image", "version": "0", "datei": "x.img.xz", "groesse": len(img),
                   "platzhalter": {"offset": 3 << 20, "laenge": 16384, "marke": marke}}, open(os.path.join(PL.GRUND, "meta.json"), "w"))
        return bytes(img)

    def test_image_je_geraet(self):
        import gzip
        PL, img = self.PL, self.grundimage()
        g = PL.neu({"name": "Wohnzimmer Süd", "tv": "tv", "modell": "pi3"}, {"tv"})
        k = PL.herunterladen_vorbereiten(g["id"], {"ssid": "Heim", "passwort": "geheim123", "speichern": False}, "http://192.168.1.20:8890")
        aus = []
        PL.image_schreiben(k, aus.append, "de", "Europe/Vienna")
        neu = gzip.decompress(b"".join(aus))
        self.assertEqual(len(neu), len(img))
        self.assertEqual(neu[:3 << 20], img[:3 << 20])
        self.assertEqual(neu[(3 << 20) + 16384:], img[(3 << 20) + 16384:])
        konf = json.loads(neu[3 << 20:(3 << 20) + 16384])
        self.assertEqual((konf["id"], konf["land"], konf["hostname"], konf["server"]), (g["id"], "AT", "sc-wohnzimmer-s-d", "http://192.168.1.20:8890"))
        self.assertEqual(konf["wlan"], [{"ssid": "Heim", "psk": PL.psk("Heim", "geheim123")}])
        self.assertNotIn("geheim123", neu[3 << 20:(3 << 20) + 16384].decode())
        self.assertEqual(PL.daten["wlan"], [])                       # nicht gespeichert
        with self.assertRaises(M.Meldung):                           # Link nur einmal
            PL.image_schreiben(k, aus.append, "de", "")

    def test_sammel_image(self):
        """Image für mehrere Pis (0.25): ohne Schlüssel, mit Kopplung – nur aus einem Grundimage ab 0.25."""
        import gzip
        PL, img = self.PL, self.grundimage()
        with self.assertRaises(M.Meldung) as f:                      # Grundimage zu alt: dessen Agent kann nicht koppeln
            PL.herunterladen_vorbereiten("", None, "http://192.168.1.20:8890")
        self.assertEqual(f.exception.code, "pi_basis_alt")
        m = json.load(open(os.path.join(PL.GRUND, "meta.json")))
        m["version"] = "0.25.0"
        json.dump(m, open(os.path.join(PL.GRUND, "meta.json"), "w"))
        k = PL.herunterladen_vorbereiten("", {"ssid": "Heim", "passwort": "geheim123"}, "http://192.168.1.20:8890")
        aus = []
        PL.image_schreiben(k, aus.append, "en", "Europe/Berlin")
        neu = gzip.decompress(b"".join(aus))
        konf = json.loads(neu[3 << 20:(3 << 20) + 16384])
        self.assertTrue(konf["kopplung"])
        self.assertNotIn("schluessel", konf)
        self.assertNotIn("id", konf)
        self.assertEqual((konf["server"], konf["hostname"], konf["sprache"]), ("http://192.168.1.20:8890", "sc-player", "en"))
        self.assertEqual(PL.daten["geraete"], [])                     # kein Gerät angelegt

    def test_psk_wie_wpa_supplicant(self):
        # wpa_passphrase "IEEE" "password" (Testvektor IEEE 802.11i)
        self.assertEqual(self.PL.psk("IEEE", "password"), "f42c6fc52df0ebef9ebb4b90b38a5f902e83fe1b135a70e23aed762e9710a12e")
        with self.assertRaises(M.Meldung):
            self.PL.psk("x", "kurz")

    def test_signatur_wie_agent(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        PL = self.PL
        g = PL.neu({"name": "Flur"}, set())
        gesendet = {}

        class Antwort:
            status, headers = 200, {}

            def __init__(self, inhalt, kopf):
                self.inhalt, self.headers = inhalt, kopf

            def read(self):
                return self.inhalt

            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass

        def urlopen(anf, timeout=0):
            kopf = dict(anf.header_items())
            kopf = {k.title(): v for k, v in kopf.items()}
            gesendet.update(kopf)
            gg, code, zeit = PL.pruefen(kopf, "/player/melden", anf.data)
            self.assertEqual(code, 200)
            inhalt = json.dumps(PL.melden(gg, json.loads(anf.data), "1.2.3.4", None, None)).encode()
            return Antwort(inhalt, {"X-Signatur": PL.signatur(gg, zeit, inhalt), "X-Server-Zeit": str(int(time.time()))})
        alt = agent.urllib.request.urlopen
        agent.urllib.request.urlopen = urlopen
        try:
            s = agent.Server({"id": g["id"], "schluessel": g["schluessel"], "server": "http://x:8890"})
            code, inhalt = s.anfrage("/player/melden", {"modell": "Raspberry Pi 4"})
            self.assertEqual(json.loads(inhalt)["name"], "Flur")
            self.assertTrue(PL.online(g["id"]))
            self.assertNotIn(g["schluessel"], json.dumps(gesendet))
            # fremde Antwort (falsche Signatur) wird abgelehnt
            agent.urllib.request.urlopen = lambda a, timeout=0: Antwort(b"{}", {"X-Signatur": "0" * 64})
            with self.assertRaises(PermissionError):
                s.anfrage("/player/melden", {})
        finally:
            agent.urllib.request.urlopen = alt
        self.assertEqual(PL.pruefen({"X-Geraet": g["id"], "X-Zeit": str(int(time.time())), "X-Signatur": "0" * 64}, "/player/melden", b"{}")[1], 403)
        self.assertEqual(PL.pruefen({"X-Geraet": g["id"], "X-Zeit": "1", "X-Signatur": ""}, "/player/melden", b"{}")[1], 401)
        PL.entfernen(g["id"])
        self.assertEqual(PL.pruefen({"X-Geraet": g["id"]}, "/player/melden", b"")[1], 410)

    def test_github_api_kopf(self):
        """Die GitHub-API lehnt Accept: application/octet-stream mit 415 ab (Fehler in 0.23.0)."""
        PL, kopf = self.PL, {}

        class A:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass

            def read(self, n=-1):
                return b"[]"

        def urlopen(anf, timeout=0):
            kopf[anf.full_url] = anf.get_header("Accept")
            return A()
        alt = PL.urllib.request.urlopen
        PL.urllib.request.urlopen = urlopen
        try:
            with self.assertRaises(M.Meldung):
                PL._quelle("0.23.0")
            PL._holen("https://github.com/x/releases/download/v1/a.img.xz")
        finally:
            PL.urllib.request.urlopen = alt
        self.assertEqual(list(kopf.values()), ["application/vnd.github+json", "application/octet-stream"])

    def test_felder_und_wlan_wechsel(self):
        PL = self.PL
        g = PL.neu({"name": "Empfang", "tv": "tv"}, {"tv"})
        with self.assertRaises(M.Meldung):
            PL.aendern(g["id"], {"tv": "gibtsnicht"}, {"tv"})
        PL.aendern(g["id"], {"drehung": 90, "lautstaerke": 250, "aufloesung": "1080", "drehung_x": 1}, {"tv"})
        self.assertEqual((g["drehung"], g["lautstaerke"], g["aufloesung"]), (90, 100, "1080"))
        PL.wlan_wechseln(g["id"], {"ssid": "Praxis", "passwort": "abcdefgh", "speichern": True})
        self.assertEqual(PL.daten["wlan"][0]["ssid"], "Praxis")
        a = PL.melden(g, {"wlan_rev": 0}, "", None, None)
        self.assertEqual((a["wlan"]["rev"], a["wlan"]["netze"][0]["ssid"]), (1, "Praxis"))
        a = PL.melden(g, {"wlan_rev": 1, "ergebnisse": [{"art": "wlan", "ok": True}]}, "", None, None)
        self.assertIsNone(a["wlan"])
        self.assertEqual(PL.ergebnisse[g["id"]][0]["art"], "wlan")
        self.assertAlmostEqual(PL.ergebnisse[g["id"]][0]["ts"], time.time(), delta=5)   # Zeitstempel für das Browserformat (0.23.2)
        self.assertNotIn("schluessel", json.dumps(PL.liste(lambda g: [])))
        self.assertNotIn(PL.daten["wlan"][0]["psk"], json.dumps(PL.liste(lambda g: [])))


class Direktmodus024(unittest.TestCase):
    """Direktmodus: Schlüssel für /anzeige, erlaubte Pfade, Modus je Modell."""
    def setUp(self):
        import player as PL
        self.PL, d = PL, tempfile.mkdtemp()
        PL.DATEI, PL.ORDNER, PL.GRUND = os.path.join(d, "player.json"), os.path.join(d, "p"), os.path.join(d, "p", "basis")
        PL.daten.clear()
        PL.daten.update(PL._leer())
        PL.stand.clear()

    def test_schluessel_wie_agent(self):
        import types
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        PL = self.PL
        g = PL.neu({"name": "Flur", "tv": "tv"}, {"tv"})
        k = {"id": g["id"], "schluessel": g["schluessel"], "server": "http://x:8890"}
        url = agent.Player.direkt_url(types.SimpleNamespace(server=agent.Server(k), k=k, offline=agent.Offline(None)))
        tok = PL.anzeige_schluessel(g)
        self.assertEqual(url, "http://x:8890/anzeige/" + tok)
        self.assertNotIn(g["schluessel"], url)
        self.assertIs(PL.geraet_fuer_anzeige(tok), g)
        self.assertIsNone(PL.geraet_fuer_anzeige("0" * 32))
        self.assertIsNone(PL.geraet_fuer_anzeige(tok + "x"))
        PL.entfernen(g["id"])
        self.assertIsNone(PL.geraet_fuer_anzeige(tok))           # entfernt: Zugang sofort ungültig

    def test_pfade(self):
        ok, PL = self.PL.anzeige_pfad_ok, self.PL
        for p in ("/", "/index.html", "/seite.js", "/daten.json", "/mdi/x.svg", "/hls/hls.light.min.js", "/medien/0123456789abcdef.mp4",
                  "/radio/tv/abcd", "/durchsage/gong.wav", "/kamera/camera.flur.jpg"):
            self.assertTrue(ok(p), p)
        for p in ("/api/einstellungen", "/api/player", "/../etc/passwd", "/a/../b", "//x", "/hlscam/cam_x/index.m3u8", "/a b"):
            self.assertFalse(ok(p), p)
        self.assertTrue(PL.ANZEIGE_MODI)

    def test_modus_je_modell(self):
        PL = self.PL
        g = PL.neu({"name": "A", "tv": "tv", "anzeige_modus": "direkt"}, {"tv"})
        self.assertEqual(PL.modus_fuer(g), "direkt")
        self.assertEqual(PL.modus_fuer(g, {"modell": "Raspberry Pi 3 Model B Rev 1.2"}), "stream")
        self.assertEqual(PL.modus_fuer(g, {"modell": "Raspberry Pi Zero 2 W Rev 1.0"}), "stream")
        start = PL.START
        try:
            PL.START = time.time() - 10                                             # Dienst eben neu gestartet
            a = PL.melden(g, {"modell": "Raspberry Pi 5 Model B Rev 1.0"}, "1.2.3.4", None, None)
            self.assertEqual(a["modus"], "direkt")
            self.assertLessEqual(a["direkt_abruf"], 11)                            # seit 0.69.3: kein falsches „nie“
            PL.START = time.time() - 600                                            # läuft länger, Seite ruft nie ab
            self.assertGreaterEqual(PL.melden(g, {}, "1.2.3.4", None, None)["direkt_abruf"], 600)
        finally:
            PL.START = start
        PL.direkt_abruf[g["id"]] = time.time() - 5
        self.assertLessEqual(PL.melden(g, {}, "1.2.3.4", None, None)["direkt_abruf"], 6)
        PL.aendern(g["id"], {"modell": "pi3", "anzeige_modus": "direkt"}, {"tv"})   # Pi 3: immer Stream
        self.assertEqual(g["anzeige_modus"], "stream")
        h = PL.neu({"name": "B"}, set())
        self.assertEqual(h["anzeige_modus"], "stream")                              # Standard bleibt der Stream
        alt = {k: v for k, v in h.items() if k != "anzeige_modus"}                   # Geräte von 0.23 ohne das Feld
        self.assertEqual(PL.modus_fuer(alt), "stream")
        self.assertNotIn("schluessel", json.dumps(PL.liste(lambda g: [])))

    def test_ohne_grafik_direkt(self):
        """Seit 0.69: Server ohne Grafik – neue Pi 4/5 im Direktmodus, Pi 3 bleibt Stream, Wahl und Bestand bleiben."""
        PL = self.PL
        alt = PL.neu({"name": "Bestand", "tv": "tv"}, {"tv"})
        PL.OHNE_GRAFIK = True
        try:
            self.assertEqual(PL.neu({"name": "A", "tv": "tv"}, {"tv"})["anzeige_modus"], "direkt")
            self.assertEqual(PL.neu({"name": "B", "tv": "tv", "modell": "pi3"}, {"tv"})["anzeige_modus"], "stream")
            self.assertEqual(PL.neu({"name": "C", "tv": "tv", "anzeige_modus": "stream"}, {"tv"})["anzeige_modus"], "stream")
            self.assertEqual(PL.neu({"name": "D", "tv": "tv", "modell": "pc"}, {"tv"})["anzeige_modus"], "direkt")
            self.assertEqual(alt["anzeige_modus"], "stream")                        # vorhandene Geräte bleiben
        finally:
            PL.OHNE_GRAFIK = False

    def test_ram_hinweis_direktmodus(self):
        """Seit 0.34: unter 2 GB nur ein Hinweis – der Direktmodus bleibt erlaubt. Agent liest MemTotal."""
        PL = self.PL
        for mb, knapp in ((420, True), (906, True), (1535, True), (1850, False), (3790, False), (None, False), ("viel", False), (True, False), (0, False)):
            self.assertEqual(PL.ram_knapp_direkt(mb), knapp, mb)
        g = PL.neu({"name": "A", "tv": "tv", "anzeige_modus": "direkt"}, {"tv"})
        a = PL.melden(g, {"modell": "Raspberry Pi 4 Model B Rev 1.5", "ram_mb": 906}, "1.2.3.4", None, None)
        self.assertEqual(a["modus"], "direkt")
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        alt = agent.lesen
        try:
            agent.lesen = lambda pfad, vorgabe="": "MemTotal:        1897892 kB\nMemFree:  100 kB\n" if pfad == "/proc/meminfo" else alt(pfad, vorgabe)
            self.assertEqual(agent.ram_mb(), 1853)
            agent.lesen = lambda pfad, vorgabe="": vorgabe
            self.assertIsNone(agent.ram_mb())
        finally:
            agent.lesen = alt

    def test_agent_umschalten_und_rueckfall(self):
        """Agent: Direktmodus startet den Browser statt mpv; drei Abstürze -> eine Stunde Stream; „Player neu“ setzt zurück."""
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()

        class Falsch:
            def __init__(self):
                self.an, self.gestartet, self.optionen, self.starts, self.url = False, 0, {}, 0, None

            def laeuft(self):
                return self.an

            def starten(self, url, *a, **k):
                self.an, self.gestartet, self.url = True, time.time(), url
                self.starts += 1
                return True

            def beenden(self):
                self.an, self.gestartet = False, 0

        alt_v, alt_m = agent.Browser.verfuegbar, agent.modell
        agent.Browser.verfuegbar, agent.modell = staticmethod(lambda: True), lambda: "Raspberry Pi 5 Model B Rev 1.0"
        try:
            p = agent.Player({"id": "abcd1234", "schluessel": "00" * 32, "server": "http://x:8890", "name": "T"})
            p.anzeige, p.browser = Falsch(), Falsch()
            p.anzeige.an = True
            p.kontakt, p.zustand = time.time(), "spielt"
            p.soll = {"modus": "direkt", "stream": {"port": 8888, "pfad": "tv"}, "direkt_abruf": 3}
            jetzt = time.time()
            self.assertTrue(p.direkt_gewuenscht(jetzt))
            p.direkt_schritt(jetzt)                         # mpv gibt den Bildschirm frei, Browser startet
            self.assertFalse(p.anzeige.an)
            self.assertTrue(p.browser.an and p.browser.url.startswith("http://x:8890/anzeige/"))
            p.direkt_schritt(jetzt)
            self.assertEqual(p.zustand, "direkt")
            for _ in range(3):                              # dreimal abgestürzt
                p.browser.an = False
                p.direkt_schritt(time.time())
                p.direkt_schritt(time.time())               # startet neu
            self.assertEqual(p.rueckfall, "abgestuerzt")
            self.assertFalse(p.direkt_gewuenscht(time.time()))   # eine Stunde Stream
            p.soll["befehle"] = [{"id": "1", "art": "player_neu"}]
            p.befehle()
            self.assertTrue(p.direkt_gewuenscht(time.time()))
            p.soll["befehle"] = []
            p.browser.starten(p.direkt_url())               # Seite lädt nicht: Server sieht 90 s keine Abrufe
            p.browser.gestartet -= 100
            p.soll["direkt_abruf"] = None
            p.direkt_schritt(time.time())
            self.assertFalse(p.browser.an)
            self.assertEqual(len(p.direkt_fehler), 1)
            p.soll["modus"] = "stream"
            self.assertFalse(p.direkt_gewuenscht(time.time()))
            p.soll["modus"] = "direkt"
            agent.modell = lambda: "Raspberry Pi 3 Model B Plus Rev 1.3"
            self.assertFalse(p.direkt_gewuenscht(time.time()))    # Pi 3: nie direkt
        finally:
            agent.Browser.verfuegbar, agent.modell = alt_v, alt_m


class Kopplung025(unittest.TestCase):
    """Image für mehrere Pis: DH-Kopplung per Code, Grenzen, Sammel-Image; iCal-Prüfung."""
    def setUp(self):
        import player as PL
        self.PL, d = PL, tempfile.mkdtemp()
        PL.DATEI, PL.ORDNER, PL.GRUND = os.path.join(d, "player.json"), os.path.join(d, "p"), os.path.join(d, "p", "basis")
        PL.daten.clear()
        PL.daten.update(PL._leer())
        PL.stand.clear()
        PL.kopplungen.clear()
        PL.koppel_zeiten.clear()
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        self.agent, self.ordner = agent, d

    def test_gruppe_wie_agent(self):
        self.assertEqual(self.PL.DH_P, self.agent.DH_P)
        self.assertEqual(self.PL.DH_P.bit_length(), 2048)
        self.assertEqual(pow(2, (self.PL.DH_P - 1) // 2, self.PL.DH_P), 1)

    def test_agent_koppelt_sich(self):
        """Agent und Server ganz durch: Code am Fernseher, Eingabe in der Verwaltung, signierte Antwort, Gerätedatei."""
        PL, agent = self.PL, self.agent
        import types

        class Netz:                                    # statt HTTP: direkt an die Server-Funktionen
            def __init__(self, k):
                self.k = k

            def basis(self):
                return "http://x:8890"

            def offen(self, pfad, d, zeit=20):
                if pfad == "/player/koppeln":
                    return 200, json.dumps(PL.koppel_anfrage(d, "192.0.2.7")).encode(), {}
                code, antwort, g = PL.koppel_status(d["kennung"])
                roh = json.dumps(antwort).encode()
                return code, roh, {"X-Signatur": PL.signatur(g, d["zeit"], roh)} if g else {}

        class Bild:
            def __init__(self):
                self.zeilen = []

            def zeigen(self, zeilen, qr=None, art="status"):
                self.zeilen = zeilen

        kdatei = os.path.join(self.ordner, "signagecast.json")
        k = json.loads(PL.konfig(None, [], "http://x:8890", "de", "Europe/Berlin"))
        self.assertNotIn("schluessel", k)
        self.assertTrue(k["kopplung"])
        alt = agent.KONFIG, agent.modell, agent.schreiben_sicher, agent.lauf
        agent.KONFIG, agent.modell = kdatei, lambda: "Raspberry Pi 4 Model B Rev 1.5"
        agent.schreiben_sicher = lambda pfad, inhalt: open(pfad, "w").write(inhalt)
        agent.lauf = lambda *a, **kw: (0, "")
        try:
            open(kdatei, "w").write(json.dumps(k))
            k2 = agent.konfig_laden()
            self.assertTrue(k2 and k2["kopplung"])
            p = types.SimpleNamespace(k=k2, t=agent.TEXTE["de"], server=Netz(k2), anzeige=Bild(), kopplung=None, koppel_pause=0,
                                      zustand="", zustand_text="", letzte_meldung=1)
            p.koppel_start = types.MethodType(agent.Player.koppel_start, p)
            jetzt = time.time()
            agent.Player.koppel_schritt(p, jetzt)
            code = p.kopplung["code"]
            self.assertEqual(p.anzeige.zeilen[0], f"Code: {code[:3]} {code[3:]}")
            self.assertEqual(len(PL.wartend()), 1)
            self.assertIn(code, json.dumps(PL.wartend()))   # seit 0.70: die Verwaltung zeigt den Code zum Vergleichen („Annehmen“)
            falsch = f"{(int(code) + 1) % 1_000_000:06d}"
            with self.assertRaises(M.Meldung) as f:
                PL.koppeln(falsch, {"name": "Flur", "tv": "tv"}, {"tv"})
            self.assertEqual(f.exception.code, "pi_code")
            agent.Player.koppel_schritt(p, jetzt + 6)          # noch nicht eingegeben
            self.assertFalse(p.k.get("schluessel"))
            g = PL.koppeln(code[:3] + " " + code[3:], {"name": "Flur", "tv": "tv"}, {"tv"})
            self.assertEqual(g["modell"], "pi45")
            self.assertEqual(PL.wartend(), [])
            agent.Player.koppel_schritt(p, jetzt + 12)
            self.assertEqual((p.k["id"], p.k["schluessel"], p.k["name"], p.k["hostname"]), (g["id"], g["schluessel"], "Flur", "sc-flur"))
            self.assertNotIn("kopplung", p.k)
            gespeichert = json.load(open(kdatei))
            self.assertEqual(gespeichert["schluessel"], g["schluessel"])
            self.assertIsNotNone(agent.konfig_laden())
            # gekoppelter Pi meldet sich ganz normal signiert
            kopf = {"X-Geraet": g["id"], "X-Zeit": str(int(time.time()))}
            kopf["X-Signatur"] = __import__("hmac").new(bytes.fromhex(p.k["schluessel"]), f"POST\n/player/melden\n{kopf['X-Zeit']}\n".encode() + b"{}", "sha256").hexdigest()
            self.assertEqual(PL.pruefen(kopf, "/player/melden", b"{}")[1], 200)
            with self.assertRaises(M.Meldung):                 # Code nur einmal verwendbar
                PL.koppeln(code, {"name": "Noch einer", "tv": "tv"}, {"tv"})
        finally:
            agent.KONFIG, agent.modell, agent.schreiben_sicher, agent.lauf = alt

    def test_falsche_signatur_wird_ignoriert(self):
        PL, agent = self.PL, self.agent
        import types
        a = 12345678901234567890
        a_pub = pow(2, a, PL.DH_P)
        r = PL.koppel_anfrage({"a": format(a_pub, "x"), "modell": "Raspberry Pi 3 Model B Rev 1.2"}, "192.0.2.8")
        code, schl = agent.dh_ableiten(a, int(r["b"], 16), a_pub, int(r["b"], 16))
        g = PL.koppeln(code, {"name": "Küche"}, set())
        self.assertEqual((g["schluessel"], g["modell"]), (schl, "pi3"))
        status, antwort, gg = PL.koppel_status(r["kennung"])
        self.assertEqual((status, antwort["id"]), (200, g["id"]))
        self.assertEqual(PL.koppel_status("unbekannt")[0], 404)

        class Netz:
            def basis(self):
                return "http://x:8890"

            def offen(self, pfad, d, zeit=20):
                return 200, json.dumps({"ok": True, "id": "deadbeef", "name": "Falle"}).encode(), {"X-Signatur": "0" * 64}

        p = types.SimpleNamespace(k={"kopplung": True, "server": "http://x:8890"}, t=agent.TEXTE["en"], server=Netz(),
                                  anzeige=types.SimpleNamespace(zeigen=lambda *a, **k: None), zustand="", zustand_text="", koppel_pause=0,
                                  kopplung={"kennung": "k", "code": "123456", "schluessel": "11" * 32, "bis": time.time() + 500, "gefragt": 0})
        alt = agent.modell
        agent.modell = lambda: "Pi"
        try:
            agent.Player.koppel_schritt(p, time.time())
        finally:
            agent.modell = alt
        self.assertNotIn("schluessel", p.k)                    # gefälschte Antwort: nichts übernommen

    def test_fernseher_browser_koppeln(self):
        """Seit 0.70: Fernseher-Browser (/samsung, /tv) – Code anfragen, warten, Annehmen mit Kennung + Code, Weiterleitung."""
        PL = self.PL
        ua = "Mozilla/5.0 (SMART-TV; LINUX; Tizen 6.0) AppleWebKit/537.36 (KHTML, like Gecko) 76.0.3809.146/6.0 TV Safari/537.36"
        r = PL.browser_anfrage(ua, "192.0.2.40", "tv")
        self.assertRegex(r["code"], r"^\d{6}$")
        self.assertEqual(PL.browser_status(r["kennung"])[0], 202)
        w = PL.wartend()
        self.assertEqual((w[0]["kennung"], w[0]["code"], w[0]["plattform"], w[0]["modell"]), (r["kennung"], r["code"], "samsung", "Samsung (Tizen)"))
        self.assertEqual(PL.koppel_status(r["kennung"])[0], 404)          # der Pi-Weg kennt Browser-Anfragen nicht
        falsch = f"{(int(r['code']) + 1) % 10**6:06d}"
        with self.assertRaises(M.Meldung):                                # Annehmen nur mit dem passenden Code
            PL.koppeln(falsch, {"name": "Theke", "tv": "tv"}, {"tv"}, kennung=r["kennung"])
        g = PL.koppeln(r["code"], {"name": "Theke", "tv": "tv"}, {"tv"}, kennung=r["kennung"])
        self.assertEqual((g["modell"], g["plattform"], g["geraet_typ"], g["anzeige_modus"]), (PL.BROWSER, "samsung", "Samsung (Tizen)", "direkt"))
        code, a = PL.browser_status(r["kennung"])
        self.assertEqual((code, a["pfad"]), (200, "/anzeige/" + PL.anzeige_schluessel(g)))
        self.assertEqual(PL.geraet_fuer_anzeige(a["pfad"][9:])["id"], g["id"])
        self.assertEqual(PL.wartend(), [])
        with self.assertRaises(M.Meldung):                                # schon angenommen
            PL.koppeln(r["code"], {"name": "Nochmal", "tv": "tv"}, {"tv"}, kennung=r["kennung"])
        # Eintippen geht weiter; LG über /tv bleibt „browser“
        r2 = PL.browser_anfrage("Mozilla/5.0 (Web0S; Linux/SmartTV) AppleWebKit/537.36", "192.0.2.41", "tv")
        self.assertEqual(PL.wartend()[0]["plattform"], "browser")
        g2 = PL.koppeln(r2["code"][:3] + " " + r2["code"][3:], {"name": "Flur", "tv": "tv"}, {"tv"})
        self.assertEqual((g2["plattform"], g2["geraet_typ"]), ("browser", "LG (webOS)"))
        # /samsung setzt die Plattform auch bei unbekanntem Browser; neue Anfrage derselben IP ersetzt die alte
        PL.browser_anfrage("irgendwas", "192.0.2.42", "samsung")
        r3 = PL.browser_anfrage("irgendwas", "192.0.2.42", "samsung")
        self.assertEqual([x["kennung"] for x in PL.wartend()], [r3["kennung"]])
        self.assertEqual(PL.wartend()[0]["plattform"], "samsung")
        PL.ablehnen(r3["kennung"])                                        # Ablehnen: Seite bekommt 404 und fragt neu
        self.assertEqual((PL.wartend(), PL.browser_status(r3["kennung"])[0]), ([], 404))
        with self.assertRaises(M.Meldung):
            PL.ablehnen(r3["kennung"])
        PL.koppel_zeiten[:] = [time.time()] * PL.KOPPEL_STUNDE          # gemeinsame Grenze mit den Pis
        with self.assertRaises(M.Meldung) as f:
            PL.browser_anfrage(ua, "192.0.2.43", "tv")
        self.assertEqual(f.exception.code, "pi_koppel_voll")

    def test_grenzen(self):
        PL = self.PL
        for x in ("", "zz", "1", format(PL.DH_P - 1, "x"), format(PL.DH_P, "x")):
            with self.assertRaises(M.Meldung):
                PL.koppel_anfrage({"a": x}, "192.0.2.1")
        ausserhalb = next(x for x in range(3, 200) if pow(x, (PL.DH_P - 1) // 2, PL.DH_P) != 1)
        with self.assertRaises(M.Meldung):                     # nicht aus der Untergruppe
            PL.koppel_anfrage({"a": format(ausserhalb, "x")}, "192.0.2.1")
        a_pub = format(pow(2, 99991, PL.DH_P), "x")
        PL.koppel_anfrage({"a": a_pub}, "192.0.2.1")
        PL.koppel_anfrage({"a": a_pub}, "192.0.2.1")           # derselbe Pi fragt neu: alte Anfrage ersetzt
        self.assertEqual(len(PL.wartend()), 1)
        for i in range(2, PL.KOPPEL_OFFEN + 1):
            PL.koppel_anfrage({"a": a_pub}, f"192.0.2.{i}")
        with self.assertRaises(M.Meldung) as f:
            PL.koppel_anfrage({"a": a_pub}, "192.0.2.250")
        self.assertEqual(f.exception.code, "pi_koppel_voll")
        for v in PL.kopplungen.values():                       # abgelaufen: Platz wird frei
            v["bis"] = 0
        PL.koppel_anfrage({"a": a_pub}, "192.0.2.250")
        PL.koppel_zeiten[:] = [time.time()] * PL.KOPPEL_STUNDE  # Grenze je Stunde
        with self.assertRaises(M.Meldung):
            PL.koppel_anfrage({"a": a_pub}, "192.0.2.251")
        self.assertEqual(PL.dateiname(None), "signagecast-player-kopplung.img.gz")
        k1 = json.loads(PL.konfig(None, [], "http://x:8890", "en", ""))
        k2 = json.loads(PL.konfig(None, [], "http://x:8890", "en", ""))
        self.assertEqual(k1["hotspot_pw"], k2["hotspot_pw"])     # ein Hotspot-Passwort für das Sammel-Image

    def test_ical_statt_html(self):
        with self.assertRaises(M.Meldung) as f:
            Q.zerlegen({"art": "ical"}, b"<!DOCTYPE html><html><title>Login</title></html>", "text/html; charset=utf-8")
        self.assertEqual(f.exception.code, "kein_ical")
        r = Q.zerlegen({"art": "ical"}, "\ufeffBEGIN:VCALENDAR\r\nX-WR-CALNAME:Test\r\nEND:VCALENDAR\r\n".encode(), "text/calendar")
        self.assertEqual(r["kalender"], "Test")


class PcPlayer036(unittest.TestCase):
    """Seit 0.36: PC-Player (eigenes Grundimage, ISO roh oder .img.gz, Kopplung mit Plattform) und Browser-Gerät (nur Link)."""
    def setUp(self):
        import player as PL
        self.PL, d = PL, tempfile.mkdtemp()
        PL.DATEI, PL.ORDNER = os.path.join(d, "player.json"), os.path.join(d, "p")
        PL.GRUND, PL.GRUND_PC = os.path.join(d, "p", "basis"), os.path.join(d, "p", "basis-pc")
        PL.daten.clear()
        PL.daten.update(PL._leer())
        PL.stand.clear()
        PL.direkt_abruf.clear()
        PL.kopplungen.clear()
        PL.koppel_zeiten.clear()

    def grundimage_pc(self):
        import lzma
        PL, marke = self.PL, "SCPH-pc"
        platz = b"".join((f"{marke}-{i:04d}".ljust(511) + "\n").encode() for i in range(32))
        img = bytearray(os.urandom(1 << 20)) + bytes(2 << 20)
        img[1 << 20:(1 << 20) + len(platz)] = platz
        os.makedirs(PL.GRUND_PC)
        open(os.path.join(PL.GRUND_PC, "x.iso.xz"), "wb").write(lzma.compress(bytes(img)))
        json.dump({"art": "signagecast-pc-image", "version": "0.36.0", "datei": "x.iso.xz", "groesse": len(img),
                   "platzhalter": {"offset": 1 << 20, "laenge": 16384, "marke": marke}}, open(os.path.join(PL.GRUND_PC, "meta.json"), "w"))
        return bytes(img)

    def test_pc_image_roh_und_gz(self):
        import gzip
        PL, img = self.PL, self.grundimage_pc()
        g = PL.neu({"name": "Empfang", "tv": "tv", "modell": "pc"}, {"tv"})
        self.assertEqual((g["modell"], g["anzeige_modus"]), ("pc", "direkt"))       # PC: Direktmodus als Standard
        with self.assertRaises(M.Meldung):                                          # kein Pi-Grundimage nötig, aber das PC-Image
            PL.herunterladen_vorbereiten("", None, "http://192.0.2.1:8890")          # (Sammel-Image ohne Art = Pi: fehlt)
        k = PL.herunterladen_vorbereiten(g["id"], None, "http://192.0.2.1:8890", form="iso")
        self.assertEqual(PL.dateiname_fuer(k), "signagecast-pc-empfang.iso")
        aus = []
        PL.image_schreiben(k, aus.append, "de", "Europe/Berlin")
        roh = b"".join(aus)                                                         # ungepackt, gleiche Länge
        self.assertEqual(len(roh), len(img))
        self.assertEqual(roh[:1 << 20], img[:1 << 20])
        self.assertEqual(json.loads(roh[1 << 20:(1 << 20) + 16384])["id"], g["id"])
        k = PL.herunterladen_vorbereiten("", None, "http://192.0.2.1:8890", art="pc")
        self.assertEqual(PL.dateiname_fuer(k), "signagecast-pc-kopplung.img.gz")
        aus = []
        PL.image_schreiben(k, aus.append, "de", "Europe/Berlin")
        self.assertTrue(json.loads(gzip.decompress(b"".join(aus))[1 << 20:(1 << 20) + 16384])["kopplung"])
        p = PL.neu({"name": "Pi", "tv": "tv"}, {"tv"})                              # Pi bleibt Pi: ohne Pi-Grundimage kein Download
        with self.assertRaises(M.Meldung):
            PL.herunterladen_vorbereiten(p["id"], None, "http://192.0.2.1:8890", form="iso")

    def test_pc_kein_systemupdate(self):
        PL = self.PL
        g = PL.neu({"name": "PC", "tv": "tv", "modell": "pc"}, {"tv"})
        PL.stand[g["id"]] = {"zeit": time.time(), "bericht": {"letztes_update": None}}
        import unittest.mock as um
        with um.patch("time.localtime", return_value=time.struct_time((2026, 11, 8, 3, 10, 0, 6, 312, 0))):
            PL.wochenpflege()
        self.assertEqual(PL.befehle.get(g["id"], []), [])

    def test_koppeln_als_pc(self):
        PL = self.PL
        a = secrets_pub()
        d = PL.koppel_anfrage({"a": format(a, "x"), "modell": "PC LENOVO ThinkCentre M720q", "plattform": "pc"}, "192.0.2.9")
        code = PL.kopplungen[d["kennung"]]["code"]
        g = PL.koppeln(code, {"name": "Empfang", "tv": "tv"}, {"tv"})
        self.assertEqual(g["modell"], "pc")

    def test_browser_geraet(self):
        PL = self.PL
        g = PL.neu({"name": "Smart-TV", "tv": "tv", "modell": "browser", "anzeige_modus": "stream"}, {"tv"})
        self.assertEqual((g["modell"], g["anzeige_modus"], PL.modus_fuer(g)), ("browser", "direkt", "direkt"))
        PL.aendern(g["id"], {"modell": "pi45"}, {"tv"})                             # bleibt ein Browser-Gerät
        self.assertEqual(g["modell"], "browser")
        p = PL.neu({"name": "Pi", "tv": "tv"}, {"tv"})
        PL.aendern(p["id"], {"modell": "browser"}, {"tv"})                          # und ein Pi wird keines
        self.assertEqual(p["modell"], "pi45")
        self.assertFalse(PL.online(g["id"]) or PL.gesehen(g["id"]))
        PL.direkt_abruf[g["id"]] = time.time()                                      # die Seite hat Daten geholt
        self.assertTrue(PL.online(g["id"]) and PL.gesehen(g["id"]))
        eintrag = next(x for x in PL.liste(lambda g: []) if x["id"] == g["id"])
        alt = PL.anzeige_schluessel(g)
        self.assertEqual(eintrag["link_pfad"], "/anzeige/" + alt)
        self.assertNotIn("schluessel", eintrag)
        self.assertIsNone(next(x for x in PL.liste(lambda g: []) if x["id"] == p["id"])["link_pfad"])
        with self.assertRaises(M.Meldung):
            PL.befehl(g["id"], "bild")
        with self.assertRaises(M.Meldung):
            PL.herunterladen_vorbereiten(g["id"], None, "http://192.0.2.1:8890")
        PL.link_neu(g["id"])                                                        # alter Link sofort ungültig
        self.assertIsNone(PL.geraet_fuer_anzeige(alt))
        self.assertIs(PL.geraet_fuer_anzeige(PL.anzeige_schluessel(g)), g)
        self.assertFalse(PL.online(g["id"]))
        with self.assertRaises(M.Meldung):
            PL.link_neu(p["id"])                                                    # nur für Browser-Geräte

    def test_agent_pc_erkennung(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        alt = agent.PC, agent.lesen, agent.glob_liste
        werte = {"/sys/class/dmi/id/sys_vendor": "LENOVO", "/sys/class/dmi/id/product_version": "ThinkCentre M720q",
                 "/sys/class/dmi/id/product_name": "10T7S0A600", "/sys/class/hwmon/hwmon1/name": "coretemp",
                 "/sys/class/hwmon/hwmon1/temp1_input": "45000", "/proc/cmdline": "boot=live quiet"}
        try:
            agent.PC, agent.lesen = True, lambda p, e="": werte.get(p, e)
            agent.glob_liste = lambda m: {"/sys/class/hwmon/hwmon*": ["/sys/class/hwmon/hwmon0", "/sys/class/hwmon/hwmon1"],
                                          "/sys/class/drm/card*-*/status": ["/sys/class/drm/card1-eDP-1/status", "/sys/class/drm/card1-DP-2/status",
                                                                            "/sys/class/drm/card1-Writeback-1/status"]}.get(m, [])
            self.assertEqual(agent.modell(), "PC LENOVO ThinkCentre M720q 10T7S0A600")
            self.assertEqual(agent.temperatur(), 45.0)
            self.assertTrue(agent.schreibschutz_aktiv())
            self.assertFalse(agent.schreibschutz_setzen(False))
            self.assertEqual(agent.ausgaenge(), ["/sys/class/drm/card1-DP-2/status", "/sys/class/drm/card1-eDP-1/status"])
        finally:
            agent.PC, agent.lesen, agent.glob_liste = alt


if __name__ == "__main__":
    unittest.main()
