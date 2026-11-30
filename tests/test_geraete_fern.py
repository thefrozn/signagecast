# Tests für SignageCast – Geräte: Fernwartung, Samsung-Fernsteuerung, HDMI am Server, Offline-Kopie (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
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
from hilfen import BASIS_TEST, lies   # noqa: E402


class Fernwartung033(unittest.TestCase):
    """Terminal zum Pi: Verschlüsselung wie im Agent, nur mit Erlaubnis des Pi, Schutz vor Wiedereinspielen, Zeitgrenzen."""
    def setUp(self):
        import fernwartung as FW
        self.FW = FW
        self.g = {"id": "abcd1234", "name": "Test-Pi", "schluessel": "11" * 32}
        FW.sitzungen.clear()

    def agent(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        return agent

    def test_verschluesselung_wie_agent(self):
        A, FW = self.agent(), self.FW
        k = FW.schluessel(self.g)
        self.assertEqual(k, A.fw_schluessel(self.g))
        for roh in (b"", b"ls -la\r", os.urandom(70000)):
            text = FW.verschluesseln(k, roh)
            self.assertEqual(A.fw_entschluesseln(k, text), roh)
            self.assertEqual(FW.entschluesseln(k, A.fw_verschluesseln(k, roh)), roh)
            if roh:
                self.assertNotIn(roh[:6], __import__("base64").b64decode(text))
        self.assertNotEqual(FW.verschluesseln(k, b"gleich"), FW.verschluesseln(k, b"gleich"))   # neue Nonce je Nachricht

    def test_nur_mit_erlaubnis_des_pi(self):
        with self.assertRaises(ValueError):
            self.FW.starten(self.g, False, 80, 24, "x")
        self.assertIsNone(self.FW.fuer_meldung(self.g))

    def test_ablauf_und_wiedereinspielen(self):
        FW, g = self.FW, self.g
        k = FW.schluessel(g)
        sid = FW.starten(g, True, 100, 30, "tester")
        t = FW.fuer_meldung(g)
        self.assertEqual((t["sid"], t["spalten"], t["zeilen"]), (sid, 100, 30))
        self.assertTrue(FW.pi_ein(g, {"sid": sid, "n": 1}, warten=0.05)["offen"])
        self.assertEqual(FW.zustand(g["id"])["zustand"], "offen")
        self.assertTrue(FW.eingabe(g["id"], sid, "ls\r"))
        d = FW.pi_ein(g, {"sid": sid, "n": 2, "groesse_rev": 1}, warten=0.05)
        self.assertEqual(FW.entschluesseln(k, d["daten"]), b"ls\r")
        self.assertFalse(FW.pi_ein(g, {"sid": sid, "n": 2}, warten=0.05)["offen"])      # mitgeschnittene Anfrage
        self.assertFalse(FW.pi_ein(g, {"sid": "0" * 32, "n": 9}, warten=0.05)["offen"])  # fremde Sitzung
        self.assertTrue(FW.pi_aus(g, {"sid": sid, "n": 1, "daten": FW.verschluesseln(k, b"datei.txt\r\n")})["offen"])
        self.assertFalse(FW.pi_aus(g, {"sid": sid, "n": 1, "daten": FW.verschluesseln(k, b"nochmal")})["offen"])
        a = FW.ausgabe(g["id"], sid, 0, warten=0)
        self.assertEqual(__import__("base64").b64decode(a["daten"]), b"datei.txt\r\n")
        self.assertEqual(FW.ausgabe(g["id"], sid, a["ab"], warten=0)["daten"], "")
        self.assertTrue(FW.eingabe(g["id"], sid, "", 120, 40))
        d = FW.pi_ein(g, {"sid": sid, "n": 3, "groesse_rev": 1}, warten=0.05)
        self.assertEqual((d["spalten"], d["zeilen"], d["groesse_rev"]), (120, 40, 2))
        FW.pi_aus(g, {"sid": sid, "n": 2, "daten": FW.verschluesseln(k, b""), "ende": "beendet"})
        self.assertEqual(FW.ausgabe(g["id"], sid, a["ab"], warten=0)["zustand"], "zu")
        p = FW.protokoll(g["id"])[0]
        self.assertEqual((p["wer"], p["grund"], p["name"]), ("tester", "pi_beendet", "Test-Pi"))
        self.assertNotIn("datei.txt", open(FW.PROTOKOLL).read())                         # keine Inhalte im Protokoll
        self.assertIsNone(FW.zustand(g["id"]))

    def test_zeitgrenzen(self):
        FW, g = self.FW, self.g
        for feld, grund in (("eingabe_zeit", "leerlauf"), ("start", "zeitgrenze"), ("verwaltung_zeit", "verwaltung_weg")):
            sid = FW.starten(g, True, 80, 24, "x")
            FW.pi_ein(g, {"sid": sid, "n": 1}, warten=0.01)
            FW.sitzungen[g["id"]][feld] -= 4000
            self.assertIsNone(FW.zustand(g["id"]))
            self.assertEqual(FW.protokoll(g["id"])[0]["grund"], grund)
        sid = FW.starten(g, True, 80, 24, "x")
        FW.sitzungen[g["id"]]["start"] -= 50                                                    # Pi meldet sich nicht
        self.assertIsNone(FW.fuer_meldung(g))
        self.assertEqual(FW.protokoll(g["id"])[0]["grund"], "pi_antwortet_nicht")

    def test_image_nur_auf_wunsch(self):
        import player as PL
        g = {"id": "abcd1234", "schluessel": "11" * 32, "name": "x", "hotspot_pw": "y" * 10, "schreibschutz": True,
             "lautstaerke": 100, "drehung": 0, "hwdec": "auto", "aufloesung": "auto"}
        ohne = json.loads(PL.konfig(g, [], "http://10.0.0.1:8890", "de", ""))
        mit = json.loads(PL.konfig(g, [], "http://10.0.0.1:8890", "de", "", True))
        self.assertNotIn("fernwartung", ohne)
        self.assertTrue(mit["fernwartung"])


class SamsungFernsteuerung071(unittest.TestCase):
    """Seit 0.71: Samsung-Fernseher übers Netzwerk – gegen einen nachgebauten Fernseher (HTTP-Info + WebSocket)."""
    def setUp(self):
        import samsungtv as STV
        import http.server
        import socket
        import threading
        self.STV, self.empfangen, self.anfragen = STV, [], []
        test = self

        class Info(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def antworten(self, code, obj):
                roh = json.dumps(obj).encode()
                self.send_response(code); self.send_header("Content-Length", str(len(roh))); self.end_headers(); self.wfile.write(roh)

            def app(self):
                test.apps.append((self.command, self.path.rsplit("/", 1)[1]))
                if not self.path.endswith("/3202010022079"):
                    return self.antworten(404, {"code": 404})
                if self.command == "POST":
                    test.laeuft = True
                elif self.command == "DELETE":
                    test.laeuft = False
                self.antworten(200, {"id": "3202010022079", "running": test.laeuft} if self.command == "GET" else True)

            def do_GET(self):
                if "/applications/" in self.path:
                    return self.app()
                self.antworten(200, {"device": {"modelName": "UE55TEST", "name": "Wohnzimmer", "PowerState": test.zustand,
                                                "wifiMac": "64:07:F6:89:59:16", "TokenAuthSupport": "true"}})

            do_POST = do_DELETE = app
        self.zustand, self.apps, self.laeuft = "on", [], True
        self.http = http.server.HTTPServer(("127.0.0.1", 0), Info)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.ws = socket.socket(); self.ws.bind(("127.0.0.1", 0)); self.ws.listen(5)
        self.antwort = "ms.channel.connect"
        threading.Thread(target=self.ws_schleife, daemon=True).start()
        self.alt = (STV.PORT_INFO, STV.PORT_WS, STV.TLS)
        STV.PORT_INFO, STV.PORT_WS, STV.TLS = self.http.server_port, self.ws.getsockname()[1], False

    def tearDown(self):
        self.STV.PORT_INFO, self.STV.PORT_WS, self.STV.TLS = self.alt
        self.http.shutdown(); self.ws.close()

    def ws_schleife(self):
        import base64, hashlib, socket, struct
        while True:
            try:
                c, _ = self.ws.accept()
            except OSError:
                return
            kopf = b""
            while b"\r\n\r\n" not in kopf:
                kopf += c.recv(4096)
            self.anfragen.append(kopf.split(b"\r\n")[0].decode())
            k = [z.split(b": ")[1] for z in kopf.split(b"\r\n") if z.lower().startswith(b"sec-websocket-key")][0]
            acc = base64.b64encode(hashlib.sha1(k + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
            c.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + acc + b"\r\n\r\n")
            t = json.dumps({"event": self.antwort, "data": {"token": "12345678", "id": "x"}}).encode()
            c.sendall(bytes([0x81, len(t)]) + t)
            try:
                c.settimeout(2)
                b = c.recv(2)
                n = b[1] & 0x7F
                if n == 126:
                    n = struct.unpack(">H", c.recv(2))[0]
                m = c.recv(4)
                d = b""
                while len(d) < n:
                    d += c.recv(n - len(d))
                self.empfangen.append(json.loads(bytes(x ^ m[i % 4] for i, x in enumerate(d))))
            except (OSError, IndexError, ValueError):
                pass
            c.close()

    def letzte(self, n):
        """Wartet, bis der nachgebaute Fernseher n Nachrichten verarbeitet hat (eigener Thread)."""
        ende = time.time() + 3
        while len(self.empfangen) < n and time.time() < ende:
            time.sleep(0.02)
        return self.empfangen[-1]

    def test_info_koppeln_tasten_browser_wol(self):
        STV = self.STV
        i = STV.info("127.0.0.1")
        self.assertEqual((i["modell"], i["an"], i["mac"], i["token_noetig"]), ("UE55TEST", True, "64:07:F6:89:59:16", True))
        self.zustand = "standby"
        self.assertFalse(STV.info("127.0.0.1")["an"])
        self.assertIsNone(STV.info("127.0.0.2"))                        # nichts erreichbar
        self.assertIsNone(STV.info("kein ip; rm -rf"))
        self.assertEqual(STV.koppeln("127.0.0.1", zeit=3), "12345678")
        self.assertIn("name=U2lnbmFnZUNhc3Q=", self.anfragen[-1])     # Base64 von „SignageCast“
        STV.taste("127.0.0.1", "12345678", "lauter")
        self.assertIn("token=12345678", self.anfragen[-1])
        self.assertEqual(self.letzte(1)["params"]["DataOfCmd"], "KEY_VOLUP")
        self.assertEqual(STV.browser("127.0.0.1"), "3202010022079")        # läuft schon: beenden, dann starten (neu laden)
        self.assertEqual(self.apps, [("GET", "3202010022079"), ("DELETE", "3202010022079"), ("POST", "3202010022079")])
        self.laeuft, self.apps[:] = False, []
        STV.browser("127.0.0.1")
        self.assertEqual(self.apps, [("GET", "3202010022079"), ("POST", "3202010022079")])
        with self.assertRaises(STV.Fehler):
            STV.browser("127.0.0.2")
        with self.assertRaises(STV.Fehler):
            STV.taste("127.0.0.1", "1", "KEY_POWER")                   # nur bekannte Aktionen
        self.antwort = "ms.channel.unauthorized"
        with self.assertRaises(STV.Fehler) as f:
            STV.koppeln("127.0.0.1", zeit=3)
        self.assertEqual(str(f.exception), "abgelehnt")
        with self.assertRaises(STV.Fehler):
            STV.wecken("kaputt")
        gesendet = []

        class Sock:                                                    # Magic Packet prüfen, ohne zu senden
            def __init__(self, *a):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass

            def setsockopt(self, *a):
                pass

            def sendto(self, d, ziel):
                gesendet.append((d, ziel))
        alt = STV.socket.socket
        STV.socket.socket = Sock
        try:
            STV.wecken("64:07:f6:89:59:16")
        finally:
            STV.socket.socket = alt
        self.assertEqual(len(gesendet), 3)
        self.assertEqual(gesendet[0][0], b"\xff" * 6 + bytes.fromhex("6407f6895916") * 16)
        self.assertEqual(gesendet[0][1], ("255.255.255.255", 9))
        gesendet[:] = []
        STV.socket.socket = Sock
        try:
            STV.wecken("64:07:f6:89:59:16", "192.168.1.57")
        finally:
            STV.socket.socket = alt
        self.assertEqual({z for _, z in gesendet}, {("255.255.255.255", 9), ("192.168.1.255", 9), ("192.168.1.57", 9)})

    def test_geraet_fernsteuerung_und_autostart(self):
        import player as PL
        d = tempfile.mkdtemp()
        PL.DATEI, PL.ORDNER = os.path.join(d, "player.json"), os.path.join(d, "p")
        PL.daten.clear(); PL.daten.update(PL._leer()); PL.kopplungen.clear(); PL.koppel_zeiten.clear()
        PL.direkt_abruf.clear(); PL.fs_stand.clear()
        r = PL.browser_anfrage("Mozilla/5.0 (SMART-TV; Tizen 6.0)", "127.0.0.1", "samsung")
        g = PL.koppeln(r["code"], {"name": "Theke", "tv": "tv"}, {"tv"}, kennung=r["kennung"])
        self.assertEqual(g["tv_ip"], "127.0.0.1")
        liste = PL.liste(lambda g: [])
        self.assertFalse(liste[0]["fs"]["gekoppelt"])
        with self.assertRaises(M.Meldung) as f:                         # erst koppeln
            PL.fernsteuerung(g["id"], "lauter", "http://x/samsung")
        self.assertEqual(f.exception.code, "fs_nicht_gekoppelt")
        PL.fernsteuerung(g["id"], "koppeln", "http://x/samsung")
        self.assertEqual((g["fs_token"], g["fs_mac"]), ("12345678", "64:07:F6:89:59:16"))
        liste = PL.liste(lambda g: [])
        self.assertNotIn("fs_token", liste[0])                         # Token nie in der Verwaltung
        self.assertNotIn("12345678", json.dumps(liste))
        self.assertTrue(liste[0]["fs"]["gekoppelt"] and liste[0]["fs"]["wol"])
        PL.fernsteuerung(g["id"], "stumm", "http://x/samsung")
        self.assertEqual(self.letzte(1)["params"]["DataOfCmd"], "KEY_MUTE")
        self.apps[:] = []
        PL.fernsteuerung(g["id"], "oeffnen", "http://x/samsung")       # Browser neu starten (Startseite)
        self.assertIn(("POST", "3202010022079"), self.apps)
        # Autostart: aus → nichts; an + Seite ruft nichts ab → öffnen; danach 3 min Ruhe; Seite aktiv → nichts
        self.assertEqual(PL.fs_pruefen("http://192.0.2.5:8890/samsung"), [])
        PL.fernsteuerung(g["id"], "auto", "", True)
        self.apps[:] = []
        self.assertEqual(PL.fs_pruefen("http://192.0.2.5:8890/samsung"), ["Theke"])
        self.assertIn(("POST", "3202010022079"), self.apps)
        self.assertEqual(PL.fs_pruefen("http://192.0.2.5:8890/samsung"), [])
        PL.fs_stand[g["id"]]["auto_zeit"] = 0
        PL.direkt_abruf[g["id"]] = time.time()
        self.assertEqual(PL.fs_pruefen("http://192.0.2.5:8890/samsung"), [])
        self.zustand = "standby"
        PL.direkt_abruf.clear()
        self.assertEqual(PL.fs_pruefen("http://192.0.2.5:8890/samsung"), [])  # Fernseher aus: nicht öffnen
        self.assertFalse(PL.liste(lambda g: [])[0]["fs"]["an"])
        PL.browser_ip(g, "192.0.2.9")                                   # neue IP (DHCP) wird übernommen
        self.assertEqual(g["tv_ip"], "192.0.2.9")
        PL.browser_ip(g, "nicht; gültig")
        self.assertEqual(g["tv_ip"], "192.0.2.9")


class Hdmi052(unittest.TestCase):
    """Installations-ISO und Bild per HDMI auf dem Server selbst (seit 0.52)."""
    def setUp(self):
        import player as PL
        self.PL, d = PL, tempfile.mkdtemp()
        self.alt = (PL.DATEI, PL.ORDNER, PL.HDMI_MARKE, PL.HDMI_DATEI, PL.HDMI_START)
        PL.DATEI, PL.ORDNER = os.path.join(d, "player.json"), os.path.join(d, "p")
        PL.HDMI_MARKE, PL.HDMI_DATEI, PL.HDMI_START = os.path.join(d, "hdmi"), os.path.join(d, "hdmi.json"), os.path.join(d, "hdmi-start")
        PL.daten.clear()
        PL.daten.update(PL._leer())

    def tearDown(self):
        PL = self.PL
        PL.DATEI, PL.ORDNER, PL.HDMI_MARKE, PL.HDMI_DATEI, PL.HDMI_START = self.alt
        PL.daten.clear()
        PL.daten.update(PL._leer())

    def test_nur_mit_marke_und_nur_eins(self):
        PL = self.PL
        with self.assertRaises(PL.Fehler):            # Container/ohne SC_HDMI: keine Marke
            PL.neu({"name": "HDMI", "tv": "tv", "modell": "browser", "hdmi": True}, {"tv"})
        open(PL.HDMI_MARKE, "w").close()
        with self.assertRaises(PL.Fehler):            # nur als Browser-Gerät (kein Agent)
            PL.neu({"name": "HDMI", "tv": "tv", "modell": "pc", "hdmi": True}, {"tv"})
        g = PL.neu({"name": "HDMI", "tv": "tv", "modell": "browser", "hdmi": True}, {"tv"})
        self.assertTrue(g["hdmi"])
        self.assertEqual(json.load(open(PL.HDMI_DATEI)), {"pfad": "/anzeige/" + PL.anzeige_schluessel(g)})
        with self.assertRaises(PL.Fehler):
            PL.neu({"name": "Noch eins", "tv": "tv", "modell": "browser", "hdmi": True}, {"tv"})
        PL.link_neu(g["id"])                          # neuer Link: der Kiosk bekommt ihn sofort
        self.assertEqual(json.load(open(PL.HDMI_DATEI))["pfad"], "/anzeige/" + PL.anzeige_schluessel(PL.geraet(g["id"])))
        PL.entfernen(g["id"])                         # Entfernen schaltet das Bild aus
        self.assertEqual(json.load(open(PL.HDMI_DATEI)), {})

    def test_erststart_nach_iso(self):
        PL = self.PL
        open(PL.HDMI_START, "w").close()
        PL.hdmi_erststart(["tv", "b"], "Dieser Rechner (HDMI)")
        self.assertFalse(os.path.exists(PL.HDMI_START))      # ohne Marke: nichts anlegen, Merker trotzdem weg
        self.assertIsNone(PL.hdmi_geraet())
        open(PL.HDMI_MARKE, "w").close()
        open(PL.HDMI_START, "w").close()
        PL.hdmi_erststart(["tv", "b"], "Dieser Rechner (HDMI)")
        g = PL.hdmi_geraet()
        self.assertEqual((g["name"], g["tv"], g["modell"]), ("Dieser Rechner (HDMI)", "tv", "browser"))
        self.assertFalse(os.path.exists(PL.HDMI_START))
        PL.hdmi_erststart(["tv"], "x")                       # zweiter Start: nichts Neues
        self.assertEqual(len(PL.daten["geraete"]), 1)

    def test_kiosk_skript(self):
        sys.path.insert(0, os.path.join(BASIS_TEST, "render"))
        import hdmi as H
        d = tempfile.mkdtemp()
        H.DATEN, H.EINST = d, os.path.join(d, "e.json")
        self.assertEqual(H.soll(), (None, "de"))
        json.dump({"pfad": "/anzeige/" + "a" * 32}, open(os.path.join(d, "hdmi.json"), "w"))
        json.dump({"assistent_fertig": False, "sprache": "en"}, open(H.EINST, "w"))
        self.assertEqual(H.soll(), (None, "en"))             # bis der Assistent fertig ist: Konsole mit Adresse
        json.dump({"assistent_fertig": True, "sprache": "en"}, open(H.EINST, "w"))
        url, sprache = H.soll()
        self.assertEqual((url, sprache), (f"http://127.0.0.1:{H.PORT}/anzeige/" + "a" * 32, "en"))
        b = H.befehl(url, sprache)
        self.assertEqual(b[:3], ["cage", "-d", "--"])
        self.assertIn("--kiosk", b)
        self.assertEqual(b[-1], url)
        json.dump({"pfad": "/etwas/anderes"}, open(os.path.join(d, "hdmi.json"), "w"))
        self.assertEqual(H.soll()[0], None)

    def test_iso_dateien(self):
        p = lies("iso", "preseed.cfg")
        self.assertNotIn("partman/confirm ", p)              # Löschen der Platte immer von Hand bestätigen
        self.assertNotIn("user-password", p)                 # Passwort fragt der Installer
        self.assertNotIn("install-recommends boolean false", p)   # sonst fehlt der Shim (Secure Boot)
        self.assertIn("force-efi-extra-removable boolean true", p)
        self.assertIn("apt-setup/non-free boolean true", p)
        self.assertIn("preseed/late_command string sh /cdrom/signagecast/spaet.sh", p)
        v = lies("iso", "vorlagen")
        self.assertIn("Template: signagecast/hdmi", v)
        self.assertIn("Description-de.UTF-8:", v)
        self.assertIn('SC_HDMI=1 SC_ZUGANG_DATEI="$Q/zugang" sh installieren.sh', lies("iso", "ersteinrichtung.sh"))
        # seit 0.81.1: Zugang auf 19090 mit dem Installer-Passwort – festgehalten vor 06user-setup, nur der Hash auf Platte
        self.assertIn("/usr/lib/finish-install.d/05signagecast", p)
        self.assertIn("Template: signagecast/passwort", v)
        s = lies("iso", "spaet.sh")
        self.assertIn("iso/zugang-hash.py < /tmp/signagecast-passwort", s)
        self.assertIn("rm -f /tmp/signagecast-passwort", s)
        self.assertIn(":19090", s)
        self.assertIn('"$HIER/vorher.sh"', lies("iso", "bauen.sh"))
        self.assertIn("VALIDSIG $CD_SCHLUESSEL", lies("iso", "bauen.sh"))
        self.assertIn("-boot_image any replay", lies("iso", "bauen.sh"))


class Offline051(unittest.TestCase):
    """Offline-Kopie für Player im Direktmodus (seit 0.51): Dateiliste des Servers, lokaler Dienst und Abgleich im Agenten."""
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        import offline, player
        from agent_hilfe import agent
        cls.A, cls.OFF, cls.PL = agent(), offline, player

    def test_grenze_und_auswahl(self):
        OFF, A = self.OFF, self.A
        self.assertEqual([OFF.grenze_mb(x) for x in (None, "x", 0, -5, 1, 512, 10 ** 9)], [512, 512, 0, 0, 32, 512, OFF.GRENZE_MAX_MB])
        d = [{"p": "/medien/gross.mp4", "g": 900, "h": "c" * 64, "r": 3}, {"p": "/index.html", "g": 500, "h": "a" * 64, "r": 0},
             {"p": "/bild/x.jpg", "g": 300, "h": "b" * 64, "r": 1}, {"p": "/medien/klein.mp4", "g": 100, "h": "d" * 64, "r": 3}]
        behalten, weg = OFF.auswahl(d, 950)
        self.assertEqual([x["p"] for x in behalten], ["/index.html", "/bild/x.jpg", "/medien/klein.mp4"])   # Medien fallen zuerst weg
        self.assertEqual([x["p"] for x in weg], ["/medien/gross.mp4"])
        self.assertEqual([x["p"] for x in OFF.auswahl(d, 10)[0]], ["/index.html"])                       # die Seite bleibt immer
        self.assertEqual(A.offline_auswahl(d, 950), OFF.auswahl(d, 950))                                 # Agent rechnet gleich
        self.assertEqual(A.offline_auswahl(d, 10), OFF.auswahl(d, 10))

    def test_liste_nur_erlaubte_pfade(self):
        OFF = self.OFF
        o = tempfile.mkdtemp()
        for n, inhalt in (("index.html", b"<html>"), ("seite.js", b"x=1"), ("pult.html", b"pult"), ("QUELLEN.md", b"#")):
            open(os.path.join(o, n), "wb").write(inhalt)
        os.makedirs(os.path.join(o, "mdi", "fonts"))
        open(os.path.join(o, "mdi", "fonts", "a.woff2"), "wb").write(b"font")
        www = OFF.www_dateien(o)
        self.assertEqual([a for a, _ in www], ["/index.html", "/seite.js", "/mdi/fonts/a.woff2"])       # ohne Pult und Notizen
        l = OFF.liste([(a, pf, 0) for a, pf in www] + [("/api/x", os.path.join(o, "seite.js"), 0), ("/../etc/passwd", "/etc/passwd", 0),
                                                       ("/bild/fehlt.jpg", os.path.join(o, "fehlt"), 1), ("/index.html", os.path.join(o, "seite.js"), 0)])
        self.assertEqual(sorted(x["p"] for x in l), ["/api/x", "/index.html", "/mdi/fonts/a.woff2", "/seite.js"])
        import hashlib
        self.assertEqual(next(x for x in l if x["p"] == "/index.html")["h"], hashlib.sha256(b"<html>").hexdigest())
        self.assertNotEqual(OFF.stand(l, "1", 512), OFF.stand(l, "2", 512))
        layouts = [{"id": "a", "hintergrund": {"bild": "0123456789abcdef.jpg"}, "elemente": [{"typ": "logo", "optionen": {"bild": "fedcba9876543210.png"}}]},
                   {"id": "b", "elemente": [{"typ": "logo", "optionen": {"bild": "1111111111111111.png"}}]}]
        self.assertEqual(OFF.bild_namen(layouts[:1]), ["0123456789abcdef.jpg", "fedcba9876543210.png"])
        tv = {"layout": "a", "zeitplan": [{"layout": "schwarz"}], "karussell": {"layouts": ["b"]}}
        self.assertEqual([x["id"] for x in OFF.layouts_fuer(tv, layouts)], ["a", "b"])
        self.assertIsNone(OFF.bericht("x"))
        b = OFF.bericht({"bereit": True, "bytes": 5, "fehlt": "<b>", "grund": "x" * 99, "fremd": 1})
        self.assertEqual((b["bytes"], b["fehlt"], len(b["grund"]), "fremd" in b), (5, 0, 20, False))

    def test_offline_fassung(self):
        A = self.A
        d = {"ok": True, "layout": {"id": "a"}, "werte": {"x": 1}, "offline": False, "streams": [{"id": 1}], "alarm": {"id": "a", "text": "Feuer"},
             "durchsage": {"id": "d"}, "meldung_extern": {"text": "x", "bis": 9e12}, "radio": {"url": "/radio/tv/a"}, "einspieler": [{"id": "e"}],
             "medien": [{"url": "/medien/a.mp4"}, {"url": "/medien/b.mp4"}], "ersatz": {"medien": [{"url": "/medien/a.mp4"}, {"url": "/medien/b.mp4"}], "bild": "bilder/x.jpg"}}
        f = A.offline_fassung(d, lambda a: a == "/medien/a.mp4", 1_800_000_000)
        self.assertTrue(f["offline"] and f["player_offline"])
        self.assertEqual((f["streams"], f["einspieler"], f["alarm"], f["durchsage"], f["meldung_extern"], f["radio"]), ([], [], None, None, None, None))
        self.assertEqual(f["ersatz"], {"medien": [{"url": "/medien/a.mp4"}], "bild": "bilder/x.jpg"})    # nur, was in der Kopie liegt
        self.assertEqual((f["layout"], f["werte"], f["zeit"]), ({"id": "a"}, {"x": 1}, 1_800_000_000))    # letzter Datenstand bleibt
        self.assertEqual(d["alarm"]["text"], "Feuer")                                                     # Vorlage unverändert
        self.assertNotIn("player_offline", json.dumps(__import__("dienst_ganz").D.tv_daten("tv")))             # das Feld setzt nie der Server

    def test_offline_fassung_playlist_einspieler(self):
        """Seit Agent 2.2 (0.81): Einspieler aus Playlists bleiben offline – nur mit Folien, die in der Kopie liegen."""
        d = {"einspieler": [{"id": "e1", "art": "playlist", "minuten": [0], "folien": [{"url": "/galerie/a.jpg", "art": "bild"},
                                                                                       {"url": "/medien/fehlt.mp4", "art": "video"}]},
                            {"id": "e2", "art": "playlist", "folien": [{"url": "/medien/fehlt.mp4"}]},
                            {"id": "e3", "url": "https://tagesschau.example/v.mp4"}, {"id": "e4", "art": "youtube"}, "kaputt"]}
        f = self.A.offline_fassung(d, lambda a: a == "/galerie/a.jpg", 1_800_000_000)
        self.assertEqual(f["einspieler"], [{"id": "e1", "art": "playlist", "minuten": [0], "folien": [{"url": "/galerie/a.jpg", "art": "bild"}]}])
        self.assertEqual(len(d["einspieler"][0]["folien"]), 2)                                            # Vorlage unverändert

    def test_einstellung_und_alte_daten(self):
        PL = self.PL
        alt = dict(PL.daten)
        try:
            self.assertEqual(PL._leer()["offline_mb"], 512)
            PL.daten.clear(); PL.daten.update(dict(PL._leer(), **{"geraete": [], "server": ""}))       # alte player.json ohne das Feld
            self.assertEqual(PL.daten["offline_mb"], 512)
            PL.einstellen({"offline_mb": 0})
            self.assertEqual(PL.daten["offline_mb"], 0)
            PL.einstellen({"offline_mb": "2048"})
            self.assertEqual(PL.daten["offline_mb"], 2048)
            for falsch in (5, -1, 10 ** 7, "viel"):
                with self.assertRaises(Exception):
                    PL.einstellen({"offline_mb": falsch})
            self.assertEqual(PL.daten["offline_mb"], 2048)
        finally:
            PL.daten.clear(); PL.daten.update(alt)

    def test_server_aus_kaltstart_und_wieder_da(self):
        """Ganzer Weg: abgleichen, Server stoppen (Seite läuft weiter), Agent neu starten ohne Server, Server wieder da."""
        from dienst_ganz import D
        import hashlib, threading, urllib.request, urllib.error
        A, PL = self.A, self.PL
        alt_daten, alt_port, alt_env = dict(PL.daten), A.OFFLINE_PORT, {k: os.environ.get(k) for k in ("SC_PORT", "SC_CACHE")}
        alt_cache, alt_lauf, alt_log = A.CACHE, A.lauf, A.log
        zustand = {}

        def server_an(port_d=0, port_p=0):
            zustand["d"] = D.Server(("127.0.0.1", port_d), D.Bearbeiter)
            zustand["p"] = D.PultServer(("127.0.0.1", port_p), D.WebhookBearbeiter)
            for s in (zustand["d"], zustand["p"]):
                threading.Thread(target=s.serve_forever, daemon=True).start()
            os.environ["SC_PORT"] = str(zustand["d"].server_address[1])
            return zustand["d"].server_address[1], zustand["p"].server_address[1]

        def server_aus():
            for s in (zustand["d"], zustand["p"]):
                s.shutdown(); s.server_close()

        def lokal(pfad, kopf=None):
            anf = urllib.request.Request(f"http://127.0.0.1:{A.OFFLINE_PORT}{pfad}", headers=kopf or {})
            with urllib.request.urlopen(anf, timeout=30) as r:
                return r.status, r.read(), r.headers

        import socket
        with socket.socket() as so:
            so.bind(("127.0.0.1", 0))
            A.OFFLINE_PORT = so.getsockname()[1]
        A.CACHE = os.environ["SC_CACHE"] = tempfile.mkdtemp()
        A.lauf = lambda *a, **k: (0, "") if a[:1] == ("sync",) else alt_lauf(*a, **k)
        A.log = lambda *a: None
        medium = os.path.join(D.MEDIEN, "00112233aabbccdd.mp4")
        p = p2 = None
        try:
            os.makedirs(D.MEDIEN, exist_ok=True)
            open(medium, "wb").write(os.urandom(70_000))
            alt_einst = D.zustand["einstellungen"]
            D.zustand["einstellungen"] = E.pruefen(dict(alt_einst, medien=[
                {"id": "film1", "name": "Film", "art": "video", "datei": "00112233aabbccdd.mp4", "dauer_s": 5, "aktiv": True}]))
            port_d, port_p = server_an()
            PL.daten.clear(); PL.daten.update(PL._leer())
            tv = D.einst()["fernseher"][0]["id"]
            g = PL.neu({"name": "Flur", "tv": tv, "anzeige_modus": "direkt"}, {tv})
            k = {"id": g["id"], "schluessel": g["schluessel"], "server": f"http://127.0.0.1:{port_p}", "name": "Flur"}
            p = A.Player(k)
            p.offline.starten()
            self.assertTrue(p.offline.bereit())
            self.assertFalse(p.offline.nutzbar())                       # noch nichts abgeglichen
            self.assertTrue(p.melden_versuch())
            o = p.soll["offline"]
            self.assertEqual(o["grenze_mb"], 512)
            self.assertTrue(o["stand"])
            self.assertEqual(p.direkt_url(), f"http://127.0.0.1:{A.OFFLINE_PORT}/")
            # vor dem Abgleich reicht der Dienst alles vom Server durch
            self.assertEqual(lokal("/stil.css")[1], open(os.path.join(D.WWW, "stil.css"), "rb").read())
            p.offline._abgleichen(o["grenze_mb"])
            self.assertEqual(p.offline.stand, o["stand"])
            b = p.offline.bericht()
            self.assertTrue(b["vollstaendig"] and b["bytes"] > 1_000_000 and not b["fehlt"])
            self.assertIn("/medien/00112233aabbccdd.mp4", p.offline.dateien)
            self.assertNotIn("/pult.html", p.offline.dateien)
            self.assertTrue(all(x.startswith("/") and not x.startswith("/api/") for x in p.offline.dateien))
            code, roh, kopf = lokal("/daten.json?tv=fremd")
            d = json.loads(roh)
            self.assertTrue(d["ok"] and d["tv"] == tv and "player_offline" not in d)
            self.assertTrue(p.offline.nutzbar())
            p.offline.dyn_merken("/qbild/quelle?p=bild", "image/png", b"zuletzt gesehen")
            # --- Server stoppen: Seite, Dateien und der letzte Datenstand kommen aus der Kopie ---
            server_aus()
            code, roh, kopf = lokal("/qbild/quelle?p=bild&t=123")           # Bild einer Datenquelle: das zuletzt gesehene
            self.assertEqual((roh, kopf["Content-Type"]), (b"zuletzt gesehen", "image/png"))
            with self.assertRaises(urllib.error.HTTPError) as fehler:    # Livestreams gibt es offline nicht
                lokal("/hlscam/cam_a/index.m3u8")
            self.assertEqual(fehler.exception.code, 504)
            code, roh, kopf = lokal("/")
            self.assertEqual(roh, open(os.path.join(D.WWW, "index.html"), "rb").read())
            self.assertIn("text/html", kopf["Content-Type"])
            self.assertEqual(lokal("/mdi/fonts/materialdesignicons-webfont.woff2")[2]["Content-Type"], "font/woff2")
            f = json.loads(lokal("/daten.json")[1])
            self.assertTrue(f["offline"] and f["player_offline"] and f["layout"] == d["layout"])
            self.assertEqual((f["streams"], f["alarm"], f["durchsage"]), ([], None, None))
            self.assertEqual([m["url"] for m in f["ersatz"]["medien"]], ["/medien/00112233aabbccdd.mp4"])
            code, teil, kopf = lokal("/medien/00112233aabbccdd.mp4", {"Range": "bytes=100-199"})
            self.assertEqual((code, teil, kopf["Content-Range"]), (206, open(medium, "rb").read()[100:200], "bytes 100-199/70000"))
            with self.assertRaises(urllib.error.HTTPError) as fehler:
                lokal("/api/player")
            self.assertEqual(fehler.exception.code, 404)
            with self.assertRaises(urllib.error.HTTPError) as fehler:    # Fremder Host-Kopf (DNS-Rebinding)
                lokal("/", {"Host": "boese.example"})
            self.assertEqual(fehler.exception.code, 403)
            self.assertFalse(p.melden_versuch())
            p.kontakt = time.time() - 3 * 3600                          # seit Stunden kein Kontakt
            alt_v, alt_m = A.Browser.verfuegbar, A.modell
            A.Browser.verfuegbar, A.modell = staticmethod(lambda: True), lambda: "Raspberry Pi 4 Model B Rev 1.5"
            try:
                p.soll["modus"] = "direkt"
                self.assertTrue(p.direkt_gewuenscht(time.time()))       # bleibt im Direktmodus
                p.hotspot.aktiv = True
                self.assertTrue(p.direkt_gewuenscht(time.time()))       # auch mit Hotspot im Hintergrund
                p.hotspot.aktiv = False
                p.soll["offline"] = {"stand": "", "grenze_mb": 0}       # ausgeschaltet: wie früher nach 2 min Hinweis
                self.assertFalse(p.direkt_gewuenscht(time.time()))
                self.assertTrue(p.direkt_url().startswith(k["server"] + "/anzeige/"))
                p.soll["offline"] = o
                p.offline.soll_merken(p.soll)
                # --- Kaltstart ohne Server: neuer Agent, derselbe Speicher ---
                p.offline.http.shutdown(); p.offline.http.server_close()
                p2 = A.Player(dict(k))
                p2.offline.starten()
                p2.soll = p2.offline.soll_laden()
                self.assertEqual((p2.soll["modus"], p2.soll["stream"]["pfad"], p2.soll["offline"]["stand"]), ("direkt", tv, o["stand"]))
                self.assertNotIn("befehle", p2.soll)
                self.assertTrue(p2.offline.nutzbar() and p2.direkt_gewuenscht(time.time()))
                self.assertEqual(p2.offline.stand, o["stand"])
                f2 = json.loads(lokal("/daten.json")[1])
                self.assertTrue(f2["player_offline"] and f2["layout"] == d["layout"])
                self.assertEqual(lokal("/seite.js")[1], open(os.path.join(D.WWW, "seite.js"), "rb").read())
            finally:
                A.Browser.verfuegbar, A.modell = alt_v, alt_m
            # --- Server wieder da: die nächste Abfrage kommt wieder von ihm ---
            server_an(port_d, port_p)
            d2 = json.loads(lokal("/daten.json")[1])
            self.assertTrue(d2["ok"] and "player_offline" not in d2 and not p2.offline.weg_seit)
            # --- eine Datei, die nicht zur signierten Liste passt, wird verworfen ---
            falsch = {"p": "/stil.css", "g": os.path.getsize(os.path.join(D.WWW, "stil.css")), "h": "0" * 64, "r": 0}
            self.assertFalse(p2.offline.holen(falsch, p2.offline.datei(falsch["h"])))
            self.assertFalse(os.path.exists(p2.offline.datei(falsch["h"])))
            # --- neue Server-Version: bis zur neuen Liste kommt die Seite vom Server, nie gemischt ---
            p2.offline.version = "0.0.1"
            lokal("/daten.json")
            self.assertTrue(p2.offline.veraltet)
            self.assertIsNone(p2.offline.eintrag("/seite.js"))
            self.assertIsNotNone(p2.offline.eintrag("/medien/00112233aabbccdd.mp4"))
            # --- ausschalten löscht die Kopie ---
            p2.soll, p2.kontakt = {"offline": {"stand": "", "grenze_mb": 0}}, time.time()
            p2.offline.schritt(time.time())
            self.assertEqual((p2.offline.dateien, p2.offline.belegt()), ({}, len(open(p2.offline.pfad("zeit")).read())))
        finally:
            for x in (p, p2):
                if x and x.offline.http:
                    try:
                        x.offline.http.shutdown(); x.offline.http.server_close()
                    except Exception:
                        pass
            try:
                server_aus()
            except Exception:
                pass
            A.OFFLINE_PORT, A.CACHE, A.lauf, A.log = alt_port, alt_cache, alt_lauf, alt_log
            for n, w in alt_env.items():
                os.environ.pop(n, None) if w is None else os.environ.__setitem__(n, w)
            PL.daten.clear(); PL.daten.update(alt_daten)
            try:
                os.unlink(medium)
            except OSError:
                pass
            if "alt_einst" in locals():
                D.zustand["einstellungen"] = alt_einst

    def test_uhr(self):
        A = self.A
        alt_lauf, alt_log, alt_env, alt_cache = A.lauf, A.log, os.environ.get("SC_CACHE"), A.CACHE
        rufe = []
        A.lauf = lambda *a, **k: (rufe.append(a), (0, "no"))[1]
        A.log = lambda *a: None
        try:
            o = A.Offline(None)
            o.wurzel = tempfile.mkdtemp()
            o.uhr_merken(time.time())
            self.assertAlmostEqual(int(open(o.pfad("zeit")).read()), time.time(), delta=5)
            o.uhr_stellen()                                              # Uhr geht nicht nach: nichts tun
            self.assertEqual((rufe, o.uhr_geschaetzt), ([], False))
            spaeter = int(time.time()) + 86400
            open(o.pfad("zeit"), "w").write(str(spaeter))                # Kaltstart: Uhr steht vor der gemerkten Zeit
            o.uhr_stellen()
            self.assertEqual((rufe, o.uhr_geschaetzt), ([("date", "-s", f"@{spaeter}")], True))
            self.assertFalse(o.uhr_korrigieren(3))                       # Uhr stimmt schon (Zeitserver war schneller)
            self.assertFalse(o.uhr_geschaetzt)
            o.uhr_geschaetzt = True
            rufe.clear()
            self.assertTrue(o.uhr_korrigieren(-7200))                    # sonst nach dem ersten Kontakt die Serverzeit
            self.assertEqual(rufe[-1][:2], ("date", "-s"))
            self.assertAlmostEqual(int(rufe[-1][2][1:]), time.time() - 7200, delta=5)
            self.assertFalse(o.uhr_korrigieren(-7200))                   # nur einmal
        finally:
            A.lauf, A.log, A.CACHE = alt_lauf, alt_log, alt_cache

    def test_seite_admin_und_images(self):
        wurzel = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        lies = lambda *t: open(os.path.join(wurzel, *t), encoding="utf-8").read()
        self.assertIn("mdi-web-off", lies("www", "seite.js"))
        self.assertIn("web-off", lies("www", "mdi", "css", "materialdesignicons.min.css"))
        self.assertIn("#offline", lies("www", "stil.css"))
        tv = __import__("oberflaeche").tv_js()
        self.assertEqual(tv.count("offlineMbText:"), 2)                  # Deutsch und Englisch
        self.assertEqual(tv.count("offlineKeinSpeicher:"), 2)
        self.assertIn("SCCACHE", lies("player", "bauen.sh"))
        self.assertIn("SCCACHE", lies("player", "pc", "bauen.sh"))
        self.assertIn('CACHE_MARKE = "SCCACHE"', lies("player", "agent", "offline.py"))


if __name__ == "__main__":
    unittest.main()
