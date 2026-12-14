# Tests für SignageCast – Verhalten des Player-Agenten (seit 0.78.1, vor der Aufteilung von player/agent.py geschrieben):
# Befehle, Einstellungen, Meldung, Agent-Update, WLAN vom Server, Fernwartung, Direktmodus-Rückfall. Die Aufteilung in
# Module darf hier nichts ändern.
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import hashlib, os, sys, tempfile, time, types, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent_hilfe import ersetzt, lade   # noqa: E402

A = lade()


class Aufzeichnung:
    """Nimmt jeden Aufruf mit Namen und Argumenten auf; Rückgaben je Name voreinstellbar."""
    def __init__(self, **rueck):
        self.aufrufe, self.rueck = [], rueck

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)

        def f(*a, **kw):
            self.aufrufe.append((name, a, kw))
            r = self.rueck.get(name)
            if isinstance(r, BaseException):
                raise r
            return r(*a, **kw) if callable(r) else r
        return f

    def namen(self):
        return [a[0] for a in self.aufrufe]


def gueltiger_agent():
    """Was der Agent als Update annimmt: bis 0.78.0 eine Python-Datei, seit 0.78.1 ein vollständiges agent.pyz."""
    return A.paket.bauen()


def spieler(**k):
    p = types.SimpleNamespace(
        k=dict({"id": "abcd1234", "schluessel": "00" * 32, "server": "http://x:8890", "name": "T"}, **k), t=A.TEXTE["de"],
        soll={}, ergebnisse=[], kontakt=0, zustand="start", zustand_text="", bildschirm=None, wlan_rev=0, modus_alt=None,
        direkt_fehler=[], rueckfall_bis=0, rueckfall="", erkennen_bis=0, terminal=None, fw_hinweis_an=False)
    p.server = Aufzeichnung(anfrage=(200, b"{}"))
    p.server.versatz, p.server.abweichung = 0, 0
    p.anzeige = Aufzeichnung(laeuft=False, bildschirmfoto=b"")
    p.anzeige.optionen = {}
    p.browser = Aufzeichnung(laeuft=False)
    p.browser.optionen = {}
    p.fern = Aufzeichnung()
    p.offline = Aufzeichnung(uhr_korrigieren=False)
    p.protokoll = []
    p.neustart = lambda: p.protokoll.append("neustart")
    p.systemupdate = lambda: p.protokoll.append("systemupdate")
    for n in ("befehle", "einstellungen_anwenden", "melden_versuch", "agent_aktualisieren", "wlan_vom_server", "fernwartung",
              "direkt_problem"):
        setattr(p, n, types.MethodType(getattr(A.Player, n), p))
    return p


class Befehle(unittest.TestCase):
    def test_ergebnisse_je_befehl(self):
        p = spieler()
        p.soll = {"befehle": [{"id": 1, "art": "erkennen"}, {"id": 2, "art": "gibtsnicht"}, {"id": 3, "art": "cec_an"},
                              {"id": 4, "art": "bild"}, {"id": 5, "art": "cec_aus"}]}
        cec = []
        with ersetzt(cec=lambda an: (cec.append(an), (an, "" if an else "keine Antwort"))[1]):
            vorher = time.time()
            p.befehle()
        self.assertEqual(p.ergebnisse, [
            {"id": 1, "art": "erkennen", "ok": True},
            {"id": 2, "art": "gibtsnicht", "ok": False, "hinweis": "unbekannt"},
            {"id": 3, "art": "cec_an", "ok": True, "hinweis": ""},
            {"id": 4, "art": "bild", "ok": False},
            {"id": 5, "art": "cec_aus", "ok": False, "hinweis": "keine Antwort"}])
        self.assertEqual(cec, [True, False])
        self.assertGreaterEqual(p.erkennen_bis, vorher + 29)

    def test_bild_aus_browser_oder_mpv(self):
        p = spieler()
        p.browser.rueck.update(laeuft=True, bildschirmfoto=b"PNG")
        p.soll = {"befehle": [{"id": 1, "art": "bild"}]}
        p.befehle()
        self.assertIn(("anfrage", ("/player/bild",), {"roh": b"PNG", "zeit": 60}), p.server.aufrufe)
        self.assertNotIn("bildschirmfoto", p.anzeige.namen())

    def test_protokoll(self):
        p = spieler()
        p.soll = {"befehle": [{"id": 1, "art": "protokoll"}]}
        with ersetzt(lauf=lambda *a, **kw: (0, "journal" if a[0] == "journalctl" else "d1\nd2")):
            p.befehle()
        name, a, kw = p.server.aufrufe[0]
        self.assertEqual((name, a[0]), ("anfrage", "/player/protokoll"))
        self.assertEqual(kw["roh"], b"journal\n\n== dmesg\nd1\nd2")
        self.assertEqual(p.ergebnisse, [{"id": 1, "art": "protokoll", "ok": True}])

    def test_fehler_wird_hinweis(self):
        p = spieler()
        p.soll = {"befehle": [{"id": 7, "art": "cec_an"}]}
        with ersetzt(cec=Aufzeichnung(x=OSError("kein cec")).x):
            p.befehle()
        self.assertEqual(p.ergebnisse, [{"id": 7, "art": "cec_an", "ok": False, "hinweis": "kein cec"}])

    def test_neustart_meldet_vorher(self):
        p = spieler()
        p.soll = {"befehle": [{"id": 1, "art": "neustart"}]}
        gemeldet = []
        p.melden_versuch = lambda: gemeldet.append(list(p.ergebnisse)) or True
        p.befehle()
        self.assertEqual(gemeldet, [[{"id": 1, "art": "neustart", "ok": True}]])
        self.assertEqual(p.protokoll, ["neustart"])

    def test_player_neu_setzt_rueckfall_zurueck(self):
        p = spieler()
        p.direkt_fehler, p.rueckfall_bis, p.rueckfall = [1, 2], time.time() + 999, "abgestuerzt"
        p.soll = {"befehle": [{"id": 1, "art": "player_neu"}]}
        p.befehle()
        self.assertEqual((p.direkt_fehler, p.rueckfall_bis, p.rueckfall), ([], 0, ""))
        self.assertIn("beenden", p.anzeige.namen())
        self.assertIn("beenden", p.browser.namen())

    def test_systemupdate_pc_nicht(self):
        p = spieler()
        p.soll = {"befehle": [{"id": 1, "art": "systemupdate"}]}
        with ersetzt(PC=True):
            p.befehle()
        self.assertEqual(p.ergebnisse, [{"id": 1, "art": "systemupdate", "ok": False, "hinweis": "pc_image"}])
        self.assertEqual(p.protokoll, [])

    def test_systemupdate_pi_ohne_schreibschutz(self):
        p = spieler()
        p.soll = {"befehle": [{"id": 1, "art": "systemupdate"}]}
        gespeichert, gesetzt = [], []
        p.melden_versuch = lambda: True
        with ersetzt(PC=False, konfig_speichern=lambda k: gespeichert.append(dict(k)), schreibschutz_aktiv=lambda: False,
                     schreibschutz_setzen=lambda an: (gesetzt.append(an), False)[1]):
            p.befehle()
        self.assertEqual(gespeichert[0]["pflege"], "update")
        self.assertEqual(p.protokoll, ["systemupdate"])
        self.assertEqual(gesetzt, [True])
        self.assertEqual(p.ergebnisse, [{"id": 1, "art": "systemupdate", "ok": True}])


class Einstellungen(unittest.TestCase):
    def anwenden(self, p, **ersatz):
        gespeichert = []
        with ersetzt(konfig_speichern=lambda k: gespeichert.append(dict(k)), **ersatz):
            p.einstellungen_anwenden()
        return gespeichert

    def test_anzeige_grenzen_und_merken(self):
        p = spieler()
        p.soll = {"lautstaerke": 200, "drehung": 45, "aufloesung": "2160", "hwdec": "aus"}
        g = self.anwenden(p)
        soll = {"lautstaerke": 130, "drehung": 0, "modus": "3840x2160", "hwdec": "aus"}
        self.assertEqual(p.k["anzeige"], soll)
        self.assertEqual(p.anzeige.optionen, soll)
        self.assertEqual(len(g), 1)
        self.assertEqual(self.anwenden(p), [])          # unverändert: nicht noch einmal schreiben
        p.soll = {"lautstaerke": -5, "drehung": 270, "aufloesung": 999}
        self.anwenden(p)
        self.assertEqual(p.k["anzeige"], {"lautstaerke": 0, "drehung": 270, "modus": "preferred", "hwdec": "auto"})

    def test_nur_lautstaerke_ohne_neustart(self):
        p = spieler()
        p.anzeige.rueck["laeuft"] = True
        p.anzeige.optionen = {"lautstaerke": 100, "drehung": 0, "modus": "preferred", "hwdec": "auto"}
        p.soll = {"lautstaerke": 40}
        self.anwenden(p)
        self.assertIn(("befehl", ("set_property", "volume", 40), {"warten": False}), p.anzeige.aufrufe)
        self.assertNotIn("starten", p.anzeige.namen())
        p.soll = {"lautstaerke": 40, "drehung": 90}
        self.anwenden(p)
        self.assertIn("starten", p.anzeige.namen())

    def test_name_gekuerzt(self):
        p = spieler()
        p.soll = {"name": "N" * 80}
        g = self.anwenden(p)
        self.assertEqual(p.k["name"], "N" * 60)
        self.assertEqual(g[-1]["name"], "N" * 60)

    def test_bildschirm_per_cec(self):
        p = spieler()
        cec = []
        p.soll = {"bildschirm": "aus"}
        self.anwenden(p, cec=lambda an: (cec.append(an), (True, ""))[1])
        self.anwenden(p, cec=lambda an: (cec.append(an), (True, ""))[1])      # gleicher Wunsch: nicht noch einmal
        self.assertEqual((cec, p.bildschirm), ([False], "aus"))
        p.soll = {}
        self.anwenden(p)
        self.assertIsNone(p.bildschirm)

    def test_moduswechsel_neuer_versuch(self):
        p = spieler()
        p.modus_alt, p.direkt_fehler, p.rueckfall_bis, p.rueckfall = "stream", [1], time.time() + 99, "x"
        p.soll = {"modus": "direkt"}
        self.anwenden(p)
        self.assertEqual((p.modus_alt, p.direkt_fehler, p.rueckfall_bis, p.rueckfall), ("direkt", [], 0, ""))

    def test_agent_update_nur_bei_anderer_pruefsumme(self):
        p = spieler()
        gewollt = []
        p.agent_aktualisieren = gewollt.append
        p.soll = {"agent": "aaa"}
        self.anwenden(p, datei_hash=lambda pfad: "aaa")
        self.assertEqual(gewollt, [])
        p.soll = {"agent": "bbb"}
        self.anwenden(p, datei_hash=lambda pfad: "aaa")
        self.assertEqual(gewollt, ["bbb"])

    def test_wlan_nur_neuere_revision(self):
        p = spieler()
        p.wlan_rev = 3
        neu = []
        p.wlan_vom_server = neu.append
        p.soll = {"wlan": {"rev": 3, "netze": []}}
        self.anwenden(p)
        p.soll = {"wlan": {"rev": 4, "netze": []}}
        self.anwenden(p)
        self.assertEqual(neu, [{"rev": 4, "netze": []}])


class AgentUpdate(unittest.TestCase):
    def test_pruefsumme_inhalt_schreiben(self):
        roh = gueltiger_agent()
        for antwort, soll, schreibt in (((200, roh), hashlib.sha256(roh).hexdigest(), True),
                                        ((200, roh), "0" * 64, False),
                                        ((404, b""), hashlib.sha256(b"").hexdigest(), False),
                                        ((200, b"def (:\n"), hashlib.sha256(b"def (:\n").hexdigest(), False)):
            p = spieler()
            p.server.rueck["anfrage"] = antwort
            geschrieben = []
            with ersetzt(schreiben_sicher=lambda pfad, inhalt: geschrieben.append((pfad, inhalt))):
                if schreibt:
                    with self.assertRaises(SystemExit):
                        p.agent_aktualisieren(soll)
                else:
                    p.agent_aktualisieren(soll)
            self.assertEqual(geschrieben, [(A.AGENT_BOOT, roh)] if schreibt else [])
            self.assertEqual("beenden" in p.anzeige.namen() and "beenden" in p.browser.namen(), schreibt)

    def test_kein_neuladen_wenn_boot_agent_schon_dieser(self):
        """Audit B2: Stürzt der aktualisierte Agent 3× ab, läuft der eingebaute – und lud bisher denselben Agenten
        wieder, schrieb ihn auf FAT und startete neu, alle ~20 s bis zum Neustart. Liegt genau dieser schon auf der
        Boot-Partition: nichts laden, beim eingebauten bleiben."""
        roh = gueltiger_agent()
        soll = hashlib.sha256(roh).hexdigest()
        p = spieler()
        p.server.rueck["anfrage"] = (200, roh)
        with ersetzt(datei_hash=lambda pfad: soll if pfad == A.AGENT_BOOT else "eingebaut",
                     schreiben_sicher=lambda *a: self.fail("darf nicht schreiben")):
            p.agent_aktualisieren(soll)
            p.agent_aktualisieren(soll)
        self.assertNotIn("beenden", p.anzeige.namen())

    def test_netzfehler(self):
        p = spieler()
        p.server.rueck["anfrage"] = OSError("weg")
        with ersetzt(schreiben_sicher=lambda *a: self.fail("darf nicht schreiben")):
            p.agent_aktualisieren("0" * 64)

    def test_datei_hash(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"abc")
        try:
            self.assertEqual(A.datei_hash(f.name), hashlib.sha256(b"abc").hexdigest())
        finally:
            os.unlink(f.name)
        self.assertEqual(A.datei_hash(f.name), "")


class Melden(unittest.TestCase):
    def test_antworten(self):
        for code, inhalt, ok, zustand in ((200, b'{"stream": 1}', True, "start"), (403, b"", False, "unbekannt"),
                                          (404, b"", False, "unbekannt"), (410, b"", False, "gesperrt"),
                                          (500, b"", False, "start"), (200, b"kein json", False, "start")):
            p = spieler()
            p.ergebnisse = [{"id": 1}]
            p.server.rueck["anfrage"] = (code, inhalt)
            with ersetzt(**{n: (lambda *a, **kw: x) for n, x in (("netz", ("kabel", "", None, "10.0.0.2")),
                                                                  ("hdmi", (True, "TV", "HDMI-A-1")))}):
                p.bericht = lambda: {"b": 1}
                self.assertEqual(p.melden_versuch(), ok, code)
            self.assertEqual(p.zustand, zustand)
            self.assertEqual("abmelden" in p.fern.namen(), code == 410)
            if ok:
                self.assertEqual((p.soll, p.ergebnisse), ({"stream": 1}, []))
                self.assertIn(("soll_merken", ({"stream": 1},), {}), p.offline.aufrufe)
                self.assertGreater(p.kontakt, 0)
            else:
                self.assertEqual(p.ergebnisse, [{"id": 1}])

    def test_uhr_korrigiert_noch_einmal(self):
        p = spieler()
        antworten = [(401, b""), (200, b"{}")]
        p.server.rueck["anfrage"] = lambda *a, **kw: antworten.pop(0)
        p.server.versatz = 5
        p.bericht = lambda: {}
        self.assertTrue(p.melden_versuch())
        self.assertEqual(antworten, [])

    def test_netzfehler_als_text(self):
        p = spieler()
        p.server.rueck["anfrage"] = OSError("Verbindung abgelehnt")
        p.bericht = lambda: {}
        self.assertFalse(p.melden_versuch())
        self.assertEqual(p.zustand_text, "Verbindung abgelehnt")

    def test_uhr_korrektur_setzt_versatz(self):
        p = spieler()
        p.server.versatz = 7
        p.offline.rueck["uhr_korrigieren"] = True
        p.bericht = lambda: {}
        self.assertTrue(p.melden_versuch())
        self.assertEqual(p.server.versatz, 0)


class WlanVomServer(unittest.TestCase):
    def test_kabel_uebernimmt_liste(self):
        p = spieler(wlan=[{"ssid": "Alt", "psk": "b" * 64}])
        listen, gespeichert = [], []
        with ersetzt(wlan_verbindungen=lambda n, land: listen.append(n), netz=lambda: ("kabel", "", None, "10.0.0.2"),
                     wlan_verbinden=lambda *a: self.fail("nicht verbinden"), konfig_speichern=gespeichert.append):
            p.wlan_vom_server({"rev": 2, "netze": [{"ssid": "Neu", "psk": "a" * 64}, {"ssid": "Kaputt", "psk": "zz"}]})
        neu = [{"ssid": "Neu", "psk": "a" * 64}, {"ssid": "Alt", "psk": "b" * 64}]
        self.assertEqual(listen, [neu])
        self.assertEqual((p.k["wlan"], p.k["wlan_rev"], p.wlan_rev), (neu, 2, 2))
        self.assertEqual(p.ergebnisse, [{"art": "wlan", "rev": 2, "ok": True, "hinweis": "kabel"}])
        self.assertEqual(len(gespeichert), 1)

    def test_nicht_erreichbar_zurueck(self):
        alt = [{"ssid": "Alt", "psk": "b" * 64}]
        p = spieler(wlan=list(alt))
        p.melden_versuch = lambda: False
        listen, verbinden = [], []
        with ersetzt(wlan_verbindungen=lambda n, land: listen.append(n), netz=lambda: ("wlan", "Alt", -50, "10.0.0.3"),
                     wlan_verbinden=lambda i, *a: (verbinden.append(i), True)[1], konfig_speichern=lambda k: None):
            p.wlan_vom_server({"rev": 5, "netze": [{"ssid": "Neu", "psk": "a" * 64}]})
        self.assertEqual(listen[-1], alt)
        self.assertEqual(verbinden, [0, 0])
        self.assertEqual(p.k["wlan"], alt)
        self.assertEqual(p.wlan_rev, 5)
        self.assertEqual(p.ergebnisse, [{"art": "wlan", "rev": 5, "ok": False, "hinweis": "nicht_erreichbar"}])


class Fernwartung(unittest.TestCase):
    def test_ohne_erlaubnis_schliessen(self):
        p = spieler(fernwartung=False)
        p.terminal = Aufzeichnung()
        p.terminal.offen = True
        p.fernwartung()
        self.assertEqual(p.terminal.aufrufe, [("schliessen", ("abgeschaltet",), {})])

    def test_sitzung_nur_mit_gueltiger_kennung(self):
        gestartet = []
        for sid, soll in (("x" * 32, False), ("ab" * 16, True)):
            p = spieler(fernwartung=True)
            p.soll = {"terminal": {"sid": sid, "spalten": 100, "zeilen": 30}}
            with ersetzt(Terminal=lambda *a: (gestartet.append(a[2:]), "T")[1]):
                p.fernwartung()
            self.assertEqual(p.terminal == "T", soll)
        self.assertEqual(gestartet, [("ab" * 16, 100, 30)])

    def test_server_beendet_sitzung(self):
        p = spieler(fernwartung=True)
        p.terminal = Aufzeichnung()
        p.terminal.offen, p.terminal.sid = True, "ab" * 16
        p.soll = {}
        p.fernwartung()
        self.assertEqual(p.terminal.aufrufe, [("schliessen", ("server",), {"melden": False})])


class TerminalSitzung(unittest.TestCase):
    """Fernwartung: Ausgabe der Shell lesen, verschlüsselt senden; Ende bei Leerlauf, Zeitgrenze und beendeter Shell
    (seit 0.78.1 – der Lese-Faden lief vorher in keinem Test)."""
    def sitzung(self, **zeiten):
        import subprocess as sp
        herr, knecht = os.openpty()
        kind = sp.Popen(["sleep", "30"], start_new_session=True)    # steht für die Shell (eigene Prozessgruppe)
        t = A.Terminal.__new__(A.Terminal)
        t.server, t.sid, t.s = Aufzeichnung(anfrage=(200, b'{"offen": true}')), "ab" * 16, A.fw_schluessel({"schluessel": "11" * 32})
        t.offen, t.grund, t.start = True, "", time.time()
        t.eingabe_zeit, t.n_ein, t.n_aus, t.groesse_rev = t.start, 0, 0, 0
        t.sperre, t.pid, t.fd = __import__("threading").Lock(), kind.pid, herr
        for k, v in zeiten.items():
            setattr(t, k, v)
        self.addCleanup(lambda: (kind.kill(), kind.wait()))
        return t, knecht

    def gesendet(self, t):
        return [a[1] for n, a, kw in t.server.aufrufe if n == "anfrage" and a[0] == "/player/terminal/aus"]

    def test_ausgabe_und_ende(self):
        t, knecht = self.sitzung()
        os.write(knecht, b"hallo vom pi\n")            # das PTY macht daraus \r\n
        faden = __import__("threading").Thread(target=t._lesen, daemon=True)
        faden.start()
        time.sleep(0.8)
        os.close(knecht)                                    # Shell beendet: EIO am PTY
        faden.join(5)
        self.assertFalse(faden.is_alive())
        d = self.gesendet(t)
        self.assertEqual(A.fw_entschluesseln(t.s, d[0]["daten"]), b"hallo vom pi\r\n")
        self.assertEqual((t.offen, t.grund, d[-1].get("ende")), (False, "beendet", "beendet"))

    def test_leerlauf_und_zeitgrenze(self):
        for zeiten, grund in (({"eingabe_zeit": time.time() - A.FW_LEER_S - 1}, "leerlauf"),
                              ({"start": time.time() - A.FW_MAX_S - 1}, "zeitgrenze")):
            t, knecht = self.sitzung(**zeiten)
            t._lesen()
            os.close(knecht)
            self.assertEqual((t.offen, t.grund), (False, grund))
            self.assertEqual(self.gesendet(t)[-1].get("ende"), grund)


class Direktmodus(unittest.TestCase):
    def test_drei_probleme_eine_stunde_stream(self):
        p = spieler()
        jetzt = 1_000_000
        p.direkt_problem("abgestuerzt", jetzt)
        p.direkt_problem("abgestuerzt", jetzt + 700)        # das erste ist älter als 10 min
        p.direkt_problem("abgestuerzt", jetzt + 800)
        self.assertEqual(p.rueckfall_bis, 0)
        p.direkt_problem("startet_nicht", jetzt + 900)
        self.assertEqual((p.rueckfall, p.rueckfall_bis, p.direkt_fehler), ("startet_nicht", jetzt + 900 + 3600, []))
        self.assertEqual(p.browser.namen().count("beenden"), 4)

    def test_zeichnet_nicht(self):
        """Seit 2.5 (0.90.1): Wächter ohne Server – Neustart erst, wenn die Seite 90 s kein Lebenszeichen gibt."""
        p = spieler()
        p.zeichnet_nicht = types.MethodType(A.Player.zeichnet_nicht, p)
        jetzt = 1_000_000
        p.browser.url, p.browser.gestartet = f"http://127.0.0.1:{A.offline.OFFLINE_PORT}/", jetzt - 300
        p.offline.version, p.offline.bild_zeit = "0.90.1", 0
        an = ("/sys/class/drm/card1-HDMI-A-1/status",)
        with ersetzt(ausgaenge=lambda: an, hdmi=lambda: (True, "TV", "HDMI-A-1")):
            self.assertTrue(p.zeichnet_nicht(jetzt))                      # nie gezeichnet
            p.offline.bild_zeit = jetzt - 60
            self.assertFalse(p.zeichnet_nicht(jetzt))                     # zeichnet
            p.offline.bild_zeit = jetzt - 91
            self.assertTrue(p.zeichnet_nicht(jetzt))                      # 90 s nichts
            p.browser.gestartet = jetzt - 100
            self.assertFalse(p.zeichnet_nicht(jetzt))                     # Browser erst kurz da
            p.browser.gestartet, p.offline.bild_zeit, p.offline.version = jetzt - 300, 0, "0.90.0"
            self.assertFalse(p.zeichnet_nicht(jetzt))                     # alte Seite kennt bild=1 nicht
            p.offline.version = "0.90.1"
            p.browser.url = "http://x:8890/anzeige/abc"
            self.assertFalse(p.zeichnet_nicht(jetzt))                     # ohne Offline-Kopie: nur der Server prüft
        p.browser.url = f"http://127.0.0.1:{A.offline.OFFLINE_PORT}/"
        with ersetzt(ausgaenge=lambda: an, hdmi=lambda: (False, "", "")):
            self.assertFalse(p.zeichnet_nicht(jetzt))                     # Fernseher ab: Chromium zeichnet nie
        with ersetzt(ausgaenge=lambda: (), hdmi=lambda: (False, "", "")):
            self.assertTrue(p.zeichnet_nicht(jetzt))                      # ohne HDMI-Anschluss (Emulator): prüfen

    def test_version_ab(self):
        for text, ok in (("0.90.1", True), ("0.91.0", True), ("1.0.0-dev", True), ("0.90.0", False), ("", False), (None, False),
                         ("0.90", False)):
            self.assertEqual(A.player.version_ab(text, (0, 90, 1)), ok, text)

    def test_lokaler_dienst_merkt_lebenszeichen(self):
        import http.client, threading
        from http.server import ThreadingHTTPServer
        o = types.SimpleNamespace(bild_zeit=0, daten=lambda q: (200, b'{"ok": true}'))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), A.offline.offline_bearbeiter(o))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            for pfad, gesetzt in (("/daten.json?tv=x", False), ("/daten.json?tv=x&bild=1", True)):
                c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
                c.request("GET", pfad, headers={"Host": "127.0.0.1"})
                self.assertEqual(c.getresponse().status, 200)
                c.close()
                self.assertEqual(o.bild_zeit > 0, gesetzt, pfad)
        finally:
            srv.shutdown()
            srv.server_close()


class Grundlagen(unittest.TestCase):
    def test_texte_vollstaendig(self):
        self.assertEqual(set(A.TEXTE["de"]), set(A.TEXTE["en"]))
        self.assertRegex(A.VERSION, r"^\d+\.\d+$")

    def test_einstiegspunkte(self):
        for n in ("main", "Player", "Server", "Anzeige", "Browser", "Hotspot", "Fernnetz", "Offline", "Terminal",
                  "offline_bearbeiter", "konfig_laden", "unkonfiguriert"):
            self.assertTrue(callable(getattr(A, n)), n)


class OfflineAbgleichBehaeltAlteKopie(unittest.TestCase):
    """Audit D3: Der Abgleich löschte die alte Kopie und erklärte sie für unvollständig, bevor die neue geladen war –
    fiel der Server dazwischen aus, zeigte der Pi „Server nicht erreichbar“ statt der Kopie. Jetzt: erst laden, dann
    umstellen und aufräumen (nur wenn der Platz nicht reicht, wie bisher zuerst Platz machen)."""
    def setUp(self):
        import json as J
        self.t = tempfile.TemporaryDirectory()
        self.inhalt = {n: (n * 50).encode() for n in ("alt", "bleibt", "neu")}
        self.e = {n: {"p": f"/medien/{n}.jpg", "h": hashlib.sha256(b).hexdigest(), "g": len(b), "r": 1} for n, b in self.inhalt.items()}
        o = A.Offline(spieler())
        o.wurzel, o.grund = self.t.name, ""
        for n in ("alt", "bleibt"):
            os.makedirs(os.path.dirname(o.datei(self.e[n]["h"])), exist_ok=True)
            open(o.datei(self.e[n]["h"]), "wb").write(self.inhalt[n])
        open(o.pfad("index.json"), "w").write(J.dumps({"stand": "s1", "version": "v", "dateien": [self.e["alt"], self.e["bleibt"]]}))
        o.index_laden()
        self.assertEqual(o.stand, "s1")
        liste = {"stand": "s2", "version": "v", "dateien": [self.e["bleibt"], self.e["neu"]]}
        o.p.server.rueck["anfrage"] = (200, J.dumps(liste).encode())
        self.o = o

    def tearDown(self):
        self.t.cleanup()

    def test_server_weg_alte_kopie_bleibt(self):
        o = self.o
        o.holen = lambda d, ziel: False                          # Server fällt während des Ladens aus
        o.abgleichen(1000)
        self.assertEqual(o.stand, "s1")
        self.assertGreater(o.naechster, time.time() + 200)        # wie bisher: erst in 5 min wieder versuchen
        self.assertIn("/medien/alt.jpg", o.dateien)
        self.assertTrue(os.path.exists(o.datei(self.e["alt"]["h"])))
        o2 = A.Offline(spieler()); o2.wurzel, o2.grund = o.wurzel, ""
        o2.index_laden()                                          # auch nach einem Neustart: die alte, vollständige Kopie
        self.assertEqual(o2.stand, "s1")

    def test_erfolg_stellt_um_und_raeumt_auf(self):
        o = self.o
        def holen(d, ziel):
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            open(ziel, "wb").write(self.inhalt["neu"])
            return True
        o.holen = holen
        o._abgleichen(1000)
        self.assertEqual(o.stand, "s2")
        self.assertNotIn("/medien/alt.jpg", o.dateien)
        self.assertFalse(os.path.exists(o.datei(self.e["alt"]["h"])))
        o.http = object()
        self.assertTrue(o.bericht()["vollstaendig"])


class KonfigNachStromausfall(unittest.TestCase):
    """Audit D7: signagecast.json liegt auf FAT – dort ist Umbenennen nicht atomar. Fiel beim Ersetzen der Strom aus,
    war die Datei leer oder weg und der Pi „nicht eingerichtet“, obwohl signagecast.json.neu vollständig war."""
    def test_rueckfall_auf_neu(self):
        import json as J
        gut = {"art": "signagecast-player", "id": "g1", "schluessel": "ab" * 16}
        with tempfile.TemporaryDirectory() as d:
            pfad = os.path.join(d, "signagecast.json")
            with ersetzt(KONFIG=pfad):
                open(pfad + ".neu", "w").write(J.dumps(gut))
                self.assertEqual(A.konfig_laden(), gut)                 # Hauptdatei fehlt
                open(pfad, "w").write("")
                self.assertEqual(A.konfig_laden(), gut)                 # Hauptdatei leer
                alt = dict(gut, id="g0")
                open(pfad, "w").write(J.dumps(alt))
                self.assertEqual(A.konfig_laden(), alt)                 # gültige Hauptdatei geht vor


if __name__ == "__main__":
    unittest.main()
