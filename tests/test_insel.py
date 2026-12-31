# Inselbetrieb des Kompakt-Images (seit 0.98): eigenes WLAN ohne Router – Netzwerk-Modus und Wechsel ohne Aussperren,
# Zugangsdaten nur bei Einrichtung und Wiederherstellung am Bildschirm, QR-Inhalte, Zähler für „dreimal kurz Strom aus“,
# Uhrzeit vom Browser (nur nach Anmeldung mit passender Rolle), ausgesetzte Zeitpläne bei unbekannter Uhrzeit.
# Ohne WLAN-Hardware: nmcli, nft und die Uhr sind ersetzt – auf einem echten Pi ist der Funkteil ungetestet.
import gzip, http.client, importlib.util, json, os, queue, socket, struct, subprocess, sys, tempfile, threading, time, unittest, urllib.parse
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
BASIS = os.path.dirname(HIER)
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import api_system as AS          # noqa: E402
import api_v1 as V1              # noqa: E402
import kern as KERN              # noqa: E402
import kompakt as KOMPAKT        # noqa: E402
import layouts as L              # noqa: E402
import mcp as MCP                # noqa: E402
import mediathek as MT           # noqa: E402
import playlist as PLL           # noqa: E402
import rollen as R               # noqa: E402
import tvseite as TS             # noqa: E402
import verwaltung as V           # noqa: E402
from meldung import Meldung      # noqa: E402

_spec = importlib.util.spec_from_file_location("kompakt_werkzeug_insel", os.path.join(BASIS, "kompakt", "kompakt.py"))
KW = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(KW)
I = KW.I
INSEL = {"modus": "insel", "ssid": "Imbiss", "pw": "abcdefgh2345"}
HEIM = {"modus": "heimnetz", "ssid": "", "pw": ""}


def quelle(*teile):
    with open(os.path.join(BASIS, *teile), encoding="utf-8") as f:
        return f.read()


class Mit_Ordner(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.lauf, self.daten = os.path.join(self.t.name, "lauf"), os.path.join(self.t.name, "daten")
        os.mkdir(self.lauf), os.mkdir(self.daten)
        self.marke = os.path.join(self.t.name, "marke")
        for ziel, name, wert in ((KW, "DATEN", self.daten), (KW, "LAUF", self.lauf), (KW, "ROOT_UID", os.getuid()), (KW, "MARKE", self.marke),
                                 (KW, "ZUGANG", os.path.join(self.lauf, "zugang-zeigen")), (KOMPAKT, "LAUF", self.lauf),
                                 (KOMPAKT, "BROWSER_ZONE", os.path.join(self.daten, "browser-zone")), (KOMPAKT, "MARKE", self.marke)):
            p = mock.patch.object(ziel, name, wert)
            p.start()
            self.addCleanup(p.stop)
        with open(self.marke, "w") as f:
            f.write("0.98.0")
        self.sy = KW.System()
        self.addCleanup(os.close, self.sy.fd)

    def insel(self, uhr=""):
        I.oeffentlich(self.lauf, INSEL, True)
        if uhr:
            I.datei(os.path.join(self.lauf, "uhr"), uhr)


class Netzwerk(Mit_Ordner):
    def test_voreinstellung_heimnetz(self):
        self.assertEqual(I.netz_lesen(self.sy), HEIM)
        self.assertEqual(KOMPAKT.netz()["modus"], "heimnetz")
        for kaputt in ("{", "[]", '{"modus": "insel"}', '{"modus": "insel", "ssid": "x", "pw": "kurz"}'):
            self.sy.schreiben(I.NETZ, kaputt)
            self.assertEqual(I.netz_lesen(self.sy)["modus"], "heimnetz", kaputt)

    def test_speichern_nur_root_und_passwort_nie_oeffentlich(self):
        I.netz_schreiben(self.sy, INSEL)
        self.assertEqual(I.netz_lesen(self.sy), INSEL)
        self.assertEqual(os.stat(os.path.join(self.daten, ".system", I.NETZ)).st_mode & 0o777, 0o600)
        self.insel()
        self.assertNotIn(INSEL["pw"], open(os.path.join(self.lauf, "netz.json")).read())
        self.assertTrue(KOMPAKT.insel())
        self.assertNotIn(INSEL["pw"], json.dumps(AS.netz_info()))

    def test_passwort_zufaellig_mindestens_12(self):
        pws = {I.passwort(KW.PW_ZEICHEN) for _ in range(50)} | {AS.netz_info()["vorschlag"] for _ in range(50)}
        self.assertEqual(len(pws), 100)
        self.assertTrue(all(len(p) >= 12 and set(p) <= set(KW.PW_ZEICHEN) for p in pws))
        self.assertEqual(KW.PW_ZEICHEN, KOMPAKT.PW_ZEICHEN)
        for falsch in ("elfZeichen1", "", None, "ü" * 12, " leer am Rand ", "x" * 64):
            self.assertFalse(I.pw_ok(falsch), falsch)

    def test_nur_wpa2_und_kein_durchgang(self):
        befehle = []
        hs = KW.Hotspot()
        hs.insel, hs.ssid, hs.pw = True, "Imbiss", INSEL["pw"]
        ok = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch.object(KW, "lauf", side_effect=lambda *a, **k: (befehle.append((a, k)), ok)[1]), \
             mock.patch.object(KW.Hotspot, "wlan_da", return_value=True), mock.patch.object(KW.Hotspot, "vorbereiten"), \
             mock.patch("http.server.ThreadingHTTPServer", side_effect=OSError("kein Port 80 im Test")):
            hs.starten()
            hs.abschotten()
        neu = next(a for a, _ in befehle if a[:3] == ("nmcli", "connection", "add"))
        self.assertEqual(neu[neu.index("wifi-sec.proto") + 1], "rsn")
        self.assertEqual(neu[neu.index("wifi-sec.pairwise") + 1], "ccmp")
        nft = next(k["eingabe"] for a, k in befehle if a[0] == "nft")
        self.assertIn('iifname "wlan0" drop', nft)
        self.assertIn('oifname "wlan0" drop', nft)
        self.assertFalse(any("scan" in " ".join(a) for a, _ in befehle))        # im Inselbetrieb keine WLAN-Suche

    def test_ohne_sperre_kein_wlan(self):
        hs = KW.Hotspot()
        hs.an = True
        with mock.patch.object(KW, "lauf", return_value=subprocess.CompletedProcess([], 1, "", "")), \
             mock.patch("builtins.open", side_effect=OSError("nein")):
            hs.abschotten()
        self.assertFalse(hs.an)


class Attrappe:
    """Hotspot ohne Funk: startet, solange „geht“."""
    def __init__(self, geht=True):
        self.an, self.insel, self.ssid, self.pw, self.fehler, self.geht, self.gesperrt = False, False, "SignageCast-ab12", "", "", geht, 0

    def starten(self):
        self.an = self.geht

    def stoppen(self):
        self.an = False

    def abschotten(self):
        self.gesperrt += 1


class Wechsel(Mit_Ordner):
    def wechseln(self, hs, alt, w, adressen=(), verbunden=True, bekannt=False):
        with mock.patch.object(KW, "lauf", return_value=subprocess.CompletedProcess([], 0, "", "")), mock.patch.object(KW.time, "sleep"), \
             mock.patch.object(KW, "adressen", return_value=list(adressen)), mock.patch.object(KW, "wlan_verbinden", return_value=verbunden), \
             mock.patch.object(KW, "wlan_bekannt", return_value=bekannt):
            return KW.netz_wechseln(self.sy, hs, alt, w)

    def test_heimnetz_insel_und_zurueck(self):
        hs = Attrappe()
        modus, fehler = self.wechseln(hs, HEIM, dict(INSEL))
        self.assertEqual((modus, fehler, hs.an, hs.insel, hs.gesperrt), (INSEL, "", True, True, 1))
        self.assertEqual(I.netz_lesen(self.sy), INSEL)
        modus, fehler = self.wechseln(hs, INSEL, {"modus": "heimnetz", "wlan": "Zuhause", "wlan_pw": "geheim123"}, ["192.168.1.5"])
        self.assertEqual((modus, fehler, hs.an, hs.insel), (HEIM, "", False, False))
        self.assertEqual(I.netz_lesen(self.sy), HEIM)

    def test_heimnetz_nicht_erreichbar_insel_kommt_zurueck(self):
        I.netz_schreiben(self.sy, INSEL)
        for verbunden in (False, True):                  # falsches Passwort bzw. verbunden, aber nie eine Adresse
            hs = Attrappe()
            modus, fehler = self.wechseln(hs, INSEL, {"modus": "heimnetz", "wlan": "Zuhause", "wlan_pw": "falsch123"}, [], verbunden)
            self.assertEqual((modus, fehler, hs.an, hs.insel, hs.pw), (INSEL, "heimnetz_weg", True, True, INSEL["pw"]))
            self.assertEqual(I.netz_lesen(self.sy), INSEL)

    def test_insel_startet_nicht_heimnetz_bleibt(self):
        hs = Attrappe(geht=False)
        modus, fehler = self.wechseln(hs, HEIM, dict(INSEL))
        self.assertEqual((modus, fehler, hs.insel), (HEIM, "insel_start", False))
        self.assertEqual(I.netz_lesen(self.sy), HEIM)

    def test_anfragen_werden_geprueft(self):
        def frage(d, z, wlan=True, bekannt=False, adr=()):
            q = queue.Queue()
            with mock.patch.object(KW.os.path, "isdir", return_value=wlan), mock.patch.object(KW, "wlan_bekannt", return_value=bekannt), \
                 mock.patch.object(KW, "adressen", return_value=list(adr)):
                a = KW.anfrage(dict(d, art="netz"), z, None, q)
            return a.get("code", "ok"), q
        gut = {"modus": "insel", "ssid": "Imbiss", "pw": INSEL["pw"]}
        code, q = frage(gut, HEIM)
        self.assertEqual((code, q.qsize()), ("ok", 1))
        self.assertGreater(q.queue[0]["ab"], time.monotonic())                    # erst antworten, dann wechseln
        self.assertEqual(KW.anfrage(dict(gut, art="netz"), HEIM, None, q)["code"], "laeuft")
        self.assertEqual(frage(gut, HEIM, wlan=False)[0], "kein_wlan")
        self.assertEqual(frage(dict(gut, pw=""), HEIM)[0], "eingabe")             # nie ohne Passwort
        self.assertEqual(frage(dict(gut, pw="kurz"), HEIM)[0], "eingabe")
        self.assertEqual(frage(dict(gut, pw=""), INSEL)[1].queue[0]["pw"], INSEL["pw"])     # leer = unverändert
        self.assertEqual(frage({"modus": "heimnetz"}, INSEL)[0], "kein_weg")      # sonst wäre niemand mehr verbunden
        self.assertEqual(frage({"modus": "heimnetz"}, INSEL, adr=["192.168.1.5"])[0], "ok")
        self.assertEqual(frage({"modus": "heimnetz"}, INSEL, bekannt=True)[0], "ok")
        self.assertEqual(frage({"modus": "heimnetz"}, HEIM)[0], "eingabe")

    def test_verwaltung_nur_mit_rolle_verwalten(self):
        for rolle, darf in (("verwalten", True), ("inhalte", False), ("lesen", False)):
            self.assertEqual(R.erlaubt(rolle, "POST", "/api/kompakt/netzwerk", b"{}"), darf, rolle)
        with mock.patch.object(KOMPAKT, "bote", return_value={"ok": True}) as b:
            self.assertEqual(AS.netz_setzen({"modus": "insel", "ssid": "Imbiss", "passwort": INSEL["pw"]}), {})
            self.assertEqual(b.call_args[0][0]["pw"], INSEL["pw"])
        for d, code in (({"modus": "insel", "ssid": "", "passwort": INSEL["pw"]}, "netz_ssid"), ({"modus": "insel", "ssid": "x"}, "netz_passwort"),
                        ({"modus": "x"}, "netz_eingabe")):
            with self.assertRaises(Meldung) as f:
                AS.netz_setzen(d)
            self.assertEqual(f.exception.code, code)
        with self.assertRaises(Meldung) as f:                                      # root-Werkzeug läuft nicht
            AS.netz_setzen({"modus": "insel", "ssid": "Imbiss", "passwort": INSEL["pw"]})
        self.assertEqual(f.exception.code, "netz_werkzeug")

    def test_mcp_und_api_nur_lesen(self):
        self.insel("browser")
        antworten = {"/api/kompakt": AS.kompakt_info, "/api/kompakt/netzwerk": AS.netz_info}
        with mock.patch.object(MCP, "get", side_effect=lambda p, *a: antworten[p]()):
            a = MCP.w_get_server_settings({})
        self.assertEqual((a["network_mode"], a["own_wifi_name"], a["clock_status"]), ("own_wifi", "Imbiss", "browser"))
        self.assertIn(("GET", "/server", "get_server_settings", False), [tuple(r) for r in V1.ROUTEN])
        for name, w in MCP.WERKZEUGE.items():
            felder = set((w[2].get("properties") or {}))
            self.assertFalse(felder & {"network_mode", "own_wifi_password", "clock", "clock_status"}, name)
        self.assertNotIn('post("/api/kompakt/netzwerk"', quelle("app", "mcp.py"))
        self.assertNotIn("/verwaltung/uhr", quelle("app", "mcp.py") + quelle("app", "api_v1.py"))


class Bildschirm(Mit_Ordner):
    def test_qr_inhalte(self):
        self.assertEqual(I.wlan_text("Imbiss", INSEL["pw"]), "WIFI:T:WPA;S:Imbiss;P:abcdefgh2345;;")
        self.assertEqual(I.wlan_text('A;B,"C":\\', "p;w"), 'WIFI:T:WPA;S:A\\;B\\,\\"C\\"\\:\\\\;P:p\\;w;;')
        texte = []
        with mock.patch.object(I, "qr_matrix", side_effect=lambda t, *a: (texte.append(t), [[True] * 33] * 33)[1]):
            text = I.zugangsbild("Imbiss", INSEL["pw"], ("   Benutzer",), (120, 33))
            self.assertIn(I.HALB, text)
            I.zugangsbild("Imbiss", INSEL["pw"], ("   Benutzer",), (120, 33))
            self.assertEqual(len(texte), 2)                       # der Wächter fragt alle 5 s: nicht jedes Mal neu rechnen
            gross = I.zugangsbild("Imbiss", INSEL["pw"], (), (240, 67))     # 4K-Konsole: ganze Zellen
            self.assertIn("\033[30;40m  ", gross)
            self.assertNotIn(I.HALB, gross)
            self.assertNotIn(I.HALB, I.zugangsbild("Imbiss", INSEL["pw"], (), (120, 33), (), False))   # Schrift fehlt
            schmal = I.zugangsbild("Imbiss", INSEL["pw"], (), (60, 20))
        self.assertEqual(texte[:2], ["WIFI:T:WPA;S:Imbiss;P:abcdefgh2345;;", "http://10.42.0.1"])
        self.assertIn(INSEL["pw"], text)
        self.assertIn(INSEL["pw"], schmal)                        # passt der QR-Code nicht: Klarschrift
        self.assertNotIn(I.HALB, schmal)
        self.assertLessEqual(text.count("\n"), 33)

    def test_qr_punkte_richtig_herum(self):
        """Zwei Punkte je Zelle: oben = Vordergrund, unten = Hintergrund; dunkle Punkte schwarz."""
        self.assertEqual(I.qr_zeilen([[True, False], [False, True]], False), [f"\033[30;47m{I.HALB}\033[37;40m{I.HALB}\033[0m"])
        self.assertEqual(I.qr_zeilen([[True, False]], True), ["\033[30;40m  \033[30;47m  \033[0m"])

    def test_ohne_qrencode_klarschrift(self):
        with mock.patch.object(I.subprocess, "run", side_effect=FileNotFoundError()):
            self.assertEqual(I.qr_matrix("x"), [])
            I.zugangsbild.cache_clear()
            text = I.zugangsbild("Imbiss", INSEL["pw"], (), (120, 33))
        self.assertNotIn(I.HALB, text)
        self.assertIn(INSEL["pw"], text)

    def test_passwort_nicht_in_der_befehlszeile_von_qrencode(self):
        r = subprocess.CompletedProcess([], 0, b"##  \n  ##\n", b"")
        with mock.patch.object(I.subprocess, "run", return_value=r) as run:
            self.assertEqual(I.qr_matrix("geheim"), [[True, False], [False, True]])
        self.assertNotIn("geheim", run.call_args[0][0])

    def test_schrift(self):
        q, z = os.path.join(self.t.name, "s.gz"), os.path.join(self.t.name, "s")
        kopf = struct.pack("<8I", 0x864AB572, 0, 32, 1, 2, 4, 4, 8)
        with gzip.open(q, "wb") as f:
            f.write(kopf + b"\x11" * 8 + b"A\xff" + I.HALB.encode() + b"\xff")
        self.assertTrue(I.schrift_mit_halbblock(q, z))
        with open(z, "rb") as f:
            self.assertEqual(f.read()[32:40], b"\x11\x11\x11\x11\xff\xff\x00\x00")
        self.assertFalse(I.schrift_mit_halbblock(self.marke, z))

    def test_im_betrieb_keine_zugangsdaten(self):
        hs = Attrappe()
        hs.an, hs.ssid, hs.pw = True, "Imbiss", INSEL["pw"]
        self.sy.schreiben("startpasswort", "StartGeheim123")
        with mock.patch.object(KW, "adressen", return_value=[]), mock.patch.object(I, "konsolengroesse", return_value=(0, 0)), \
             mock.patch.object(KW, "halbschrift", return_value=False):
            betrieb, einrichtung = KW.inselbildschirm(self.sy, hs, False), KW.inselbildschirm(self.sy, hs, True)
        for geheim in (INSEL["pw"], "StartGeheim123", "Imbiss"):
            self.assertNotIn(geheim, betrieb)
            self.assertIn(geheim, einrichtung)

    def test_einrichtung_fertig_wird_erkannt(self):
        cfg = os.path.join(self.daten, "config")
        os.mkdir(cfg)
        with mock.patch.object(KW, "CONFIG", cfg):
            self.assertFalse(KW.eingerichtet())
            for d, soll in (({"assistent_fertig": True}, True), ({"assistent_fertig": False}, False), ([], False)):
                with open(os.path.join(cfg, "einstellungen.json"), "w") as f:
                    json.dump(d, f)
                self.assertEqual(KW.eingerichtet(), soll)

    def test_bild_am_hdmi_macht_platz(self):
        spec = importlib.util.spec_from_file_location("hdmi_insel", os.path.join(BASIS, "render", "hdmi.py"))
        H = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(H)
        werte = {"hdmi.json": {"pfad": "/anzeige/x/"}, "e": {"assistent_fertig": True}}
        with mock.patch.object(H, "lesen", side_effect=lambda p: werte["hdmi.json" if p.endswith("hdmi.json") else "e"]), \
             mock.patch.object(H, "ZUGANG", KW.ZUGANG):
            self.assertTrue(H.soll()[0])
            fenster = {"bis": 0.0}
            self.assertTrue(KW.zugang_fenster(fenster, 100.0, neu=True))
            self.assertIsNone(H.soll()[0])
            self.assertTrue(KW.zugang_fenster(fenster, 100.0 + 599))
            self.assertFalse(KW.zugang_fenster(fenster, 100.0 + 600))              # nach 10 Minuten wieder der Kanal
            self.assertTrue(H.soll()[0])


class Startseite(unittest.TestCase):
    def test_handy_bleibt_nach_weiter_im_wlan(self):
        s = I.Startseite()
        for pfad in ("/generate_204", "/hotspot-detect.html"):
            status, kopf, _ = s.antwort(pfad, "10.42.0.7")
            self.assertEqual((status, kopf["Location"]), (302, "http://10.42.0.1/"))
        self.assertIn(b"/weiter", s.antwort("/", "10.42.0.7")[2])
        self.assertIn(b"https://10.42.0.1:19090", s.antwort("/weiter", "10.42.0.7")[2])
        self.assertEqual(s.antwort("/generate_204", "10.42.0.7")[0], 204)
        self.assertIn(b"Success", s.antwort("/hotspot-detect.html", "10.42.0.7")[2])
        self.assertEqual(s.antwort("/generate_204", "10.42.0.8")[0], 302)          # jedes Handy für sich

    def test_wahl_im_einrichtungs_hotspot(self):
        """„Ohne Router betreiben“ behält Name und Passwort – das Handy bleibt verbunden; danach die Startseite."""
        hs = KW.Hotspot()
        server = {}
        from http.server import ThreadingHTTPServer as Echt

        def lokal(adresse, klasse):
            server["s"] = Echt(("127.0.0.1", 0), klasse)
            return server["s"]
        gewaehlt = []
        hs.waehlen = lambda: gewaehlt.append((hs.ssid, hs.pw))
        ok = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch.object(KW, "lauf", return_value=ok), mock.patch.object(KW.Hotspot, "wlan_da", return_value=True), \
             mock.patch.object(KW.Hotspot, "vorbereiten"), mock.patch("http.server.ThreadingHTTPServer", side_effect=lokal):
            hs.starten()
            self.addCleanup(server["s"].server_close)
            self.addCleanup(server["s"].shutdown)

            def anfrage(methode, pfad="/", inhalt=None):
                c = http.client.HTTPConnection("127.0.0.1", server["s"].server_address[1], timeout=5)
                c.request(methode, pfad, inhalt)
                r = c.getresponse()
                text = r.read().decode()
                c.close()
                return r.status, text
            self.assertGreaterEqual(len(hs.pw), 12)
            text = anfrage("GET")[1]
            self.assertIn("Mit meinem WLAN verbinden", text)
            self.assertIn("Ohne Router betreiben", text)
            text = anfrage("POST", "/", "insel=1")[1]
            self.assertEqual(gewaehlt, [(hs.ssid, hs.pw)])
            self.assertIn(hs.pw, text)
            hs.insel = True
            self.assertEqual(anfrage("GET", "/generate_204")[0], 302)
            self.assertNotIn(hs.pw, anfrage("GET")[1])
            self.assertNotIn(hs.pw, anfrage("POST", "/", "insel=1")[1])
            self.assertEqual(len(gewaehlt), 1)


class Wiederherstellung(Mit_Ordner):
    def test_drei_kurze_starts_dann_zeigen(self):
        self.assertEqual([I.start_zaehlen(self.sy) for _ in range(5)], [False, False, False, True, True])
        I.zaehler_zurueck(self.sy)
        self.assertFalse(I.start_zaehlen(self.sy))

    def test_langer_start_setzt_zurueck(self):
        I.start_zaehlen(self.sy), I.start_zaehlen(self.sy)
        I.zaehler_zurueck(self.sy)                          # dieser Start lief 60 s (oder wurde sauber beendet)
        self.assertEqual([I.start_zaehlen(self.sy) for _ in range(4)], [False, False, False, True])

    def test_ein_schreibvorgang_je_start_und_einer_zum_zuruecksetzen(self):
        with mock.patch.object(self.sy, "schreiben", wraps=self.sy.schreiben) as w:
            I.start_zaehlen(self.sy)
            self.assertEqual(w.call_count, 1)
            I.zaehler_zurueck(self.sy)
            I.zaehler_zurueck(self.sy)
            self.assertEqual(w.call_count, 2)
        self.assertLessEqual(len(self.sy.lesen(I.ZAEHLER)), 2)

    def test_kaputter_zaehler(self):
        self.sy.schreiben(I.ZAEHLER, "x")
        self.assertFalse(I.start_zaehlen(self.sy))

    def starten(self):
        with mock.patch.multiple(KW, zu_klein=lambda: None, karte=lambda: ("/dev/x", 5, ""), datenpartition=mock.DEFAULT, uhr_vorstellen=mock.DEFAULT,
                                 root_ordner=mock.DEFAULT, lauf=mock.DEFAULT, hostname_setzen=mock.DEFAULT, shadow_einspielen=mock.DEFAULT,
                                 nm_einbinden=mock.DEFAULT, ab_auswerten=mock.DEFAULT, startpasswort=mock.DEFAULT, System=lambda: self.sy) as m:
            m["root_ordner"].side_effect = lambda p: os.open(self.daten, os.O_RDONLY)
            KW.start()

    def test_start_nur_im_inselbetrieb(self):
        """Heimnetz: kein Zähler, kein Schreibvorgang, keine Marke – wie vor 0.98."""
        for _ in range(5):
            self.starten()
        self.assertIsNone(self.sy.lesen(I.ZAEHLER))
        self.assertFalse(os.path.exists(KW.ZUGANG))
        I.netz_schreiben(self.sy, INSEL)
        for _ in range(3):
            self.starten()
            self.assertFalse(os.path.exists(KW.ZUGANG))
        self.starten()
        self.assertTrue(os.path.exists(KW.ZUGANG))
        self.assertTrue(KOMPAKT.insel())


class Uhr(Mit_Ordner):
    def setUp(self):
        super().setUp()
        self.gestellt = []
        for p in (mock.patch.object(I.time, "clock_settime", side_effect=lambda u, t: self.gestellt.append(t)), mock.patch.object(I, "rtc_schreiben"),
                  mock.patch.object(I, "NTP_MARKE", os.path.join(self.t.name, "ntp")), mock.patch.object(I, "rtc_lesen", side_effect=lambda: self.rtc)):
            p.start()
            self.addCleanup(p.stop)
        self.rtc = None
        self.uhr = I.Uhr(self.sy, self.lauf, 1_700_000_000)

    def test_quellen(self):
        self.uhr.pruefen()
        self.assertEqual(self.uhr.quelle(), "")
        self.sy.schreiben("uhr", "1800000000")
        for falsch in (5, 1_799_990_000, 1_600_000_000):                           # ohne Batterie: 1970, oder hinter dem Stand
            self.rtc = falsch
            self.uhr.pruefen()
            self.assertEqual((self.uhr.quelle(), self.gestellt), ("", []), falsch)
        self.rtc = 1_800_000_100
        self.uhr.pruefen()
        self.assertEqual((self.uhr.quelle(), self.gestellt), ("rtc", [1_800_000_100]))
        open(I.NTP_MARKE, "w").close()
        self.uhr.pruefen()
        self.assertEqual(self.uhr.quelle(), "ntp")

    def test_browser_nur_bei_unbekannter_zeit(self):
        t = 1_800_000_000
        for falsch in ("x", None, True, 5, 1_600_000_000, 5e12, float("nan")):
            self.assertFalse(self.uhr.stellen(falsch, False), falsch)
        self.assertTrue(self.uhr.stellen(t, False))
        self.assertEqual((self.uhr.quelle(), self.sy.lesen("uhr")), ("browser", str(t)))
        self.assertFalse(self.uhr.stellen(t + 9999, False))                        # verlässlich: nicht überschreiben
        self.assertEqual(self.gestellt, [t])
        self.assertTrue(self.uhr.stellen(t + 9999, True))                          # nur mit dem Knopf
        self.assertEqual(self.gestellt, [t, t + 9999])

    def test_im_heimnetz_nie(self):
        q = queue.Queue()
        d = {"art": "uhr", "ts": 1_800_000_000, "knopf": True}
        self.assertEqual(KW.anfrage(d, HEIM, self.uhr, q), {"ok": True, "gestellt": False})
        self.assertEqual(KW.anfrage(d, INSEL, self.uhr, q), {"ok": True, "gestellt": True})
        with mock.patch.object(KOMPAKT, "bote") as b:
            self.assertFalse(KOMPAKT.uhr_vom_browser(1.8e12, "Europe/Berlin"))
            b.assert_not_called()

    def test_bote_nur_fuer_den_dienst(self):
        pfad = os.path.join(self.lauf, "bote")
        b = I.Bote(pfad, os.getuid(), lambda d: {"ok": True, "echo": d.get("art")})
        self.assertEqual(KOMPAKT.bote({"art": "x"}), {"ok": True, "echo": "x"})
        self.assertEqual(os.stat(pfad).st_mode & 0o777, 0o600)
        b.erlaubt = {os.getuid() + 1}
        self.assertIsNone(KOMPAKT.bote({"art": "x"}))
        b.erlaubt = {os.getuid()}
        with socket.socket(socket.AF_UNIX) as s:                                   # kaputte Anfrage hält ihn nicht an
            s.connect(pfad)
            s.sendall(b"kein json\n")
        self.assertEqual(KOMPAKT.bote({"art": "y"})["echo"], "y")
        b.s.close()

    def test_zeitzone_vom_browser(self):
        self.insel()
        with mock.patch.object(KOMPAKT, "bote", return_value={"ok": True, "gestellt": True}):
            for zone, soll in (("../../etc/passwd", ""), ("Europe/Nirgendwo", ""), ("Europe/Berlin", "Europe/Berlin")):
                self.assertTrue(KOMPAKT.uhr_vom_browser(1.8e12, zone))
                self.assertEqual(KOMPAKT.browser_zone(), soll)
        self.assertEqual(TS.auto_zeitzone(), "Europe/Berlin")
        I.oeffentlich(self.lauf, HEIM, True)
        with mock.patch.object(TS, "system_zeitzone", return_value="Europe/Paris"):
            self.assertEqual(TS.auto_zeitzone(), "Europe/Paris")                   # Heimnetz: wie bisher

    def anmelden(self, rolle, **felder):
        """POST /anmelden mit richtigem Passwort; liefert die Anfragen an das root-Werkzeug und die Sitzungen dabei."""
        srv = V.Server(("127.0.0.1", 0), V.Bearbeiter)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        gesendet = []

        def bote(a, zeit=5):
            gesendet.append((a, len(V.sitzungen)))
            return {"ok": True, "gestellt": True}
        V.sitzungen.clear()
        try:
            with mock.patch.object(KOMPAKT, "bote", side_effect=bote), mock.patch.object(V.K, "pruefen", side_effect=lambda n, p: "anna" if p == "richtig" else None), \
                 mock.patch.object(V.K, "rechte", return_value=(rolle, [], [])), mock.patch.object(V.time, "sleep"), \
                 mock.patch.object(V.ZG, "bremse"), mock.patch.object(TS, "zeitzone_setzen"):
                c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
                c.request("POST", "/anmelden", urllib.parse.urlencode(felder), {"Content-Type": "application/x-www-form-urlencoded"})
                r = c.getresponse()
                r.read()
                cookie = (r.headers.get("Set-Cookie") or "").split(";")[0]
                knopf = None
                if cookie:
                    c.request("POST", "/verwaltung/uhr", json.dumps({"uhr": 1.8e12, "zone": "UTC"}), {"Cookie": cookie, "X-SignageCast": "1"})
                    knopf = json.loads(c.getresponse().read())["ok"]
                c.request("POST", "/verwaltung/uhr", json.dumps({"uhr": 1.8e12}), {"X-SignageCast": "1"})
                ohne = c.getresponse()
                ohne.read()
                self.assertEqual(ohne.status, 401)
                c.close()
            return r.status, gesendet, knopf
        finally:
            srv.shutdown()
            srv.server_close()
            V.sitzungen.clear()

    def test_anmeldung_stellt_die_uhr(self):
        self.insel()
        felder = {"name": "anna", "passwort": "richtig", "uhr": "1800000000000", "zone": "UTC"}
        for rolle in ("verwalten", "inhalte"):
            status, gesendet, knopf = self.anmelden(rolle, **felder)
            self.assertEqual((status, len(gesendet), knopf), (303, 2, True), rolle)
            self.assertAlmostEqual(gesendet[0][0]["ts"], 1_800_000_000, delta=5)
            self.assertEqual((gesendet[0][0]["knopf"], gesendet[0][1]), (False, 0))    # vor der Sitzung gestellt
            self.assertTrue(gesendet[1][0]["knopf"])
        self.assertEqual(self.anmelden("lesen", **felder), (303, [], False))           # „Nur lesen“ nie
        self.assertEqual(self.anmelden("verwalten", **dict(felder, passwort="falsch"))[:2], (401, []))
        status, gesendet, _ = self.anmelden("verwalten", name="anna", passwort="richtig")   # Browser ohne Skript
        self.assertEqual((status, len(gesendet)), (303, 1))                            # nur der Knopf

    def test_verlaesslich_wird_nicht_ueberschrieben(self):
        for q in ("ntp", "rtc", "browser"):
            self.insel(q)
            _, gesendet, _ = self.anmelden("verwalten", name="anna", passwort="richtig", uhr="1800000000000", zone="UTC")
            self.assertEqual([a["knopf"] for a, _ in gesendet], [True], q)

    def test_felder_nur_im_inselbetrieb(self):
        self.assertNotIn("anmeldung.js", V.anmeldeseite())
        self.assertNotIn("{UHR}", V.anmeldeseite())
        self.insel()
        self.assertIn("anmeldung.js", V.anmeldeseite())

    def test_pult_stellt_vor_der_sitzung(self):
        q = quelle("app", "webhook.py")
        teil = q[q.index('if pfad == "/pult/anmelden"'):q.index('if pfad == "/pult/info"')]
        self.assertLess(teil.index("if not z:"), teil.index("uhr_vom_browser"))
        self.assertLess(teil.index("uhr_vom_browser"), teil.index("pult_sitzungen[token] ="))


class Zeitplaene(Mit_Ordner):
    LAYOUTS = [{"id": "standard", "elemente": []}, {"id": "abend", "elemente": []}, {"id": "zwei", "elemente": []}]

    def setUp(self):
        super().setUp()
        p = mock.patch.object(L, "UHR_UNBEKANNT", KOMPAKT.uhr_unbekannt)
        p.start()
        self.addCleanup(p.stop)

    def layout(self, **t):
        return KERN.layout_fuer(dict({"id": "tvinsel", "layout": "standard"}, **t), self.LAYOUTS)["id"]

    def test_ausgesetzt_und_nach_dem_stellen_wieder_da(self):
        plan = {"zeitplan": [{"von": "00:00", "bis": "23:59", "layout": "abend"}, {"von": "23:59", "bis": "00:00", "layout": "abend"}]}
        karussell = {"karussell": {"aktiv": True, "minuten": 1, "layouts": ["abend", "zwei"]}}
        e = {"ab": "2020-01-01", "bis": "2099-01-01"}
        jetzt = "2026-12-31T20:00"
        self.assertEqual(self.layout(**plan), "abend")                             # Heimnetz: wie bisher
        self.insel()
        self.assertTrue(KOMPAKT.uhr_unbekannt())
        self.assertEqual((self.layout(**plan), self.layout(**karussell)), ("standard", "standard"))
        self.assertFalse(L.im_zeitraum(e, jetzt))
        self.assertTrue(L.im_zeitraum({}, jetzt))                                  # ohne Zeitraum immer
        self.assertFalse(PLL.laeuft({"tage": [0, 1, 2, 3, 4, 5, 6]}))
        self.assertTrue(PLL.laeuft({}))
        self.assertNotEqual(MT.status(e, jetzt)[0], "abgelaufen")                  # Anzeige in der Mediathek bleibt richtig
        self.insel("browser")
        self.assertFalse(KOMPAKT.uhr_unbekannt())
        self.assertEqual(self.layout(**plan), "abend")
        self.assertIn(self.layout(**karussell), ("abend", "zwei"))
        self.assertTrue(L.im_zeitraum(e, jetzt))
        self.assertTrue(PLL.laeuft({"tage": [0, 1, 2, 3, 4, 5, 6]}))

    def test_tv_seite(self):
        tv = KERN.einst()["fernseher"][0]["id"]
        self.assertNotIn("ohne_uhr", TS.tv_daten(tv))                              # Heimnetz und andere Installationen: unverändert
        self.insel()
        d = TS.tv_daten(tv)
        self.assertEqual((d["ohne_uhr"], d["einspieler"], d["tageszeit"]), (True, [], "tag"))
        self.insel("rtc")
        self.assertNotIn("ohne_uhr", TS.tv_daten(tv))
        s = quelle("www", "seite.js")
        self.assertIn("if (daten.ohne_uhr) return false;", s)
        self.assertIn('["uhr", "datum", "countdown"].includes(e.typ)', s)

    def test_hinweise(self):
        e = KERN.einst()
        with mock.patch.object(KOMPAKT.ZEIT, "host_synchronisiert", return_value=False):
            self.assertIn("uhrzeit", [w["key"] for w in AS.todo_warnungen(e)])
            self.insel()
            self.assertFalse(KOMPAKT.uhr_abgeglichen())
            self.assertNotIn("uhrzeit", [w["key"] for w in AS.todo_warnungen(e)])       # eigener Hinweis oben statt „Zu erledigen“
            self.insel("browser")
            self.assertTrue(KOMPAKT.uhr_abgeglichen())
        for sprache, text in (("de", "Uhrzeit unbekannt – sie wird bei der nächsten Anmeldung übernommen"), ("en", "Time unknown")):
            self.assertIn(text, quelle("cockpit", "signagecast", f"texte-{sprache}.js"))
        self.assertIn("<= 120", quelle("cockpit", "signagecast", "gemeinsam.js"))  # Hinweis erst ab 2 Minuten Abweichung


class Skripte(unittest.TestCase):
    def test_paket_nur_auf_dem_kompakt_image(self):
        s = quelle("installieren.sh")
        self.assertEqual(s.count("qrencode >/dev/null || apt-get"), 1)
        self.assertLess(s.index("if [ -f /usr/lib/signagecast-kompakt/kompakt ]; then"), s.index("command -v qrencode"))
        self.assertIn("qrencode", quelle("kompakt", "bauen.sh"))

    def test_kein_festes_passwort(self):
        for d in ("kompakt.py", "insel.py", "bauen.sh"):
            self.assertNotRegex(quelle("kompakt", d), r"""(wifi-sec\.psk"?[, ]+["'][^"']|\bpw *= *["'][^"']{4,}["'])""", d)


if __name__ == "__main__":
    unittest.main()
