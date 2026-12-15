# Kompakt-Image für Raspberry Pi 4/5 (seit 0.86): Erkennung, Streammodus, Hostname, Uhrzeit ohne Echtzeituhr,
# Unterspannung/Drosselung, Vorrang für die Anzeige, A/B-Werkzeug (autoboot.txt, Modellprüfung, Ordner nur für root,
# Status ohne Link-Verfolgung, Rückkehr der Daten nach misslungenem Update), Image ohne Geheimnisse.
import importlib.util, json, os, re, subprocess, sys, tempfile, unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
BASIS = os.path.dirname(HIER)
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import api_system as AS          # noqa: E402
import einstellungen as E        # noqa: E402
import kompakt as KOMPAKT        # noqa: E402
import mcp as MCP                # noqa: E402
import api_v1 as V1              # noqa: E402
import player as PL              # noqa: E402
from meldung import Meldung      # noqa: E402

_spec = importlib.util.spec_from_file_location("kompakt_werkzeug", os.path.join(BASIS, "kompakt", "kompakt.py"))
KW = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(KW)


class Erkennung(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.marke = os.path.join(self.t.name, "kompakt")
        self.p = mock.patch.object(KOMPAKT, "MARKE", self.marke)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.t.cleanup()

    def test_nur_mit_marke(self):
        self.assertFalse(KOMPAKT.aktiv())
        self.assertEqual(KOMPAKT.hintergrund(["nice", "-n", "19", "ffmpeg"]), ["nice", "-n", "19", "ffmpeg"])   # sonst wie bisher
        self.assertTrue(KOMPAKT.uhr_abgeglichen())
        open(self.marke, "w").write("0.86.0")
        self.assertTrue(KOMPAKT.aktiv())

    def test_hintergrund_ein_kern_niedrigste_prioritaet_speichergrenze(self):
        open(self.marke, "w").write("x")
        with mock.patch.object(KOMPAKT.os, "cpu_count", return_value=4):
            b = KOMPAKT.hintergrund(["nice", "-n", "19", "ffmpeg", "-i", "x"])
        self.assertEqual(b[:9], ["taskset", "-c", "3", "nice", "-n", "19", "ionice", "-c", "3"])
        self.assertEqual(b[9], "prlimit")
        self.assertTrue(b[10].startswith("--as="))
        self.assertEqual(b[11:], ["--", "ffmpeg", "-i", "x"])              # das alte nice fällt weg (nicht doppelt)

    def test_umwandlung_auf_dem_kompakt_image(self):
        """Die Videoumwandlung läuft auf einem Kern, x264 mit einem Thread – sonst unverändert."""
        import mediathek as MT
        aufrufe = []

        class Halt(Exception):
            pass

        def popen(befehl, **k):
            aufrufe.append(befehl)
            raise Halt()
        u = MT.Umwandler.__new__(MT.Umwandler)
        for an in (False, True):
            if an:
                open(self.marke, "w").write("x")
            with mock.patch.object(MT.subprocess, "Popen", popen), self.assertRaises(Halt):
                u._umwandeln({"roh": "/x.mov", "dauer": 10}, "/y.mp4")
        alt, neu = aufrufe
        self.assertEqual(alt[:3], ["nice", "-n", "19"])
        self.assertEqual(alt[alt.index("-x264-params") - 1], "2")
        self.assertEqual(neu[0], "taskset")
        self.assertEqual(neu[neu.index("-x264-params") - 1], "1")
        self.assertIn("ionice", neu)

    def test_drosselung(self):
        d = os.path.join(self.t.name, "get_throttled")
        with mock.patch.object(KOMPAKT, "DROSSEL", d):
            self.assertIsNone(KOMPAKT.drosselung())                   # kein Pi
            open(d, "w").write("0\n")
            self.assertEqual((KOMPAKT.drosselung()["jetzt"], KOMPAKT.drosselung()["seit_start"]), ([], []))
            open(d, "w").write("50005\n")                              # Unterspannung + gedrosselt, jetzt und seit dem Start
            x = KOMPAKT.drosselung()
            self.assertEqual(x["jetzt"], ["unterspannung", "gedrosselt"])
            self.assertEqual(x["seit_start"], ["unterspannung", "gedrosselt"])
            open(d, "w").write("80000")                                # nur früher: Temperaturgrenze
            self.assertEqual((KOMPAKT.drosselung()["jetzt"], KOMPAKT.drosselung()["seit_start"]), ([], ["temperaturgrenze"]))

    def test_zeitplaene_bleiben_bis_zum_uhrabgleich(self):
        open(self.marke, "w").write("x")
        plan = os.path.join(self.t.name, "plan.json")
        with mock.patch.object(KOMPAKT, "PLAN_UHR", plan):
            with mock.patch.object(KOMPAKT.ZEIT, "host_synchronisiert", return_value=True):
                KOMPAKT.plan_merken()
                gemerkt = json.load(open(plan))["uhrzeit"]
                json.dump({"uhrzeit": "07:15"}, open(plan, "w"))
                self.assertEqual(KOMPAKT.plan_uhrzeit(0), KOMPAKT.time.strftime("%H:%M", KOMPAKT.time.localtime(0)))   # echte Uhr
            with mock.patch.object(KOMPAKT.ZEIT, "host_synchronisiert", return_value=False):
                self.assertFalse(KOMPAKT.uhr_abgeglichen())
                self.assertEqual(KOMPAKT.plan_uhrzeit(), "07:15")       # zuletzt gültige Uhrzeit
                KOMPAKT.plan_merken()                                    # ohne Abgleich nichts merken
                self.assertEqual(json.load(open(plan))["uhrzeit"], "07:15")
        self.assertRegex(gemerkt, r"^\d\d:\d\d$")

    def test_hostname(self):
        for gut in ("signagecast", "praxis-1", "a", "x" * 63):
            self.assertTrue(KOMPAKT.hostname_ok(gut), gut)
        for schlecht in ("", "-a", "a-", "A", "a_b", "a.b", "x" * 64, "ä", None, 5):
            self.assertFalse(KOMPAKT.hostname_ok(schlecht), schlecht)


class Streammodus(unittest.TestCase):
    def test_standard_an_ausser_kompakt(self):
        self.assertTrue(E.STANDARD["streammodus"])                     # Testrechner ist kein Kompakt-Image
        self.assertFalse(E.pruefen({"streammodus": False})["streammodus"])
        self.assertTrue(E.pruefen({"streammodus": 1})["streammodus"])

    def test_aus_heisst_direktmodus(self):
        g = {"id": "0011aabb", "modell": "pi45", "anzeige_modus": "stream"}
        with mock.patch.object(PL, "STREAMMODUS", lambda: True):
            self.assertEqual(PL.modus_fuer(g, {}), "stream")
        with mock.patch.object(PL, "STREAMMODUS", lambda: False):
            self.assertEqual(PL.modus_fuer(g, {}), "direkt")
            self.assertEqual(PL.modus_fuer(dict(g, modell="pi3"), {}), "stream")       # Pi 3 kann nur den Stream (Doku)
            self.assertEqual(PL.modus_fuer(dict(g, anzeige_modus="direkt"), {}), "direkt")

    def test_ereignis_hardware(self):
        self.assertTrue(E.STANDARD["benachrichtigung"]["ereignisse"]["hardware"])
        import benachrichtigung as BN
        for s in ("de", "en"):
            self.assertIn("pi_strom", BN.TEXTE[s])
            self.assertIn("pi_strom_vorbei", BN.TEXTE[s])
            self.assertEqual(len(BN.texte_drossel(s, ["unterspannung", "gedrosselt"])), 2)


class Verwaltung(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.p = mock.patch.multiple(AS, UPDATE_ANFRAGE=os.path.join(self.t.name, "update-anfrage"),
                                     HOSTNAME_WUNSCH=os.path.join(self.t.name, "hostname-wunsch"),
                                     STREAM_MARKE=os.path.join(self.t.name, "stream-an"))
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.t.cleanup()

    def test_ausserhalb_abgelehnt(self):
        with self.assertRaises(Meldung) as f:
            AS.kompakt_setzen({"hostname": "praxis"})
        self.assertEqual(f.exception.code, "kompakt_nein")
        self.assertFalse(AS.kompakt_info()["kompakt"])
        with self.assertRaises(Meldung) as f:
            AS.update_anfragen("kompakt")                              # Aktion gibt es nur auf dem Kompakt-Image
        self.assertIn(f.exception.code, ("upd_aktion", "upd_container"))

    def test_hostname_und_stream(self):
        with mock.patch.object(AS.KOMPAKT, "aktiv", return_value=True), mock.patch.object(AS, "updates_moeglich", return_value=True), \
                mock.patch.object(AS, "update_status", return_value={}), mock.patch.object(AS.E, "speichern", side_effect=lambda e: e):
            for schlecht in ("Praxis 1", "-x", "a" * 64, ""):
                with self.assertRaises(Meldung) as f:
                    AS.kompakt_setzen({"hostname": schlecht})
                self.assertEqual(f.exception.code, "kompakt_hostname")
            with self.assertRaises(Meldung) as f:
                AS.kompakt_setzen({"streammodus": "ja"})
            self.assertEqual(f.exception.code, "kompakt_stream")
            with self.assertRaises(Meldung):
                AS.kompakt_setzen({})
            vorher = AS.einst().get("streammodus")
            try:
                AS.kompakt_setzen({"hostname": "praxis-empfang", "streammodus": True})
                self.assertEqual(open(AS.HOSTNAME_WUNSCH).read(), "praxis-empfang")
                self.assertTrue(os.path.exists(AS.STREAM_MARKE))
                self.assertEqual(open(AS.UPDATE_ANFRAGE).read(), "kompakt")
                os.unlink(AS.UPDATE_ANFRAGE)
                AS.kompakt_setzen({"streammodus": False})
                self.assertFalse(os.path.exists(AS.STREAM_MARKE))
                self.assertEqual(open(AS.UPDATE_ANFRAGE).read(), "kompakt")
            finally:
                AS.zustand["einstellungen"] = dict(AS.einst(), streammodus=vorher)

    def test_mcp_und_api(self):
        self.assertIn("get_server_settings", MCP.WERKZEUGE)
        self.assertTrue(MCP.WERKZEUGE["update_server_settings"][3])           # ändert -> nur mit Recht „ändern“
        self.assertFalse(MCP.WERKZEUGE["get_server_settings"][3])
        wege = {(m, p): w for m, p, w, _ in V1.ROUTEN}
        self.assertEqual(wege[("GET", "/server")], "get_server_settings")
        self.assertEqual(wege[("PATCH", "/server")], "update_server_settings")
        import rollen as R
        for rolle in ("inhalte", "lesen"):
            self.assertFalse(R.erlaubt(rolle, "POST", "/api/kompakt", b'{"hostname": "x"}'))   # nur „verwalten“
            self.assertTrue(R.erlaubt(rolle, "GET", "/api/kompakt"))

    def test_meldungen_de_en(self):
        import meldung as M
        en = open(os.path.join(BASIS, "cockpit", "signagecast", "texte-en.js"), encoding="utf-8").read()
        for k in ("kompakt_nein", "kompakt_leer", "kompakt_hostname", "kompakt_stream"):
            self.assertIn(k, M.DE)
            self.assertIn(k + ":", en)


class Werkzeug(unittest.TestCase):
    """kompakt/kompakt.py – das root-Werkzeug, hier mit der eigenen Benutzerkennung statt root."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.daten = os.path.join(self.t.name, "daten")
        os.makedirs(os.path.join(self.daten, "config"))
        self.p = mock.patch.multiple(KW, DATEN=self.daten, CONFIG=os.path.join(self.daten, "config"),
                                     STAENDE=os.path.join(self.daten, ".staende"), ROOT_UID=os.getuid(),
                                     STAND=os.path.join(BASIS, "werkzeug", "stand.py"))
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.t.cleanup()

    def test_autoboot(self):
        t = KW.autoboot_text(2, 3)
        self.assertIn("tryboot_a_b=1", t)
        self.assertEqual(KW.autoboot_lesen(t), {"all": 2, "tryboot": 3})
        self.assertEqual(KW.autoboot_lesen(KW.autoboot_text(3, 2)), {"all": 3, "tryboot": 2})
        self.assertEqual((KW.andere(5), KW.andere(6), KW.BOOT[5], KW.BOOT[6]), (6, 5, 2, 3))
        self.assertEqual((KW.teil("/dev/mmcblk0", 5), KW.teil("/dev/sda", 7), KW.teil("/dev/vda", 1)),
                         ("/dev/mmcblk0p5", "/dev/sda7", "/dev/vda1"))

    def test_modell(self):
        gb = lambda g: int(g * 1024 * 1024)
        for m, ram in (("Raspberry Pi 4 Model B Rev 1.5", gb(3.7)), ("Raspberry Pi 5 Model B Rev 1.0", gb(7.8)),
                       ("Raspberry Pi 400 Rev 1.1", gb(3.7)), ("Raspberry Pi Compute Module 4 Rev 1.1", gb(3.8)),
                       ("linux,dummy-virt", gb(3.9))):
            self.assertIsNone(KW.zu_klein(m, ram), m)
        for m, ram in (("Raspberry Pi 3 Model B Plus Rev 1.3", gb(0.9)), ("Raspberry Pi 3 Model B Rev 1.2", gb(7.9)),
                       ("Raspberry Pi Zero 2 W Rev 1.0", gb(0.4)), ("Raspberry Pi 4 Model B Rev 1.4", gb(1.8)),
                       ("Raspberry Pi 5 Model B Rev 1.0", gb(1.9)), ("linux,dummy-virt", gb(1.9))):
            self.assertTrue(KW.zu_klein(m, ram), m)

    def test_system_ordner_nur_root_ohne_links(self):
        fremd = os.path.join(self.t.name, "fremd")
        os.makedirs(fremd)
        os.symlink(fremd, os.path.join(self.daten, ".system"))          # untergeschoben (der Dienst besitzt den Datenordner)
        sy = KW.System()
        self.assertFalse(os.path.islink(os.path.join(self.daten, ".system")))
        self.assertTrue(any(n.startswith(".system-ungueltig-") for n in os.listdir(self.daten)))
        sy.schreiben("hostname", "x\n")
        self.assertEqual(os.listdir(fremd), [])                          # nichts ist im fremden Ordner gelandet
        self.assertEqual(sy.lesen("hostname"), "x\n")
        os.symlink("/etc/passwd", os.path.join(self.daten, ".system", "shadow"))
        self.assertIsNone(sy.lesen("shadow"))                            # folgt keinem Link
        sy.schreiben("shadow", "neu")                                    # ersetzt den Link, statt ihm zu folgen
        self.assertFalse(os.path.islink(os.path.join(self.daten, ".system", "shadow")))
        self.assertEqual(oct(os.stat(os.path.join(self.daten, ".system")).st_mode & 0o777), "0o700")

    def test_status_folgt_keinem_link(self):
        ziel = os.path.join(self.t.name, "opfer")
        open(ziel, "w").write("unverändert")
        os.symlink(ziel, os.path.join(self.daten, "aktualisierung.json"))
        KW.status("signagecast", "signagecast", "ok", "fertig")
        self.assertEqual(open(ziel).read(), "unverändert")
        d = json.load(open(os.path.join(self.daten, "aktualisierung.json")))
        self.assertEqual((d["aktion"], d["phase"], d["meldung"]), ("signagecast", "ok", "fertig"))
        self.assertTrue(os.path.exists(os.path.join(self.daten, "aktualisierung-signagecast.json")))
        KW.status_aus_shell("pruefen", json.dumps({"aktion": "pruefen", "phase": "ok", "meldung": "x"}))
        self.assertEqual(json.load(open(os.path.join(self.daten, "aktualisierung-pruefen.json")))["meldung"], "x")

    def stand_anlegen(self, version):
        r = subprocess.run([sys.executable, "-I", KW.STAND, "anlegen", KW.STAENDE, version, "--daten", self.daten, "--etc",
                            KW.CONFIG], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_misslungenes_update_holt_daten_zurueck(self):
        """Startet nach einem Update wieder die alte Seite (Probe misslungen, Stromausfall): Daten wie vor dem Update,
        bevor der Dienst startet. .system (A/B-Zustand, Passwort-Datei) gehört zum Gerät und bleibt."""
        open(os.path.join(self.daten, "config", "einstellungen.json"), "w").write('{"alt": true}')
        open(os.path.join(self.daten, "notiz.txt"), "w").write("vorher")
        os.mkdir(KW.STAENDE, 0o700)
        sy = KW.System()
        sy.schreiben("shadow", "geheim")
        name = self.stand_anlegen("0.86.0")
        # neue Version hat die Daten verändert
        open(os.path.join(self.daten, "config", "einstellungen.json"), "w").write('{"neu": true}')
        open(os.path.join(self.daten, "notiz.txt"), "w").write("nachher")
        open(os.path.join(self.daten, "nur-neu.txt"), "w").write("x")
        sy.schreiben("ab.json", json.dumps({"phase": "probe", "von": 5, "nach": 6, "stand": name,
                                            "version_von": "0.86.0", "version_nach": "0.87.0"}))
        with mock.patch.object(KW, "status") as st:
            KW.ab_auswerten(sy, "/dev/x", 6)                             # die neue Seite läuft zur Probe: nichts tun
            self.assertEqual(open(os.path.join(self.daten, "notiz.txt")).read(), "nachher")
            KW.ab_auswerten(KW.System(), "/dev/x", 5)                    # wieder die alte Seite: Daten zurück
        self.assertEqual(open(os.path.join(self.daten, "notiz.txt")).read(), "vorher")
        self.assertEqual(open(os.path.join(self.daten, "config", "einstellungen.json")).read(), '{"alt": true}')
        self.assertFalse(os.path.exists(os.path.join(self.daten, "nur-neu.txt")))
        sy = KW.System()
        self.assertEqual(sy.lesen("shadow"), "geheim")
        self.assertEqual(sy.json("ab.json")["phase"], "zurueck")
        self.assertEqual(st.call_args[0][2], "zurueck")
        with mock.patch.object(KW, "status") as st:                     # beim nächsten Start nichts mehr zu tun
            KW.ab_auswerten(sy, "/dev/x", 5)
        st.assert_not_called()

    def test_wiederherstellen_angefordert(self):
        open(os.path.join(self.daten, "notiz.txt"), "w").write("vorher")
        os.mkdir(KW.STAENDE, 0o700)
        name = self.stand_anlegen("0.86.0")
        open(os.path.join(self.daten, "notiz.txt"), "w").write("nachher")
        sy = KW.System()
        sy.schreiben("ab.json", json.dumps({"phase": "zurueck_angefordert", "von": 6, "nach": 5, "stand": name}))
        with mock.patch.object(KW, "status") as st:
            KW.ab_auswerten(sy, "/dev/x", 6)
        self.assertEqual(open(os.path.join(self.daten, "notiz.txt")).read(), "vorher")
        self.assertEqual(st.call_args[0][:3], ("zurueck", "zurueck", "zurueck"))

    def test_unterbrochenes_update_gemeldet(self):
        json.dump({"aktion": "signagecast", "phase": "laeuft"}, open(os.path.join(self.daten, "aktualisierung.json"), "w"))
        KW.ab_auswerten(KW.System(), "/dev/x", 5)
        d = json.load(open(os.path.join(self.daten, "aktualisierung.json")))
        self.assertEqual(d["phase"], "fehler")

    def test_passwort_datei_zusammenfuehren(self):
        sh = os.path.join(self.t.name, "shadow")
        open(sh, "w").write("root:*:1::::::\ntvadmin:!:1::::::\nneu:!:1::::::\n")
        with mock.patch.object(KW, "SHADOW", sh):
            sy = KW.System()
            sy.schreiben("shadow", "root:*:1::::::\ntvadmin:$y$abc:2::::::\nweg:x:1::::::\n")
            KW.shadow_einspielen(sy)
            z = open(sh).read().splitlines()
        self.assertEqual(z, ["root:*:1::::::", "tvadmin:$y$abc:2::::::", "neu:!:1::::::"])   # nur Benutzer des Systems


class Testquelle(unittest.TestCase):
    """Sicherheit (seit 0.86): Testdateien für Updates nur aus dem root-Ordner, nur echte Dateien, feste Form. Bis 0.85
    las root sie aus /etc/signagecast (gehört dem Dienst-Benutzer): Downgrade und root-Dateien per Link nach außen."""
    def setUp(self):
        sys.path.insert(0, os.path.join(BASIS, "werkzeug"))
        import testquelle
        self.TQ = testquelle
        self.t = tempfile.TemporaryDirectory()
        self.o = os.path.join(self.t.name, "root")
        os.mkdir(self.o, 0o700)

    def tearDown(self):
        self.t.cleanup()

    def schreib(self, name, inhalt):
        with open(os.path.join(self.o, name), "w") as f:
            f.write(inhalt)

    def test_gueltig(self):
        self.schreib("update-quelle", "http://127.0.0.1:8765\n")
        self.schreib("update-tag", "v9.9.9\n")
        self.assertEqual(self.TQ.lesen(self.o, "update-quelle"), "http://127.0.0.1:8765")
        self.assertEqual(self.TQ.lesen(self.o, "update-tag"), "v9.9.9")
        self.assertEqual(self.TQ.lesen(self.o, "anderes"), "")

    def test_link_wird_nicht_gelesen(self):
        geheim = os.path.join(self.t.name, "shadow")
        with open(geheim, "w") as f:
            f.write("v1.2.3")                                           # selbst in gültiger Form: Link zählt nie
        os.symlink(geheim, os.path.join(self.o, "update-tag"))
        self.assertEqual(self.TQ.lesen(self.o, "update-tag"), "")
        os.unlink(os.path.join(self.o, "update-tag"))
        ordner_link = os.path.join(self.t.name, "link")
        os.symlink(self.o, ordner_link)                                  # auch der Ordner darf kein Link sein
        self.schreib("update-tag", "v1.2.3")
        self.assertEqual(self.TQ.lesen(ordner_link, "update-tag"), "")

    def test_nur_feste_form(self):
        for name, wert in (("update-tag", "root:$y$abc:1::"), ("update-tag", "v1.2"), ("update-quelle", "file:///etc/shadow"),
                           ("update-quelle", "http://x/$(id)"), ("update-quelle", "https://" + "a" * 300)):
            self.schreib(name, wert)
            self.assertEqual(self.TQ.lesen(self.o, name), "", wert)

    def test_ordner_fuer_andere_offen_abgelehnt(self):
        self.schreib("update-tag", "v1.2.3")
        os.chmod(self.o, 0o770)
        self.assertEqual(self.TQ.lesen(self.o, "update-tag"), "")

    def test_nicht_mehr_aus_etc(self):
        s = open(os.path.join(BASIS, "werkzeug", "aktualisieren.sh"), encoding="utf-8").read()
        self.assertNotIn("/etc/signagecast/update-", s)
        self.assertIn('TESTORDNER=$ROOTDIR; [ -n "$KOMPAKT" ] && TESTORDNER=$DATEN/.system', s)


class Pruefung086(unittest.TestCase):
    """Funde der unabhängigen Prüfung vor dem Release 0.86 – jeder Test schlägt mit dem Code davor fehl."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.daten = os.path.join(self.t.name, "daten")
        os.makedirs(os.path.join(self.daten, "config"))
        self.p = mock.patch.multiple(KW, DATEN=self.daten, CONFIG=os.path.join(self.daten, "config"),
                                     STAENDE=os.path.join(self.daten, ".staende"), ROOT_UID=os.getuid(),
                                     STAND=os.path.join(BASIS, "werkzeug", "stand.py"))
        self.p.start()
        sys.path.insert(0, os.path.join(BASIS, "werkzeug"))
        try:
            import sicher_schreiben
            self.SS = sicher_schreiben
        except ImportError:                                             # Code vor 0.86 (Gegenprobe)
            self.SS = None

    def tearDown(self):
        self.p.stop()
        self.t.cleanup()

    # --- kritisch: installieren.sh schrieb als root durch Links im Ordner des Dienst-Benutzers
    def test_sicher_schreiben_folgt_keinem_link(self):
        self.assertIsNotNone(self.SS, "werkzeug/sicher_schreiben.py fehlt")
        opfer = os.path.join(self.t.name, "passwd")
        open(opfer, "w").write("root:x:0:0\n")
        os.chmod(opfer, 0o644)
        ziel = os.path.join(self.daten, "config", "mediamtx.yml")
        os.symlink(opfer, ziel)
        with self.assertRaises(OSError):
            self.SS.lesen(ziel)                                         # liest nicht durch den Link
        with self.assertRaises(OSError):
            self.SS.rechte(ziel, 0o600)                                 # ändert nicht das Ziel des Links
        self.SS.schreiben(ziel, 0o600, b"neu")                          # ersetzt den Link
        self.assertEqual(open(opfer).read(), "root:x:0:0\n")
        self.assertEqual(oct(os.stat(opfer).st_mode & 0o777), "0o644")
        self.assertFalse(os.path.islink(ziel))
        self.assertEqual((open(ziel).read(), oct(os.stat(ziel).st_mode & 0o777)), ("neu", "0o600"))

    def test_sicher_schreiben_nur_im_ordner_des_dienstes(self):
        self.assertIsNotNone(self.SS, "werkzeug/sicher_schreiben.py fehlt")
        fremd = os.path.join(self.t.name, "fremd")
        os.makedirs(fremd)
        with mock.patch.object(self.SS, "besitzer", return_value=(os.getuid() + 1, os.getgid())), self.assertRaises(SystemExit):
            self.SS.schreiben(os.path.join(fremd, "umgebung"), 0o600, b"x")   # z. B. config -> /etc
        self.assertEqual(os.listdir(fremd), [])
        echte = os.path.join(self.daten, "config", "passwd-kopie")
        open(echte, "w").write("x")
        os.link(echte, os.path.join(self.daten, "config", "mediamtx.yml"))   # Hardlink (z. B. auf /etc/passwd)
        with self.assertRaises(OSError):
            self.SS.rechte(os.path.join(self.daten, "config", "mediamtx.yml"), 0o600)
        fifo = os.path.join(self.daten, "config", "rohr")
        os.mkfifo(fifo)
        with self.assertRaises(OSError):
            self.SS.lesen(fifo)                                          # keine Pipe (blockierte das Update)

    def test_installieren_laesst_root_ordner_root(self):
        """Release-Test 0.86: installieren.sh (im chroot der neuen Systempartition) gab mit chown -R auch .staende und
        .system dem Dienst-Benutzer – danach kein Stand vor dem Update mehr, .system wurde beiseitegelegt."""
        s = open(os.path.join(BASIS, "installieren.sh"), encoding="utf-8").read()
        self.assertNotIn("chown -R signagecast:signagecast /etc/signagecast /var/lib/signagecast", s)
        d = os.path.join(self.t.name, "d")
        for n in (".staende", ".system", "medien"):
            os.makedirs(os.path.join(d, n))
        zeile = next(z for z in s.splitlines() if z.startswith("find /var/lib/signagecast"))
        befehl = zeile.replace("/var/lib/signagecast", d).replace("-exec chown -R signagecast:signagecast {} +", "-print")
        aus = subprocess.run(["sh", "-c", befehl], check=True, capture_output=True, text=True).stdout   # wen erfasst find?
        self.assertEqual({os.path.basename(z) for z in aus.split()}, {"medien"})

    def test_installieren_schreibt_nie_per_pfad_in_etc_signagecast(self):
        s = open(os.path.join(BASIS, "installieren.sh"), encoding="utf-8").read()
        self.assertNotIn("/etc/signagecast/umgebung 2>/dev/null || true", s)   # auch lesen nur über sicher_schreiben.py
        for muster in ("> /etc/signagecast/", "chown signagecast:signagecast /etc/signagecast/", "chmod 600 /etc/signagecast/",
                       "touch /etc/signagecast/"):
            self.assertNotIn(muster, s)
        self.assertIn("sicher_schreiben.py", s)

    # --- kritisch: erster Start kopierte als root in einen Ordner, in dem der Dienst-Benutzer Links legen kann
    def lauf_attrappe(self, typ="ext4", label="SCDATEN"):
        aufrufe = []

        def lauf(*b, **k):
            aufrufe.append(b[0])
            out = (typ if "TYPE" in b else label) if b[0] == "blkid" else ""
            return subprocess.CompletedProcess(list(b), 0, out, "")
        return aufrufe, lauf

    def test_vorlage_nur_nach_dem_formatieren(self):
        os.rmdir(os.path.join(self.daten, "config"))                    # der Dienst-Benutzer hat config gelöscht …
        os.symlink("/etc/passwd", os.path.join(self.daten, "hdmi-start"))   # … und einen Link hingelegt
        aufrufe, lauf = self.lauf_attrappe()
        echt = os.path.exists
        with mock.patch.object(KW, "lauf", lauf), mock.patch.object(KW.os.path, "exists", lambda p: p == "/dev/x7" or echt(p)), \
                mock.patch.object(KW, "p1_marke", return_value=False):
            KW.datenpartition("/dev/x")
        self.assertNotIn("cp", aufrufe)
        self.assertNotIn("mkfs.ext4", aufrufe)
        self.assertIn("mount", aufrufe)

    def test_unlesbare_datenpartition_wird_nie_formatiert(self):
        """Lesefehler oder ein umbenannter Ordner dürfen keine Daten löschen (Nachprüfung 0.86)."""
        for typ, label in (("", ""), ("ext4", "anders")):
            aufrufe, lauf = self.lauf_attrappe(typ, label)
            echt = os.path.exists
            with mock.patch.object(KW, "lauf", lauf), mock.patch.object(KW.os.path, "exists", lambda p: p == "/dev/x7" or echt(p)), \
                    mock.patch.object(KW, "p1_marke", return_value=False), mock.patch.object(KW, "konsole"), \
                    self.assertRaises(RuntimeError):
                KW.datenpartition("/dev/x")
            self.assertNotIn("mkfs.ext4", aufrufe)

    def test_unterbrochenes_fuellen_neu_formatieren_dann_fuellen(self):
        aufrufe, lauf = self.lauf_attrappe("ext4", "SCDATEN-NEU")       # Label ändert nur root
        echt = os.path.exists
        with mock.patch.object(KW, "lauf", lauf), mock.patch.object(KW.os.path, "exists", lambda p: p == "/dev/x7" or echt(p)), \
                mock.patch.object(KW, "VORLAGE", self.daten), mock.patch.object(KW.os, "chown"), \
                mock.patch.object(KW, "p1_marke", return_value=False) as marke:
            KW.datenpartition("/dev/x")
        self.assertLess(aufrufe.index("mkfs.ext4"), aufrufe.index("cp"))
        self.assertLess(aufrufe.index("cp"), aufrufe.index("tune2fs"))   # erst gefüllt, dann „fertig“
        marke.assert_called_with("/dev/x", False)

    # --- mittel: root las aktualisierung.json über den Pfad (Pipe/Link hielt den Start auf)
    def test_start_haengt_nicht_an_einer_pipe(self):
        import threading
        os.mkfifo(os.path.join(self.daten, "aktualisierung.json"))
        th = threading.Thread(target=KW.ab_auswerten, args=(KW.System(), "/dev/x", 5), daemon=True)
        th.start()
        th.join(5)
        self.assertFalse(th.is_alive())

    def test_partitionen_in_einem_schritt(self):
        import shutil
        sf = shutil.which("sfdisk") or ("/sbin/sfdisk" if os.path.exists("/sbin/sfdisk") else None)
        if not sf:
            self.skipTest("sfdisk fehlt")
        img = os.path.join(self.t.name, "karte.img")
        with open(img, "wb") as f:
            f.truncate(6660 * 2 ** 20)
        subprocess.run([sf, "-q", img], input="label: dos\nstart=2048, size=512MiB, type=c\nsize=512MiB, type=c\nsize=512MiB, type=c\n"
                       "type=5\nsize=5120MiB, type=83\n", text=True, check=True)
        with open(img, "r+b") as f:
            f.truncate(16 * 2 ** 30)
        schreiben = []

        def lauf(*b, eingabe=None, pruefen=True, **k):
            b = list(b)
            if b[0] in ("partx", "udevadm"):
                return subprocess.CompletedProcess(b, 0, "", "")
            b[0] = sf
            if eingabe is not None:
                schreiben.append(b)
            return subprocess.run(b, input=eingabe, capture_output=True, text=True, check=pruefen)
        with mock.patch.object(KW, "lauf", lauf):
            KW.partitionen_anlegen(img)
            KW.partitionen_anlegen(img)                                 # zweites Mal: nichts
        self.assertEqual(len(schreiben), 1)                             # Tabelle in EINEM Schritt (Stromausfall: ganz oder gar nicht)
        teile = subprocess.run([sf, "-d", img], capture_output=True, text=True).stdout
        self.assertIn("img7 :", teile)
        self.assertNotIn("img8 :", teile)

    # --- mittel: unterbrochener erster Start gab ein neues, auf 19090 ungültiges Passwort
    def test_startpasswort_bleibt_nach_unterbrechung(self):
        sy = KW.System()
        sy.schreiben("startpasswort", "AbcdEfghJkmn23")
        gesetzt = []
        with mock.patch.object(KW, "lauf", lambda *b, eingabe=None, **k: gesetzt.append(eingabe)), \
                mock.patch.object(KW, "shadow_eintrag", return_value="x"), mock.patch.object(KW, "shadow_sichern"):
            KW.startpasswort(sy)
        self.assertEqual(gesetzt[0], "tvadmin:AbcdEfghJkmn23\n")
        self.assertEqual(gesetzt[1], "AbcdEfghJkmn23")                  # derselbe für den Zugang auf 19090

    # --- mittel: Wiederherstellen misslang, die alte Seite blieb fest eingetragen
    def test_wiederherstellen_misslungen_zurueck_zur_vorigen_seite(self):
        os.mkdir(KW.STAENDE, 0o700)
        sy = KW.System()
        sy.schreiben("ab.json", json.dumps({"phase": "zurueck_angefordert", "von": 6, "nach": 5, "stand": "gibt-es-nicht",
                                            "version_nach": "0.86.0"}))
        with mock.patch.object(KW, "autoboot_setzen") as ab, mock.patch.object(KW, "status"), mock.patch.object(KW, "neustart") as ns:
            KW.ab_auswerten(sy, "/dev/x", 6)
        ab.assert_called_once_with("/dev/x", 5, 6)
        ns.assert_called_once_with()

    # --- klein: autoboot.txt nach Stromausfall falsch/fehlt, p1 vor „ok“, Hinweis bei fehlendem tryboot
    def test_autoboot_passend_zum_zustand(self):
        sy = KW.System()
        sy.schreiben("ab.json", json.dumps({"phase": "ok", "von": 5, "nach": 6}))
        with mock.patch.object(KW, "autoboot", return_value={}), mock.patch.object(KW, "autoboot_setzen") as ab, \
                mock.patch.object(KW, "neustart") as ns:
            KW.ab_auswerten(sy, "/dev/x", 5)                            # gestartet ist die alte Seite, bestätigt die neue
        ab.assert_called_once_with("/dev/x", 6, 5)
        ns.assert_called_once_with()
        q = open(os.path.join(BASIS, "kompakt", "kompakt.py"), encoding="utf-8").read()
        b = q[q.index("def bestaetigen"):]
        self.assertLess(b.index("p1_auffrischen(platte"), b.index('ab.update(phase="ok"'))

    def test_hinweis_wenn_tryboot_nie_startete(self):
        os.mkdir(KW.STAENDE, 0o700)
        open(os.path.join(self.daten, "notiz"), "w").write("x")
        r = subprocess.run([sys.executable, "-I", KW.STAND, "anlegen", KW.STAENDE, "0.86.0", "--daten", self.daten, "--etc",
                            KW.CONFIG], capture_output=True, text=True)
        sy = KW.System()
        sy.schreiben("ab.json", json.dumps({"phase": "probe", "von": 5, "nach": 6, "stand": r.stdout.strip(), "version_nach": "9"}))
        with mock.patch.object(KW, "status") as st:
            KW.ab_auswerten(sy, "/dev/x", 5)
        self.assertIn("EEPROM", st.call_args[0][3])

    def test_datenpartition_und_dienste_nur_mit_ihr(self):
        q = open(os.path.join(BASIS, "kompakt", "kompakt.py"), encoding="utf-8").read()
        # kein noexec: Piper (Sprachausgabe) liegt in der Datenpartition und wird dort ausgeführt (Nachprüfung 0.86)
        self.assertNotIn("noexec", q)
        for d in ("signagecast.conf", "signagecast-hdmi.conf", "signagecast-mediamtx.conf", "signagecast-kompakt.service",
                  "signagecast-kompakt-ab.service"):
            self.assertIn("ConditionPathIsMountPoint=/var/lib/signagecast", open(os.path.join(BASIS, "kompakt", d)).read(), d)

    # --- mittel: Streammodus wirkte auch auf LXC/ISO/Docker (z. B. nach Einspielen einer Sicherung vom Pi)
    def test_streammodus_nur_auf_dem_kompakt_image(self):
        with mock.patch.object(KOMPAKT, "aktiv", return_value=False):
            self.assertTrue(KOMPAKT.streammodus({"streammodus": False}))
        with mock.patch.object(KOMPAKT, "aktiv", return_value=True):
            self.assertFalse(KOMPAKT.streammodus({"streammodus": False}))
            self.assertTrue(KOMPAKT.streammodus({"streammodus": True}))
        self.assertIn("PL.STREAMMODUS = lambda: KOMPAKT.streammodus(einst())", open(os.path.join(BASIS, "app", "dienst.py")).read())


class P1Seite(unittest.TestCase):
    """Release-Test 0.86: nach dem Wiederherstellen zeigte p1 noch auf Seite B (inzwischen unbrauchbar) – ein Pi 3 bzw.
    ein Pi 4 mit altem Bootloader startet p1 direkt und wäre nicht hochgekommen."""
    def test_p1_folgt_der_festen_seite(self):
        with tempfile.TemporaryDirectory() as t:
            open(os.path.join(t, "cmdline.txt"), "w").write("root=PARTUUID=ddcab689-06 rootwait\n")

            class P1Attrappe:
                def __init__(self, *a, **k):
                    pass

                def __enter__(self):
                    return t

                def __exit__(self, *a):
                    pass
            with mock.patch.object(KW, "P1", P1Attrappe), mock.patch.object(KW, "p1_auffrischen") as auf:
                KW.p1_passend("/dev/x", "ddcab689", 6)
                auf.assert_not_called()                              # passt schon
                KW.p1_passend("/dev/x", "ddcab689", 5)
                auf.assert_called_once_with("/dev/x", "ddcab689", 5)

    def test_auch_beim_abgleich_jedes_starts(self):
        with tempfile.TemporaryDirectory() as t:
            with mock.patch.multiple(KW, DATEN=t, ROOT_UID=os.getuid()):
                sy = KW.System()
                sy.schreiben("ab.json", json.dumps({"phase": "zurueck", "von": 5, "nach": 6}))
                with mock.patch.object(KW, "autoboot", return_value={"all": 2}), mock.patch.object(KW, "p1_passend") as pp:
                    KW.ab_auswerten(sy, "/dev/x", 5, "ddcab689")
                pp.assert_called_once_with("/dev/x", "ddcab689", 5)


class Ersetzen(unittest.TestCase):
    """Release-Test 0.86: cmdline.txt der neuen Seite war leer (Datei beim Öffnen zum Schreiben geleert, bevor sie
    gelesen wurde) – die Probe-Seite startete nie."""
    def test_cmdline_bleibt_erhalten(self):
        with tempfile.TemporaryDirectory() as t:
            c = os.path.join(t, "cmdline.txt")
            open(c, "w").write("console=tty1 root=PARTUUID=ddcab689-05 rootwait overlayroot=tmpfs\n")
            KW.ersetzen_in(c, r"root=PARTUUID=[0-9a-f]{8}-0\d", "root=PARTUUID=ddcab689-06")
            self.assertEqual(open(c).read(), "console=tty1 root=PARTUUID=ddcab689-06 rootwait overlayroot=tmpfs\n")
            with self.assertRaises(RuntimeError):
                KW.ersetzen_in(c, r"gibt-es-nicht", "x")
            self.assertIn("overlayroot", open(c).read())

    def test_kein_leeren_vor_dem_lesen(self):
        q = open(os.path.join(BASIS, "kompakt", "kompakt.py"), encoding="utf-8").read()
        self.assertIsNone(re.search(r'open\([^)]*"w"\)\.write\([^\n]*open\(', q))


class Neustart(unittest.TestCase):
    """Release-Test 0.86: „systemctl reboot '0 tryboot'“ scheiterte im Gast, der Fehler wurde übergangen – der Dienst
    blieb angehalten. Jetzt: Parameter selbst ablegen, scheitert der Neustart, die nächste Stufe."""
    def test_stufen(self):
        aufrufe = []
        codes = iter([1, 1, 0])

        def lauf(*b, **k):
            aufrufe.append(b)
            return subprocess.CompletedProcess(list(b), next(codes), "", "kaputt")
        with mock.patch.object(KW, "lauf", lauf), mock.patch.object(KW, "status"), mock.patch("builtins.open", mock.mock_open()):
            KW.neustart("0 tryboot")
        self.assertEqual(aufrufe, [("systemctl", "reboot"), ("systemctl", "reboot", "--force"), ("reboot", "-f")])

    def test_kein_neustart_ohne_ergebnispruefung(self):
        q = open(os.path.join(BASIS, "kompakt", "kompakt.py"), encoding="utf-8").read()
        self.assertNotIn('lauf("systemctl", "reboot"', q)


class Skripte(unittest.TestCase):
    def lies(self, *p):
        return open(os.path.join(BASIS, *p), encoding="utf-8").read()

    def test_installieren_im_chroot_startet_nichts(self):
        s = self.lies("installieren.sh")
        ende = s.index('if [ -n "$CHROOT" ]; then\n  # nichts starten')
        self.assertIn("exit 0", s[ende:ende + 400])
        self.assertNotIn("systemctl restart", s[:ende])                 # vor dem Ausstieg startet nichts
        self.assertIn('[ -z "$CHROOT" ] && [ -n "${NEUER_ADMIN:-}" ] && ! konten_da', s)   # kein Zugang im Image
        self.assertIn('if [ -z "$CHROOT" ] && [ -f /opt/signagecast/VERSION ]', s)         # Stand legt kompakt.py an
        self.assertIn("linux_$([ \"$ARCH\" = arm64 ] && echo arm64 || echo amd64)", s)

    def test_bauen_ohne_geheimnisse_und_streammodus_aus(self):
        s = self.lies("kompakt", "bauen.sh")
        self.assertIn("SC_CHROOT=1 SC_HDMI=1 sh installieren.sh", s)
        self.assertIn("Geheimnis im Image", s)
        self.assertIn("rm -f /var/lib/signagecast/stream-an", s)
        self.assertIn("overlayroot=tmpfs", s)
        self.assertIn("label: dos", s)                                  # MBR: auch ein Pi 3 liest die Karte
        self.assertNotIn("chpasswd", s)
        self.assertIn("ConditionPathExists=/var/lib/signagecast/stream-an", self.lies("kompakt", "signagecast-mediamtx.conf"))
        self.assertIn("ConditionPathExists=!/run/signagecast-zu-klein", self.lies("kompakt", "signagecast.conf"))

    def test_aktualisieren_kompakt(self):
        s = self.lies("werkzeug", "aktualisieren.sh")
        self.assertIn('[ -f /usr/lib/signagecast-kompakt/kompakt ] && KOMPAKT=', s)
        self.assertIn('python3 -I "$KOMPAKT" ab signagecast "$Q"', s)
        # erst Signatur und Prüfsumme, dann installieren – auch auf dem Kompakt-Image
        self.assertLess(s.index("Signatur ungültig"), s.index('ab signagecast "$Q"'))
        self.assertLess(s.index("Prüfsumme falsch"), s.index('ab signagecast "$Q"'))
        self.assertIn('kompakt) [ -n "$KOMPAKT" ] && python3 -I "$KOMPAKT" ab kompakt ;;', s)

    def test_stand_ohne_system_ordner(self):
        st = self.lies("werkzeug", "stand.py")
        self.assertIn('".system")', st)

    def test_piper_arm64(self):
        import durchsage as DS
        self.assertEqual(set(DS.PIPER_JE_CPU), {"x86_64", "aarch64"})
        self.assertTrue(DS.PIPER_JE_CPU["aarch64"]["url"].endswith("piper_linux_aarch64.tar.gz"))
        self.assertRegex(DS.PIPER_JE_CPU["aarch64"]["sha256"], r"^[0-9a-f]{64}$")

    def test_sbom_kompakt(self):
        with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False) as f:
            f.write("chromium\t1:130\tarm64\tchromium\nbash\t5.2\tarm64\t\n")
        try:
            r = subprocess.run([sys.executable, os.path.join(BASIS, "werkzeug", "sbom.py"), "kompakt", "--version", "0.86.0",
                                "--dpkg", f.name], capture_output=True, text=True)
        finally:
            os.unlink(f.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        b = json.loads(r.stdout)
        self.assertEqual(b["metadata"]["component"]["name"], "signagecast-kompakt")
        namen = {t["name"] for t in b["components"]}
        self.assertTrue({"chromium", "bash", "MediaMTX"} <= namen, namen)


class WlanNachRouterNeustart(unittest.TestCase):
    """Audit B3: Ein Kompakt-Pi nur per WLAN schaltete nach einem Router-Neustart sofort den Hotspot ein (die 120 s zählten
    nur ab dem Start) und versuchte das WLAN nie wieder – der Server war für alle Geräte weg. Jetzt wie beim Player:
    120 s ohne Netz, dann Hotspot; im Hotspot alle 300 s ohne Gäste das bekannte WLAN versuchen.
    Nur die Entscheidung ist getestet – WLAN gibt es im Emulator nicht (auf echtem Pi ungetestet)."""
    class Hs:
        def __init__(self):
            self.an, self.gaeste_da, self.log = False, False, []

        def starten(self):
            self.an = True
            self.log.append("an")

        def stoppen(self):
            self.an = False
            self.log.append("aus")

        def gaeste(self):
            return self.gaeste_da

    def schritt(self, hs, z, jetzt, ips, wlan_bekannt=True, verbunden=False):
        befehle = []
        def lauf(*b, **k):
            befehle.append(b)
            aus = "802-11-wireless:Heim\n802-11-wireless:sc-hotspot\n" if wlan_bekannt else "802-11-wireless:sc-hotspot\n"
            return subprocess.CompletedProcess(b, 0, aus if "show" in b else "", "")
        with mock.patch.object(KW, "adressen", side_effect=lambda: ["192.168.1.5"] if verbunden and hs.log[-1:] == ["aus"] else ips), \
             mock.patch.object(KW, "lauf", lauf), mock.patch.object(KW.time, "sleep", lambda s: None):
            KW.netz_pruefen(hs, z, jetzt)
        return befehle

    def test_router_neustart_erst_nach_120_s(self):
        hs, z = self.Hs(), {"offline_seit": 0, "hotspot_seit": 0}
        self.schritt(hs, z, 1000, ["192.168.1.5"])            # lange online
        self.schritt(hs, z, 1005, [])                         # Router weg
        self.assertFalse(hs.an)
        self.schritt(hs, z, 1100, [])
        self.assertFalse(hs.an)
        self.schritt(hs, z, 1130, [])
        self.assertTrue(hs.an)

    def test_im_hotspot_wlan_wieder_versuchen(self):
        hs, z = self.Hs(), {"offline_seit": 0, "hotspot_seit": 0}
        self.schritt(hs, z, 200, [])
        self.assertTrue(hs.an)
        self.schritt(hs, z, 400, [])                          # noch keine 300 s
        self.assertEqual(hs.log, ["an"])
        b = self.schritt(hs, z, 600, [], verbunden=True)       # Router wieder da
        self.assertEqual(hs.log, ["an", "aus"])
        self.assertIn(("nmcli", "device", "connect", "wlan0"), [x[:4] for x in b])
        self.schritt(hs, z, 700, ["192.168.1.5"])
        self.assertFalse(hs.an)

    def test_wlan_weiter_weg_hotspot_wieder_an(self):
        hs, z = self.Hs(), {"offline_seit": 0, "hotspot_seit": 0}
        self.schritt(hs, z, 200, [])
        self.schritt(hs, z, 600, [])
        self.assertEqual(hs.log, ["an", "aus", "an"])

    def test_hotspot_behaelt_sein_passwort(self):
        """Review: jeder Neustart des Hotspots (alle 5 min beim WLAN-Versuch) würfelte ein neues Passwort – das am HDMI
        abgelesene galt nach dem nächsten Versuch nicht mehr."""
        hs = KW.Hotspot.__new__(KW.Hotspot)
        hs.an, hs.server, hs.pw, hs.netze, hs.fehler, hs.ssid = False, None, "", [], "", "SignageCast-test"
        fehl = subprocess.CompletedProcess([], 1, "", "nein")
        with mock.patch.object(KW, "lauf", return_value=fehl), mock.patch.object(KW.Hotspot, "wlan_da", return_value=True):
            hs.starten()
            erstes = hs.pw
            hs.starten()
        self.assertTrue(erstes)
        self.assertEqual(hs.pw, erstes)

    def test_nicht_mit_gaesten_oder_ohne_bekanntes_wlan(self):
        hs, z = self.Hs(), {"offline_seit": 0, "hotspot_seit": 0}
        self.schritt(hs, z, 200, [])
        hs.gaeste_da = True
        self.schritt(hs, z, 600, [])
        hs.gaeste_da = False
        self.schritt(hs, z, 900, [], wlan_bekannt=False)
        self.assertEqual(hs.log, ["an"])


if __name__ == "__main__":
    unittest.main()
