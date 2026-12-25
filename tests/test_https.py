# https für Pult, Webhook und MCP (seit 0.96): Der Port 8890 spricht http und https (erstes Byte). Neu: Schalter
# „http für Pult, Webhook und MCP sperren“ (aus als Voreinstellung; Geräte, Kopplung und TV-Seiten nie betroffen, ohne
# Zertifikat gilt er nicht), Hinweis, wenn der Webhook-Schlüssel in der Adresse (?token=) kam (geht weiter), Pult-Cookie
# über https mit „Secure“, Fingerabdruck und Pin des eigenen Zertifikats für die Verwaltung.
import os, shutil, subprocess, sys, tempfile, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HIER), "app")
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D   # noqa: E402


class _Kopf(dict):
    def get(self, k, d=None):
        return dict.get(self, k, d)


class _Server:
    def __init__(self, tls):
        self.tls = tls


class _Anfrage:
    def __init__(self, methode="GET", pfad="/", kopf=None, tls_port=True, verschluesselt=False):
        self.command, self.path, self.headers, self.client_address = methode, pfad, _Kopf(kopf or {}), ("127.0.0.9", 1)
        self.server = _Server(object() if tls_port else None)
        import ssl
        self.connection = ssl.SSLSocket.__new__(ssl.SSLSocket) if verschluesselt else object()


class Sperre(unittest.TestCase):
    def setUp(self):
        import zugang as ZG
        self.ZG, self.e = ZG, D.zustand["einstellungen"]
        self.alt = (dict(self.e["verschluesselung"]), dict(self.e["webhook"]))
        self.e["webhook"].update(aktiv=True, token="geheim" * 4)

    def tearDown(self):
        self.e["verschluesselung"], self.e["webhook"] = self.alt
        self.ZG.token_in_adresse.clear()

    def sperren(self, an):
        self.e["verschluesselung"]["nur_https"] = an

    def test_voreinstellung_aus(self):
        import einstellungen as E
        self.assertEqual(E.STANDARD["verschluesselung"], {"nur_https": False})
        self.assertIs(E.pruefen({"verschluesselung": {"nur_https": 1}})["verschluesselung"]["nur_https"], True)
        self.assertIs(E.pruefen({"verschluesselung": "kaputt"})["verschluesselung"]["nur_https"], False)

    def test_aus_alles_wie_bisher(self):
        self.sperren(False)
        self.assertTrue(self.ZG.pruefen(_Anfrage("POST", "/meldung", {"Authorization": "Bearer " + "geheim" * 4}), "webhook"))
        self.assertIsNone(self.ZG.pruefen(_Anfrage("GET", "/pult"), "pult", "/pult"))

    def test_an_http_abgelehnt(self):
        self.sperren(True)
        for weg, pfad, m in (("webhook", "/meldung", "POST"), ("pult", "/pult/anmelden", "POST"), ("ki", "/mcp", "POST"),
                             ("ki_koppeln", "/mcp/koppeln", "POST")):
            with self.subTest(weg), self.assertRaises(self.ZG.Abgelehnt) as f:
                self.ZG.pruefen(_Anfrage(m, pfad, {"Authorization": "Bearer " + "geheim" * 4, "X-Pult": "1"}), weg, pfad)
            self.assertEqual((f.exception.code, f.exception.antwort["code"]), (403, "nur_https"))

    def test_an_pult_seite_leitet_um(self):
        self.sperren(True)
        with self.assertRaises(self.ZG.Abgelehnt) as f:
            self.ZG.pruefen(_Anfrage("GET", "/pult?x=1", {"Host": "192.168.1.20:8890"}), "pult", "/pult")
        self.assertEqual(f.exception.code, 308)
        self.assertEqual(f.exception.kopf, [("Location", "https://192.168.1.20:8890/pult")])
        with self.assertRaises(self.ZG.Abgelehnt) as f:               # nichts Fremdes in die Adresse
            self.ZG.pruefen(_Anfrage("GET", "/pult", {"Host": "böse\r\nX: 1"}), "pult", "/pult")
        self.assertNotIn("\r", f.exception.kopf[0][1])

    def test_an_https_geht(self):
        self.sperren(True)
        a = _Anfrage("POST", "/meldung", {"Authorization": "Bearer " + "geheim" * 4}, verschluesselt=True)
        self.assertTrue(self.ZG.pruefen(a, "webhook"))

    def test_geraete_und_seiten_nie(self):
        self.sperren(True)
        for weg in ("geraet", "anzeige_link", "anzeige", "seite"):
            with self.subTest(weg):
                try:
                    self.ZG.pruefen(_Anfrage("GET", "/player/x"), weg, "/player/x")
                except self.ZG.Abgelehnt as f:
                    self.assertNotEqual(f.antwort.get("code"), "nur_https")

    def test_ohne_zertifikat_gilt_nicht(self):
        self.sperren(True)
        a = _Anfrage("POST", "/meldung", {"Authorization": "Bearer " + "geheim" * 4}, tls_port=False)
        self.assertTrue(self.ZG.pruefen(a, "webhook"))


class TokenInAdresse(unittest.TestCase):
    def setUp(self):
        import zugang as ZG
        self.ZG, self.e = ZG, D.zustand["einstellungen"]
        self.alt = dict(self.e["webhook"])
        self.e["webhook"].update(aktiv=True, token="geheim" * 4)
        ZG.token_in_adresse.clear()

    def tearDown(self):
        self.e["webhook"] = self.alt
        self.ZG.token_in_adresse.clear()

    def test_geht_weiter_und_merkt_nur_die_zeit(self):
        self.assertTrue(self.ZG.pruefen(_Anfrage("POST", "/meldung?token=" + "geheim" * 4), "webhook"))
        self.assertEqual(list(self.ZG.token_in_adresse), ["zuletzt"])
        self.assertIsInstance(self.ZG.token_in_adresse["zuletzt"], int)

    def test_kopf_merkt_nichts(self):
        self.assertTrue(self.ZG.pruefen(_Anfrage("POST", "/meldung", {"Authorization": "Bearer " + "geheim" * 4}), "webhook"))
        self.assertEqual(self.ZG.token_in_adresse, {})

    def test_falscher_schluessel_merkt_nichts(self):
        with self.assertRaises(self.ZG.Abgelehnt):
            self.ZG.pruefen(_Anfrage("POST", "/meldung?token=falsch"), "webhook")
        self.assertEqual(self.ZG.token_in_adresse, {})


class Quelltext(unittest.TestCase):
    def test_cookie_secure_ueber_https(self):
        s = open(os.path.join(APP, "webhook.py"), encoding="utf-8").read()
        self.assertIn('("; Secure" if ZG.ist_tls(self) else "")', s)

    def test_mcp_desktop_https_andere_mit_warnung(self):
        s = open(os.path.join(APP, "api_einstellungen.py"), encoding="utf-8").read()
        self.assertIn('url = f"https://{adresse}:{WEBHOOK_PORT}/mcp"', s)
        for d in ("texte-de.js", "texte-en.js"):
            t = open(os.path.join(os.path.dirname(HIER), "cockpit", "signagecast", d), encoding="utf-8").read()
            self.assertIn("unverschluesselt:", t)
            self.assertIn("tlsSperrenText:", t)


@unittest.skipUnless(shutil.which("openssl"), "openssl fehlt")
class Kennung(unittest.TestCase):
    def test_fingerabdruck_und_pin(self):
        import api_einstellungen as AE
        ordner = tempfile.mkdtemp()
        cert, key = os.path.join(ordner, "zertifikat.pem"), os.path.join(ordner, "schluessel.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "1",
                        "-subj", "/CN=SignageCast", "-keyout", key, "-out", cert], check=True, capture_output=True)
        alt_ordner, alt_tls = AE.TLS_ORDNER, AE.PultServer.tls
        AE.TLS_ORDNER, AE.PultServer.tls = ordner, object()
        AE._TLS_KENNUNG.clear()
        try:
            k = AE.tls_kennung()
            fp = subprocess.run(["openssl", "x509", "-noout", "-fingerprint", "-sha256", "-in", cert], capture_output=True, text=True).stdout
            self.assertEqual(k["sha256"], fp.strip().split("=", 1)[1])
            self.assertRegex(k["pin"], r"^sha256//[A-Za-z0-9+/]{43}=$")
            AE.PultServer.tls = None
            self.assertIsNone(AE.tls_kennung())
        finally:
            AE.TLS_ORDNER, AE.PultServer.tls = alt_ordner, alt_tls
            AE._TLS_KENNUNG.clear()
            shutil.rmtree(ordner)


if __name__ == "__main__":
    unittest.main()
