# Rollen der Zugänge (seit 0.77): Tabelle in rollen.py, Prüfung in der eigenen Verwaltung (19090) vor dem Weiterreichen,
# Rolle speichern/ändern, immer ein Konto mit „verwalten“, Sitzungen enden bei neuer Rolle, Bestand ohne Rolle = verwalten.
import http.client, json, os, sys, tempfile, threading, time, unittest, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401  (lädt den Dienst samt Querverweisen)
import einstellungen as E        # noqa: E402
import http_basis as HB         # noqa: E402
import konten as K              # noqa: E402
import rollen as R              # noqa: E402
import verwaltung as VW         # noqa: E402
import zugang as ZG             # noqa: E402
from meldung import DE, Meldung  # noqa: E402


def post_wege():
    """Alle exakten POST-Wege des Datendienstes."""
    return sorted(k for (m, k) in HB.ROUTER.exakt if m == "POST")


class Tabelle(unittest.TestCase):
    def test_verwalten_darf_alles(self):
        for p in post_wege():
            self.assertTrue(R.erlaubt("verwalten", "POST", p, b"{}"), p)

    def test_lesen_schreibt_nichts(self):
        for p in post_wege():
            self.assertEqual(R.erlaubt("lesen", "POST", p, b"{}"), p in R.ALLE_POST, p)
        self.assertTrue(R.erlaubt("lesen", "GET", "/api/einstellungen"))
        self.assertTrue(R.erlaubt("lesen", "GET", "/api/protokoll"))

    def test_geheimes_nur_verwalten(self):
        for rolle in ("inhalte", "lesen"):
            for p in ("/api/sicherung", "/api/sicherung/datei", "/api/ki/datei", "/api/player/image", "/api/player/0123abcd/terminal/aus"):
                self.assertFalse(R.erlaubt(rolle, "GET", p), (rolle, p))

    def test_inhalte(self):
        ja = ["/api/durchsage", "/api/meldung", "/api/alarm", "/api/fernseher/schalten", "/api/aktion/seite-neu-laden",
              "/api/mediathek/datei", "/api/galerie/ordner", "/api/quellen/test", "/api/radio/sender", "/api/streams",
              "/api/streams/dQw4w9WgXcQ/pause", "/api/radio/sender/abcd1234/entfernen", "/api/einspieler/abcd/jetzt",
              "/api/layouts/wiederherstellen", "/api/speicherorte/holen"]
        nein = ["/api/konten", "/api/sicherung", "/api/sicherung/zip", "/api/sicherung/erstellen", "/api/speicherorte",
                "/api/ki/neu", "/api/webhook/neu", "/api/fernnetz", "/api/updates/anfrage", "/api/player/neu",
                "/api/player/koppeln", "/api/player/0123abcd/entfernen", "/api/player/0123abcd/terminal/start",
                "/api/suche/api-pruefen", "/api/benachrichtigung/test", "/api/todo/aus", "/api/gibt-es-nicht"]
        for p in ja:
            self.assertTrue(R.erlaubt("inhalte", "POST", p, b"{}"), p)
        for p in nein:
            self.assertFalse(R.erlaubt("inhalte", "POST", p, b"{}"), p)

    def test_neuer_weg_nur_verwalten(self):
        """Ein Weg, den die Tabelle nicht kennt, darf nur „verwalten“ – so fällt nie etwas aus Versehen durch."""
        for p in ("/api/neu", "/api/konten/x", "/api/durchsage/x", "/api/streamsX"):
            self.assertFalse(R.erlaubt("inhalte", "POST", p, b"{}"), p)

    def test_muster_passen_zu_echten_wegen(self):
        """Jedes Muster für „inhalte“ trifft einen Weg, den es gibt (keine Leichen in der Tabelle)."""
        beispiele = post_wege() + ["/api/streams/dQw4w9WgXcQ", "/api/abgelehnt/dQw4w9WgXcQ/freigeben",
                                   "/api/radio/sender/abcd1234", "/api/einspieler/abcd/jetzt"]
        for m in R.INHALTE:
            self.assertTrue(any(m.fullmatch(p) for p in beispiele), m.pattern)

    def test_einstellungen_nach_bereich(self):
        e = lambda d: R.erlaubt("inhalte", "POST", "/api/einstellungen", json.dumps(d).encode())
        self.assertTrue(e({"layouts": []}))
        self.assertTrue(e({"fernseher": [], "einspieler": []}))
        self.assertTrue(e({"hinweise_aus": ["x"]}))
        for b in ("webhook", "sicherung", "ha", "benachrichtigung", "updates", "pult", "suche", "zeit", "standort", "alarm"):
            self.assertFalse(e({b: {}}), b)
        self.assertFalse(e({"layouts": [], "webhook": {}}))      # gemischt: nein
        self.assertFalse(e({}))
        self.assertFalse(R.erlaubt("inhalte", "POST", "/api/einstellungen", b"kein json"))
        self.assertFalse(R.erlaubt("inhalte", "POST", "/api/einstellungen", b"[]"))
        self.assertTrue(R.INHALTE_BEREICHE <= set(E.STANDARD), R.INHALTE_BEREICHE - set(E.STANDARD))

    def test_befehle(self):
        b = lambda art: R.erlaubt("inhalte", "POST", "/api/player/0123abcd/befehl", json.dumps({"art": art}).encode())
        self.assertTrue(b("cec_an"))
        self.assertTrue(b("cec_aus"))
        self.assertFalse(b("neustart"))
        self.assertFalse(b("systemupdate"))
        self.assertFalse(R.erlaubt("lesen", "POST", "/api/player/0123abcd/befehl", b'{"art": "cec_an"}'))

    def test_unbekannte_rolle(self):
        self.assertFalse(R.erlaubt(None, "GET", "/api/status"))
        self.assertFalse(R.erlaubt("chef", "GET", "/api/status"))

    def test_meldungen(self):
        for c in ("k_rolle", "k_verwalten", "z_rolle"):
            self.assertIn(c, DE)


class Konten(unittest.TestCase):
    def setUp(self):
        self.alt = K.PFAD
        K.PFAD = os.path.join(tempfile.mkdtemp(), "verwaltung.json")

    def tearDown(self):
        K.PFAD = self.alt

    def test_bestand_ohne_rolle(self):
        """Konten aus 0.75/0.76 haben keine Rolle – sie dürfen weiter alles."""
        K.anlegen("anna", "passwort1")
        with open(K.PFAD) as f:
            d = json.load(f)
        for k in d["konten"]:
            k.pop("rolle")
        with open(K.PFAD, "w") as f:
            json.dump(d, f)
        self.assertEqual(K.rolle("anna"), "verwalten")
        self.assertEqual(K.liste()[0]["rolle"], "verwalten")
        self.assertIsNone(K.rolle("niemand"))

    def test_erster_zugang_verwalten(self):
        with self.assertRaises(Meldung) as f:
            K.anlegen("gast", "passwort1", rolle="lesen")
        self.assertEqual(f.exception.code, "k_verwalten")
        self.assertFalse(K.vorhanden())

    def test_sicherung_ohne_verwalter(self):
        k = {"name": "gast", "salz": "ab" * 16, "hash": "00", "rolle": "lesen"}
        self.assertFalse(K.gueltig(json.dumps({"konten": [k]})))
        self.assertTrue(K.gueltig(json.dumps({"konten": [k, dict(k, name="chef", rolle="verwalten")]})))
        self.assertTrue(K.gueltig(json.dumps({"konten": [dict(k, rolle=None)]})))    # ohne Rolle (bis 0.76) = verwalten

    def test_rollen(self):
        K.anlegen("anna", "passwort1")
        K.anlegen("ben", "passwort2", rolle="inhalte")
        self.assertEqual(K.rolle("ben"), "inhalte")
        with self.assertRaises(Meldung):
            K.anlegen("cem", "passwort3", rolle="chef")
        with self.assertRaises(Meldung) as f:
            K.rolle_setzen("anna", "lesen")                 # anna ist die einzige mit „verwalten“
        self.assertEqual(f.exception.code, "k_verwalten")
        self.assertEqual(K.rolle("anna"), "verwalten")
        with self.assertRaises(Meldung):
            K.loeschen("anna")                              # dann wäre keiner mehr „verwalten“
        K.rolle_setzen("ben", "verwalten")
        K.rolle_setzen("anna", "lesen")
        self.assertEqual(K.rolle("anna"), "lesen")
        K.passwort("anna", "neuesPasswort")                 # neues Passwort behält die Rolle
        self.assertEqual(K.rolle("anna"), "lesen")
        a1 = K.abdruck()
        K.rolle_setzen("anna", "inhalte")
        self.assertNotEqual(a1["anna"], K.abdruck()["anna"])   # Sicherung einspielen: neue Rolle beendet Sitzungen
        K.loeschen("anna")
        with self.assertRaises(Meldung):
            K.rolle_setzen("anna", "lesen")


class Verwaltung(unittest.TestCase):
    """Über einen echten Port: was die Rolle nicht darf, kommt nie beim Datendienst an."""

    @classmethod
    def setUpClass(cls):
        cls.alt = K.PFAD
        K.PFAD = os.path.join(tempfile.mkdtemp(), "verwaltung.json")
        K.anlegen("chef", "passwort1")
        K.anlegen("redaktion", "passwort2", rolle="inhalte")
        K.anlegen("gast", "passwort3", rolle="lesen")
        cls.srv = VW.Server(("127.0.0.1", 0), VW.Bearbeiter)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_address[1]
        cls.gesehen = gesehen = []

        class Ziel(VW.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def antworten(self):
                n = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(n)
                gesehen.append((self.command, self.path, self.headers.get("X-SignageCast-Benutzer")))
                self.send_response(200)
                self.send_header("Content-Length", "11")
                self.end_headers()
                self.wfile.write(b'{"ok": true}'[:11])
            do_GET = do_POST = antworten
        cls.ziel = VW.ThreadingHTTPServer(("127.0.0.1", 0), Ziel)
        threading.Thread(target=cls.ziel.serve_forever, daemon=True).start()
        cls.dienst = VW.DIENST
        VW.DIENST = f"http://127.0.0.1:{cls.ziel.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        VW.DIENST = cls.dienst
        cls.ziel.shutdown()
        cls.srv.shutdown()
        K.PFAD = cls.alt

    def setUp(self):
        ZG.verwaltung_versuche.clear()
        self._schlaf = time.sleep
        VW.time.sleep = lambda s: None

    def tearDown(self):
        VW.time.sleep = self._schlaf

    def keks(self, name, pw):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", "/anmelden", urllib.parse.urlencode({"name": name, "passwort": pw}),
                  {"Content-Type": "application/x-www-form-urlencoded"})
        r = c.getresponse()
        r.read()
        return r.getheader("Set-Cookie").split(";")[0]

    def anfrage(self, keks, methode, pfad, daten=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(methode, pfad, None if daten is None else json.dumps(daten),
                  {"Cookie": keks, "X-SignageCast": "1", "Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, r.read()

    def test_rollen_ueber_port(self):
        chef, red, gast = self.keks("chef", "passwort1"), self.keks("redaktion", "passwort2"), self.keks("gast", "passwort3")
        self.gesehen.clear()
        self.assertEqual(self.anfrage(chef, "POST", "/dienst/api/konten", {})[0], 200)
        self.assertEqual(self.anfrage(red, "POST", "/dienst/api/durchsage", {"text": "x"})[0], 200)
        self.assertEqual(self.anfrage(gast, "GET", "/dienst/api/status")[0], 200)
        self.assertEqual(self.anfrage(red, "POST", "/dienst/api/einstellungen", {"layouts": []})[0], 200)
        durch = list(self.gesehen)
        self.assertEqual([(m, p) for m, p, _ in durch], [("POST", "/api/konten"), ("POST", "/api/durchsage"),
                                                         ("GET", "/api/status"), ("POST", "/api/einstellungen")])
        self.gesehen.clear()
        s, roh = self.anfrage(red, "POST", "/dienst/api/konten", {"aktion": "neu"})
        self.assertEqual(s, 200)
        self.assertEqual(json.loads(roh)["code"], "z_rolle")
        self.assertFalse(json.loads(roh)["ok"])
        self.assertEqual(json.loads(self.anfrage(red, "POST", "/dienst/api/einstellungen", {"webhook": {}})[1])["code"], "z_rolle")
        self.assertEqual(json.loads(self.anfrage(gast, "POST", "/dienst/api/durchsage", {"text": "x"})[1])["code"], "z_rolle")
        self.assertEqual(self.anfrage(gast, "GET", "/dienst/api/sicherung/datei?name=x")[0], 403)
        # seit 0.88.1: die Sicherung als JSON (mit ?geheim=1 alle Geheimnisse im Klartext) nur für „verwalten“
        for wer in (gast, red):
            self.assertEqual(self.anfrage(wer, "GET", "/dienst/api/sicherung?geheim=1")[0], 403)
            self.assertEqual(self.anfrage(wer, "GET", "/dienst/api/sicherung")[0], 403)
        self.assertEqual(self.anfrage(red, "GET", "/laden/sicherung?name=x")[0], 403)
        self.assertEqual(json.loads(self.anfrage(red, "POST", "/dienst/api/sicherung/zip", {"daten": "x"})[1])["code"], "z_rolle")
        self.assertEqual(self.gesehen, [])                      # nichts davon kam beim Datendienst an

    def test_info_und_rollenwechsel(self):
        K.anlegen("wechsel", "passwort4", rolle="lesen")
        keks = self.keks("wechsel", "passwort4")
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/verwaltung/info", headers={"Cookie": keks})
        self.assertEqual(json.loads(c.getresponse().read())["rolle"], "lesen")
        # Rolle ändern über die API des Datendienstes: Sitzungen des Kontos enden
        h = HB.Bearbeiter.__new__(HB.Bearbeiter)
        h.post_konten("/api/konten", {"aktion": "rolle", "name": "wechsel", "rolle": "inhalte"})
        self.assertEqual(K.rolle("wechsel"), "inhalte")
        self.assertEqual(self.anfrage(keks, "GET", "/dienst/api/status")[0], 401)
        K.loeschen("wechsel")


if __name__ == "__main__":
    unittest.main()
