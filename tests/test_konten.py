# Konten der eigenen Verwaltung (seit 0.75): benannte Konten, Übernahme des einen Docker-Passworts bis 0.74, Anmeldung
# mit und ohne Namen, Bremse, Sitzungen enden bei neuem Passwort, https-Weiterleitung, Name im Verlauf.
import http.client, json, os, socket, ssl, subprocess, sys, tempfile, threading, time, unittest, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401  (lädt den Dienst samt Querverweisen)
import konten as K              # noqa: E402
import verwaltung as VW         # noqa: E402
import zugang as ZG             # noqa: E402
import api_sicherung as AS       # noqa: E402
import sicherung as SI           # noqa: E402
from meldung import Meldung     # noqa: E402


class Grund(unittest.TestCase):
    def setUp(self):
        self.alt = K.PFAD
        K.PFAD = os.path.join(tempfile.mkdtemp(), "verwaltung.json")

    def tearDown(self):
        K.PFAD = self.alt

    def test_alte_docker_datei(self):
        """Bis 0.74 ein Passwort ohne Namen: wird zum Konto admin, Anmeldung ohne Namen geht weiter."""
        salz = "ab" * 16
        json.dump({"salz": salz, "hash": K._hash("geheim123", salz), "start": "geheim123"}, open(K.PFAD, "w"))
        self.assertEqual([k["name"] for k in K.liste()], ["admin"])
        self.assertEqual(K.pruefen("", "geheim123"), "admin")
        self.assertEqual(K.pruefen("admin", "geheim123"), "admin")
        self.assertIsNone(K.pruefen("", "falsch"))
        self.assertEqual(K.startpasswort(), "geheim123")
        K.passwort("admin", "neuesPasswort")
        self.assertIsNone(K.startpasswort())
        self.assertIn("konten", json.load(open(K.PFAD)))
        self.assertEqual(oct(os.stat(K.PFAD).st_mode & 0o777), "0o600")

    def test_konten(self):
        self.assertFalse(K.vorhanden())
        K.anlegen("Anna", "passwort1")
        K.anlegen("ben.k", "passwort2")
        self.assertEqual([k["name"] for k in K.liste()], ["anna", "ben.k"])
        self.assertNotIn("hash", json.dumps(K.liste()))
        self.assertIsNone(K.pruefen("", "passwort1"))          # mehrere Konten: Name nötig
        self.assertEqual(K.pruefen("ANNA", "passwort1"), "anna")
        self.assertIsNone(K.pruefen("anna", "passwort2"))
        for f, code in ((lambda: K.anlegen("anna", "passwort9"), "k_doppelt"), (lambda: K.anlegen("a", "passwort9"), "k_name"),
                        (lambda: K.anlegen("x y", "passwort9"), "k_name"), (lambda: K.anlegen("carl", "kurz"), "k_kurz"),
                        (lambda: K.loeschen("gibtsnicht"), "k_unbekannt")):
            with self.subTest(code), self.assertRaises(Meldung) as m:
                f()
            self.assertEqual(m.exception.code, code)
        K.loeschen("anna")
        with self.assertRaises(Meldung) as m:
            K.loeschen("ben.k")
        self.assertEqual(m.exception.code, "k_letztes")

    def test_container_start(self):
        alt = os.environ.pop("SC_PASSWORT", None)
        try:
            K.einrichten_container()
            self.assertEqual([k["name"] for k in K.liste()], ["admin"])
            pw = K.startpasswort()
            self.assertTrue(pw and K.pruefen("", pw) == "admin")
            K.einrichten_container()                            # zweiter Start: nichts Neues
            self.assertEqual(K.startpasswort(), pw)
        finally:
            if alt is not None:
                os.environ["SC_PASSWORT"] = alt


class Anmeldung(unittest.TestCase):
    """Die Verwaltung über einen echten Port: Anmeldung, Bremse, Name im Verwaltungs-Kopf, Sitzungen."""

    @classmethod
    def setUpClass(cls):
        cls.alt = K.PFAD
        K.PFAD = os.path.join(tempfile.mkdtemp(), "verwaltung.json")
        K.anlegen("anna", "passwort1")
        K.anlegen("ben", "passwort2")
        cls.srv = VW.Server(("127.0.0.1", 0), VW.Bearbeiter)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        K.PFAD = cls.alt

    def setUp(self):
        ZG.verwaltung_versuche.clear()
        self._schlaf = time.sleep
        VW.time.sleep = lambda s: None                         # Bremse ohne Warten testen

    def tearDown(self):
        VW.time.sleep = self._schlaf

    def anmelden(self, name, pw):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", "/anmelden", urllib.parse.urlencode({"name": name, "passwort": pw}),
                  {"Content-Type": "application/x-www-form-urlencoded"})
        r = c.getresponse()
        r.read()
        return r.status, r.getheader("Set-Cookie") or ""

    def test_anmelden(self):
        code, keks = self.anmelden("anna", "passwort1")
        self.assertEqual(code, 303)
        self.assertIn("HttpOnly", keks)
        self.assertNotIn("Secure", keks)                       # http-Server (Docker)
        kennung = keks.split(";")[0].split("=", 1)[1]
        self.assertEqual(VW.sitzungen[kennung][1], "anna")
        self.assertEqual(self.anmelden("anna", "passwort2")[0], 401)
        self.assertEqual(self.anmelden("", "passwort1")[0], 401)    # zwei Konten: ohne Namen nicht
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/verwaltung/info", headers={"Cookie": f"sc_sitzung={kennung}"})
        self.assertEqual(json.loads(c.getresponse().read())["benutzer"], "anna")
        VW.abmelden_konto("anna")
        self.assertNotIn(kennung, VW.sitzungen)

    def test_bremse(self):
        for _ in range(20):
            self.assertEqual(self.anmelden("anna", "falsch")[0], 401)
        self.assertEqual(self.anmelden("anna", "passwort1")[0], 429)   # auch das richtige Passwort wartet die Minute ab

    def test_name_aus_sitzung(self):
        """Der Verwaltungs-Kopf X-SignageCast-Benutzer kommt aus der Sitzung, nicht vom Browser."""
        gesehen = {}

        class Ziel(VW.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                gesehen["wer"] = self.headers.get("X-SignageCast-Benutzer")
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")
        z = VW.ThreadingHTTPServer(("127.0.0.1", 0), Ziel)
        threading.Thread(target=z.serve_forever, daemon=True).start()
        alt = VW.DIENST
        VW.DIENST = f"http://127.0.0.1:{z.server_address[1]}"
        try:
            keks = self.anmelden("ben", "passwort2")[1].split(";")[0]
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            c.request("GET", "/dienst/api/status", headers={"Cookie": keks, "X-SignageCast": "1", "X-SignageCast-Benutzer": "anna"})
            self.assertEqual(c.getresponse().status, 200)
            self.assertEqual(gesehen["wer"], "ben")
        finally:
            VW.DIENST = alt
            z.shutdown()


class Sicherung076(unittest.TestCase):
    """Seit 0.76: Die Sicherung mit Zugangsdaten nimmt die Zugänge auf allen Installationsarten mit (bis 0.75 nur Docker)."""

    def setUp(self):
        self.alt, self.ein = K.PFAD, VW.einschalten
        K.PFAD = os.path.join(tempfile.mkdtemp(), "verwaltung.json")
        self.gestartet = []
        VW.einschalten = lambda tls=None: self.gestartet.append(1) or True
        VW.sitzungen.clear()

    def tearDown(self):
        K.PFAD, VW.einschalten = self.alt, self.ein
        VW.sitzungen.clear()

    @unittest.skipIf(SI.pyzipper is None, "python3-pyzipper fehlt")
    def test_zip_mit_zugaengen(self):
        K.anlegen("anna", "passwort1")
        self.assertFalse(AS.CONTAINER)
        pw = "Correct-Horse#Battery9"
        self.assertIn("verwaltung.json", SI.lesen(AS.sicherung_zip(True, pw), pw))
        self.assertNotIn("verwaltung.json", SI.lesen(AS.sicherung_zip(False), None))   # ohne Zugangsdaten: nie

    def test_einspielen(self):
        K.anlegen("anna", "passwort1")
        K.anlegen("ben", "passwort2")
        roh = open(K.PFAD, "rb").read()
        K.passwort("anna", "anderes99")
        K.loeschen("ben")
        K.anlegen("carl", "passwort3")
        VW.sitzungen.update({"s1": (0, "anna"), "s2": (0, "carl"), "s3": (0, "ben")})
        AS.zugaenge_einspielen(roh)
        self.assertEqual([k["name"] for k in K.liste()], ["anna", "ben"])
        self.assertEqual(K.pruefen("anna", "passwort1"), "anna")
        self.assertEqual(sorted(VW.sitzungen), [])            # anna: anderes Passwort, carl: weg -> Sitzungen enden
        self.assertEqual(oct(os.stat(K.PFAD).st_mode & 0o777), "0o600")
        self.assertEqual(self.gestartet, [1])                  # außerhalb von Docker: 19090 einschalten
        VW.sitzungen["s4"] = (0, "ben")
        AS.zugaenge_einspielen(roh)                            # unverändert: Sitzung bleibt
        self.assertIn("s4", VW.sitzungen)
        AS.zugaenge_einspielen(b'{"konten": []}')               # unbrauchbar: bleibt wie es ist
        AS.zugaenge_einspielen(b"kaputt")
        self.assertEqual([k["name"] for k in K.liste()], ["anna", "ben"])


class Https(unittest.TestCase):
    def test_tls_und_weiterleitung(self):
        d = tempfile.mkdtemp()
        cert, key = os.path.join(d, "c.pem"), os.path.join(d, "k.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "1",
                        "-subj", "/CN=test", "-keyout", key, "-out", cert], check=True, capture_output=True)
        k = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        k.load_cert_chain(cert, key)
        srv = VW.Server(("127.0.0.1", 0), VW.Bearbeiter)
        srv.tls = k
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_address[1]
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)    # http -> Weiterleitung auf https
            c.request("GET", "/", headers={"Host": f"192.0.2.1:{port}"})
            r = c.getresponse()
            self.assertEqual((r.status, r.getheader("Location")), (301, f"https://192.0.2.1:{port}/"))
            c = http.client.HTTPSConnection("127.0.0.1", port, timeout=10, context=ssl._create_unverified_context())
            c.request("GET", "/")
            r = c.getresponse()
            self.assertEqual(r.status, 200)
            self.assertIn(b'name="passwort"', r.read())
            with socket.create_connection(("127.0.0.1", port)) as s:              # fremder Host-Kopf wird nicht übernommen
                s.sendall(b"GET / HTTP/1.1\r\nHost: <script>\r\n\r\n")
                self.assertIn(b"Location: https://localhost/", s.recv(1000))
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
