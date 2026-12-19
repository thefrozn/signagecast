# Tests aus dem Audit (Sprint 7, 0.92.x): je Fund ein Test, der vor der Behebung rot war. Fund-Nummern wie in
# dem Audit 2026-12 (see the security advisories). Statische Prüfungen für die TV-Seite und die Verwaltung (kein JavaScript-Interpreter im Test).
import json, os, re, sys, tempfile, unittest

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASIS, "app"))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())


def lesen(*teile):
    return open(os.path.join(BASIS, *teile), encoding="utf-8").read()


class S2TextAusHomeAssistant(unittest.TestCase):
    """S2: zahl() gab Werte, die keine Zahl sind, roh zurück; „Räume“, „Kachel“, „Vorhersage“ und das Diagramm setzen das
    Ergebnis per innerHTML ein – ein HA-Text-Zustand mit HTML lief als Skript (auch in der Vorschau der Verwaltung)."""
    def test_zahl_maskiert_text(self):
        m = re.search(r"const zahl = \(w, nachkomma\) => \{\n(.*?)\n\};", lesen("www", "seite.js"), re.S)
        self.assertTrue(m)
        rumpf = m.group(1)
        kein_wert = next(z for z in rumpf.splitlines() if "isNaN(n)" in z)
        self.assertIn("esc(", kein_wert)


class S3NegativeLaenge(unittest.TestCase):
    """S3: Content-Length: -1 umging jede Größengrenze, read(-1) las bis zum Verbindungsende – Speicher voll, ohne
    Anmeldung (/anmelden, /tv/koppeln, /player/…). Jede Stelle, die die Länge liest, nimmt höchstens 0 als Untergrenze."""
    def test_laenge_nie_negativ(self):
        stellen = []
        for ordner in ("app", "kompakt", os.path.join("player", "agent")):    # auch Hotspot-Einrichtung und lokaler Dienst
          for name in sorted(os.listdir(os.path.join(BASIS, ordner))):
            if name.endswith(".py"):
                for nr, z in enumerate(lesen(ordner, name).splitlines(), 1):
                    if re.search(r"int\(self\.headers\.get\(\"Content-Length\"", z):
                        stellen.append((name, nr, z.strip()))
        self.assertGreaterEqual(len(stellen), 6)
        for name, nr, z in stellen:
            with self.subTest(datei=f"{name}:{nr}"):
                self.assertRegex(z, r"max\(0, (min\()?int\(self\.headers\.get\(\"Content-Length\"")

    def test_koerper_liest_nicht_alles(self):
        import io, http_basis as HB
        class Schein:
            headers = {"Content-Length": "-1"}
            rfile = io.BytesIO(b'{"a": 1}' + b" " * 100)
        self.assertEqual(HB.Bearbeiter.koerper(Schein()), {})
        self.assertEqual(Schein.rfile.tell(), 0)


class S6KamerasNurDesEigenenKanals(unittest.TestCase):
    """S6: Ein Anzeige-Schlüssel (Browser-Gerät im Direktmodus) bekam /kamera/… und /qvideo/… auch für Kameras anderer
    Kanäle – beschränkt war nur /hlscam/. Jetzt gilt für alle drei: nur, was in der letzten daten.json des Kanals stand."""
    def test_fremde_kamera_abgelehnt(self):
        import zugang as ZG, player as PL
        class H:
            headers = {"Cookie": "sc_anzeige=" + "a" * 32}
            client_address = ("192.0.2.5", 1)
            path = "/"
        alt = (PL.geraet_fuer_anzeige, ZG.einst, dict(PL.kameras_erlaubt))
        PL.geraet_fuer_anzeige = lambda k: {"id": "g1", "tv": "tv"}
        ZG.einst = lambda: {"fernseher": [{"id": "tv"}]}
        PL.kameras_erlaubt.clear()
        PL.kameras_erlaubt["tv"] = {"cam_aa", "camera.flur", "qvideo/tuer"}
        try:
            for pfad in ("/kamera/camera.buero.jpg", "/qvideo/garten", "/hlscam/cam_bb/index.m3u8"):
                with self.subTest(pfad=pfad), self.assertRaises(ZG.Abgelehnt):
                    ZG.pruefen(H(), "anzeige", pfad)
            for pfad in ("/kamera/camera.flur.jpg", "/qvideo/tuer", "/hlscam/cam_aa/index.m3u8"):
                with self.subTest(pfad=pfad):
                    self.assertEqual(ZG.pruefen(H(), "anzeige", pfad)[1]["id"], "tv")
        finally:
            PL.geraet_fuer_anzeige, ZG.einst = alt[0], alt[1]
            PL.kameras_erlaubt.clear(); PL.kameras_erlaubt.update(alt[2])

    def test_kein_fremdes_layout_im_direktmodus(self):
        """Review S6: ?layout=<Layout eines anderen Kanals> brachte dessen Kameras in die Liste des Geräts."""
        import webhook as W, player as PL, fernwartung as FW
        gesehen = []
        class H:
            path = "/daten.json?layout=fremd&tv=x&entwurf=y&kette=1"
            client_address = ("192.0.2.5", 1)
            def weiterleiten(self, port, ziel, **k):
                gesehen.append(ziel)
        alt = (PL.browser_ip, FW.zustand)
        PL.browser_ip, FW.zustand = (lambda g, ip: None), (lambda gid: None)
        try:
            W.WebhookBearbeiter.anzeige(H(), {"id": "g1"}, {"id": "tv"})
        finally:
            PL.browser_ip, FW.zustand = alt
            PL.direkt_abruf.pop("g1", None)
        self.assertEqual(len(gesehen), 1)
        self.assertNotIn("layout=", gesehen[0])
        self.assertNotIn("entwurf=", gesehen[0])
        self.assertIn("tv=tv", gesehen[0])

    def test_daten_json_liefert_die_liste(self):
        z = lesen("app", "webhook.py")
        self.assertIn("camera\\.", z)
        self.assertIn("(qvideo/[a-z0-9_]", z)


class S7FremdeWerteInDerVerwaltung(unittest.TestCase):
    """S7: Werte, die ohne Anmeldung ankommen (/test/ergebnis eines Leistungstests, Modell einer Kopplungsanfrage),
    landeten unmaskiert per innerHTML in der Verwaltung (HTML-Einschleusung)."""
    def test_leistungstest_werte_maskiert(self):
        js = lesen("cockpit", "signagecast", "system.js")
        for wert in ("g.mbit", "g.verloren", "g.dekodiert", "g.stocken"):
            with self.subTest(wert=wert):
                self.assertNotRegex(js, r"\$\{" + re.escape(wert))

    def test_wartende_geraete_maskiert(self):
        self.assertIn("${esc(wartendText())}", lesen("cockpit", "signagecast", "geraete.js"))


class S8BootPartitionNurRoot(unittest.TestCase):
    """S8: Die Boot-Partition des Pi-Images (FAT, umask 022) war für jeden Benutzer lesbar – mit Geräteschlüssel,
    Hotspot-Passwort und Tailscale-Zustand; der Benutzer signage fährt Chromium mit fremden Seiten. Nur root liest sie
    (wie beim PC-Player)."""
    def test_fstab_nur_root(self):
        sh = lesen("player", "bauen.sh")
        self.assertRegex(sh, r"sed -i [^\n]*/boot/firmware[^\n]*fmask=0077,dmask=0077[^\n]*etc/fstab")


class S9RenderChromiumMitSandbox(unittest.TestCase):
    """S9: Das Chromium der Render-Kette lief immer mit --no-sandbox und zeigt fremde Webseiten – eine Lücke im Renderer
    wäre Code als Benutzer signagecast (alle Daten, Konten, Geräteschlüssel). Jetzt mit Sandbox, wo sie geht (LXC mit
    nesting, VM, ISO); --no-sandbox nur, wenn ein Probestart ohne sie scheitert (Docker, LXC ohne nesting)."""
    def test_no_sandbox_nur_als_rueckfall(self):
        sh = lesen("render", "tv-render.sh")
        start = sh[sh.index("setsid chromium"):sh.index("& CR=$!")]
        self.assertNotIn("--no-sandbox", start)
        self.assertIn("$SANDBOX", start)
        self.assertRegex(sh, r"SANDBOX=--no-sandbox")


class S10WebseitePruefenNurHttp(unittest.TestCase):
    """S10: „Webseite prüfen“ (Baustein Webseite) gab jede Adresse an urllib – auch file:///… (liest Dateien des Servers)."""
    def test_file_abgelehnt(self):
        import api_layouts as AL
        alt = AL.urllib.request.urlopen
        aufgerufen = []
        AL.urllib.request.urlopen = lambda *a, **k: aufgerufen.append(a) or (_ for _ in ()).throw(OSError("aus"))
        try:
            for url in ("file:///etc/passwd", "ftp://x/y", "data:text/html,x"):
                with self.subTest(url=url):
                    self.assertIsNone(AL.einbettbar(url)["einbettbar"])
            self.assertEqual(aufgerufen, [])
        finally:
            AL.urllib.request.urlopen = alt


class S11BildAusQuelleNieAlsSeite(unittest.TestCase):
    """S11: Ein SVG aus einer Bildquelle (oder einer Bild-Adresse in JSON) lief direkt geöffnet als Seite mit Skript –
    unter 19090 (/tvseite/qbild/…) mit der Herkunft der Verwaltung, unter 8080 mit der des Datendienstes. Im <img>
    läuft nie ein Skript; die Antwort trägt jetzt CSP sandbox, die Vorschau reicht sie durch."""
    def test_qbild_mit_sandbox(self):
        import http_basis
        class H:
            gesendet = []
            def send_response(self, c): pass
            def send_header(self, k, v): self.gesendet.append((k, v))
            def end_headers(self): pass
            class wfile:
                @staticmethod
                def write(b): pass
        h = H()
        http_basis.Bearbeiter.bild(h, {"bild": b"<svg/>", "typ": "image/svg+xml"})
        self.assertIn(("Content-Type", "image/svg+xml"), h.gesendet)
        self.assertTrue(any(k == "Content-Security-Policy" and v.startswith("sandbox") for k, v in h.gesendet))
        self.assertEqual(lesen("app", "http_basis.py").count('self.antwort(200, b["bild"], b["typ"])'), 0)

    def test_vorschau_reicht_csp_durch(self):
        v = lesen("app", "verwaltung.py")
        i = v.index("def tvseite")
        self.assertIn('"Content-Security-Policy"', v[i:i + 900])


class S12DatendienstNurUnterEigenemNamen(unittest.TestCase):
    """S12: 8080 prüfte den Host-Kopf nicht. Eine Seite, die die Render-Kette einbettet (Baustein Webseite), könnte per
    DNS-Rebinding ihren Namen auf 127.0.0.1 umbiegen und dann mit X-SignageCast die Verwaltungs-API rufen."""
    def test_fremder_host_abgelehnt(self):
        import zugang as ZG
        class _Anfrage:
            def __init__(self, kopf):
                self.command, self.path, self.headers, self.client_address = "GET", "/", kopf, ("127.0.0.1", 1)
        for host in ("127.0.0.1:8080", "localhost:8080", "127.0.0.1", "[::1]:8080", None):
            kopf = {"X-SignageCast": "1"} | ({"Host": host} if host else {})
            with self.subTest(host=host):
                self.assertTrue(ZG.pruefen(_Anfrage(kopf=kopf), "verwaltung"))
        for host in ("boese.example:8080", "127.0.0.1.boese.example", "x"):
            with self.subTest(host=host), self.assertRaises(ZG.Abgelehnt):
                ZG.pruefen(_Anfrage(kopf={"X-SignageCast": "1", "Host": host}), "verwaltung")


class S13NameBeimKoppelnMaskiert(unittest.TestCase):
    """S13: Der Gerätename aus der Verwaltung landete auf der Kopplungsseite des Fernsehers unmaskiert per innerHTML."""
    def test_name_maskiert(self):
        h = lesen("www", "koppeln.html")
        self.assertIn("T.angenommen(esc(d.name))", h)
        self.assertRegex(h, r"function esc\(")
        for neu in ("??", "=>", "?."):                          # Seite für alte Fernseher-Browser: nur ES5
            self.assertNotIn(neu, h.split("<script>")[1])


class S14PultAnmeldungAuchGlobalGebremst(unittest.TestCase):
    """S14: Die Pult-Anmeldung (nur Passwort, ab 6 Zeichen) war nur je Adresse gebremst – mit vielen Adressen im Heimnetz
    (IPv6) unbegrenzt zu raten. Jetzt zusätzlich höchstens 30 Anmeldungen je Minute, egal von wo – gezählt vor der
    Passwortprüfung, damit gleichzeitige Anfragen nicht alle durchrutschen (Review)."""
    def test_global_gebremst(self):
        import zugang as ZG
        class H:
            def __init__(self, ip):
                self.client_address, self.headers = (ip, 1), {}
        alt = list(ZG.pult_versuche)
        ZG.pult_versuche.clear(); ZG.webhook_versuche.clear()
        try:
            for i in range(30):                                     # jede Anfrage von einer neuen Adresse
                ZG.bremse(H(f"fd00::{i + 1:x}"), "webhook", "/pult/anmelden")
            with self.assertRaises(ZG.Abgelehnt) as f:
                ZG.bremse(H("fd00::ff"), "webhook", "/pult/anmelden")
            self.assertEqual(f.exception.code, 429)
            ZG.bremse(H("fd00::fe"), "webhook", "/meldung")          # andere Wege nicht betroffen
        finally:
            ZG.pult_versuche[:] = alt; ZG.webhook_versuche.clear()

class S5HomeAssistantNurVerwalten(unittest.TestCase):
    """S5 (Nutzer-Entscheidung 2026-12-14): Die Home-Assistant-Felder eines Kanals (Schalten, Quelle, Seite öffnen,
    eigener HA-Dienst) änderte auch „Inhalte“ – damit ließ sich jedes switch.* und über den eigenen Dienst jeder
    HA-Dienst auslösen. Jetzt nur „Verwalten“; alles andere am Kanal bleibt für Inhalte wie bisher."""
    def setUp(self):
        import einstellungen as E
        self.E = E
        self.e = E.pruefen(E.zusammenfuehren(E.STANDARD, {}))

    def frei(self, aenderung):
        import json, rollen as R
        t = [dict(self.e["fernseher"][0], **aenderung)]
        return R.ha_frei(json.dumps({"fernseher": t}).encode(), self.e)

    def test_ha_felder_gesperrt(self):
        for k, v in (("ha_schalten", "switch.garage"), ("ha_oeffnen", "eigen"), ("ha_dienst", "lock.unlock"),
                     ("ha_quelle", "HDMI 2")):
            with self.subTest(k=k):
                self.assertFalse(self.frei({k: v}))

    def test_anderes_frei(self):
        import json, rollen as R
        self.assertTrue(self.frei({"name": "Neu"}))
        self.assertTrue(self.frei({}))
        self.assertTrue(R.ha_frei(json.dumps({"layouts": []}).encode(), self.e))
        neu = dict(self.e["fernseher"][0], id="neu2")
        self.assertTrue(R.ha_frei(json.dumps({"fernseher": self.e["fernseher"] + [neu]}).encode(), self.e))
        neu["ha_schalten"] = "switch.garage"
        self.assertFalse(R.ha_frei(json.dumps({"fernseher": self.e["fernseher"] + [neu]}).encode(), self.e))

    def test_verwaltung_prueft(self):
        v = lesen("app", "verwaltung.py")
        self.assertRegex(v, r'rolle != "verwalten" and pfad == "/api/einstellungen" and not R\.ha_frei\(')


class S9BildschirmfotoMitSandbox(unittest.TestCase):
    """S9 (Review): Auch „Webseite als Bildschirmfoto“ startete Chromium immer mit --no-sandbox – mit fremden Seiten.
    Jetzt dieselbe Probe wie in der Render-Kette, einmal je Lauf des Datendienstes."""
    def befehl(self, probe_ok):
        import webbild as WB
        gesehen = []
        def lauf(befehl, **k):
            gesehen.append(befehl)
            class R:
                returncode, stderr = 0, b""
                stdout = b"<p>sb</p>" if probe_ok else b""
            if "--screenshot=" in " ".join(befehl):
                ziel = next(x for x in befehl if x.startswith("--screenshot=")).split("=", 1)[1]
                open(ziel, "wb").write(b"x" * 200)
            return R()
        alt = (WB.subprocess.run, WB._SANDBOX)
        WB.subprocess.run, WB._SANDBOX = lauf, None
        try:
            with tempfile.TemporaryDirectory() as d:
                WB.aufnehmen("https://example.org", 800, 600, 1, os.path.join(d, "a.png"))
                WB.aufnehmen("https://example.org", 800, 600, 1, os.path.join(d, "b.png"))
        finally:
            WB.subprocess.run, WB._SANDBOX = alt
        self.assertEqual(len(gesehen), 3)                       # Probe nur einmal
        return gesehen[-1]

    def test_sandbox_wenn_moeglich(self):
        self.assertNotIn("--no-sandbox", self.befehl(True))
        self.assertIn("--no-sandbox", self.befehl(False))


class B1NotfallNieVersehentlichAnAlle(unittest.TestCase):
    """B1: Ein Notfall-Vollbild mit einer unbekannten (gelöschten) Kanalkennung ergab eine leere Liste – und leer heißt
    „alle Kanäle“. Jetzt: genannte Kanäle, von denen keiner existiert → Meldung, kein Notfall."""
    def setUp(self):
        import api_kanaele as AK, gruppen as GR
        self.AK, self.GR = AK, GR
        self.alt = (AK.einst, AK.JD.schreiben, AK.ds_melden, dict(AK.alarm))
        AK.einst = lambda: {"fernseher": [{"id": "flur"}, {"id": "kantine"}]}
        AK.JD.schreiben = lambda *a, **k: None
        AK.ds_melden = lambda: None

    def tearDown(self):
        AK = self.AK
        AK.einst, AK.JD.schreiben, AK.ds_melden = self.alt[:3]
        AK.alarm.clear(); AK.alarm.update(self.alt[3])

    def test_unbekannter_kanal(self):
        with self.assertRaises(self.AK.M.Meldung):
            self.AK.alarm_ausloesen("Feuer", ["geloescht"], "test")
        self.assertEqual(self.AK.alarm_ausloesen("Feuer", ["geloescht", "flur"], "test")["tvs"], ["flur"])
        self.assertEqual(self.AK.alarm_ausloesen("Feuer", [], "test")["tvs"], [])          # leer = alle, wie bisher

    def test_ziele_ohne_gruppen(self):
        with self.assertRaises(self.GR.Fehler):
            self.GR.ziele({"fernseher": ["geloescht"]}, ["flur", "kantine"])
        self.assertIsNone(self.GR.ziele({}, ["flur", "kantine"]))


class D1EinstellungenUnterEinerSperre(unittest.TestCase):
    """D1: Einstellungen wurden ohne Sperre gelesen → geändert → gespeichert. Zwei Admins, Admin + fertige Umwandlung
    oder Admin + Hintergrund gleichzeitig: eine Änderung war still weg. Jetzt steht jedes E.speichern in einem Block
    „with einst_sperre“ (eine wiedereintretbare Sperre, auch die der Mediathek)."""
    def test_jedes_speichern_unter_der_sperre(self):
        import ast
        ohne = []
        for name in sorted(os.listdir(os.path.join(BASIS, "app"))):
            if not name.endswith(".py") or name == "umzug.py":       # umzug: einmal beim Start, vor allen Servern
                continue
            baum = ast.parse(lesen("app", name))
            eltern = {}
            for knoten in ast.walk(baum):
                for kind in ast.iter_child_nodes(knoten):
                    eltern[kind] = knoten
            for knoten in ast.walk(baum):
                if isinstance(knoten, ast.Call) and ast.unparse(knoten.func) == "E.speichern":
                    k, gesperrt = knoten, False
                    while k in eltern:
                        k = eltern[k]
                        if isinstance(k, ast.With) and any(ast.unparse(w.context_expr) in ("einst_sperre", "mt_sperre") for w in k.items):
                            gesperrt = True
                            break
                    if not gesperrt:
                        ohne.append(f"{name}:{knoten.lineno}")
        self.assertEqual(ohne, [])

    def test_eine_sperre(self):
        import kern, api_medien
        self.assertIs(api_medien.mt_sperre, kern.einst_sperre)


class D4SicherungUebersteheStromausfall(unittest.TestCase):
    """D4: Die Sicherung wurde ohne fsync geschrieben und die ältere sofort gelöscht – nach einem Stromausfall evtl.
    keine brauchbare Sicherung; Reste „.neu“ blieben für immer liegen."""
    def test_fsync_und_keine_reste(self):
        import sicherung as S
        aufrufe = []
        alt = S.os.fsync
        S.os.fsync = lambda fd: (aufrufe.append(fd), alt(fd))[1]
        try:
            with tempfile.TemporaryDirectory() as d:
                open(os.path.join(d, "auto-2026-01-01_0300.zip.neu"), "wb").write(b"rest")
                name = S.ablegen(d, b"PK-inhalt", True, False, 3)
                self.assertEqual(open(os.path.join(d, name), "rb").read(), b"PK-inhalt")
                self.assertEqual(oct(os.stat(os.path.join(d, name)).st_mode & 0o777), "0o600")
                self.assertEqual(sorted(os.listdir(d)), [name])
        finally:
            S.os.fsync = alt
        self.assertTrue(aufrufe)


class D5CommitFehlgeschlagen(unittest.TestCase):
    """D5: Scheiterte COMMIT (z. B. Platte voll), blieb die Transaktion offen – jede weitere scheiterte bis zum Neustart
    („cannot start a transaction within a transaction“)."""
    def test_naechste_transaktion_geht(self):
        import sqlite3, datenbank as DB
        echt = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
        echt.execute("CREATE TABLE t (x)")
        class Verb:
            voll = True
            def execute(self, sql, *a):
                if sql == "COMMIT" and Verb.voll:
                    Verb.voll = False
                    raise sqlite3.OperationalError("database or disk is full")
                return echt.execute(sql, *a)
        alt = DB.verbindung
        DB.verbindung = lambda: Verb()
        try:
            with self.assertRaises(sqlite3.OperationalError):
                with DB.transaktion() as c:
                    c.execute("INSERT INTO t VALUES (1)")
            with DB.transaktion() as c:
                c.execute("INSERT INTO t VALUES (2)")
        finally:
            DB.verbindung = alt
        self.assertEqual(echt.execute("SELECT x FROM t").fetchall(), [(2,)])


class D8InstallerLaesstDienstNichtGestoppt(unittest.TestCase):
    """D8: Brach ein manuelles installieren.sh nach dem Anhalten des Dienstes ab (set -e), blieb SignageCast gestoppt.
    Jetzt startet ein trap ihn bei jedem Abbruch wieder (aktualisieren.sh hält ihn für das Zurück ohnehin selbst an)."""
    def test_trap_nach_dem_anhalten(self):
        sh = lesen("installieren.sh")
        i = sh.index("systemctl stop signagecast 2>/dev/null || true")
        self.assertRegex(sh[i:i + 600], r"trap '[^']*systemctl start signagecast[^']*' EXIT")

    def test_abbruch_startet_wieder(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "systemctl"), "w").write(f"#!/bin/sh\necho \"$*\" >> {d}/log\n")
            os.chmod(os.path.join(d, "systemctl"), 0o755)
            sh = lesen("installieren.sh")
            i = sh.index("systemctl stop signagecast 2>/dev/null || true")
            zeile = re.search(r"trap '[^']*' EXIT", sh[i:i + 600]).group(0)
            r = subprocess.run(["sh", "-c", f"set -eu\nsystemctl stop signagecast 2>/dev/null || true\n{zeile}\nfalse\n"],
                               env=dict(os.environ, PATH=d + ":" + os.environ["PATH"]))
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(open(os.path.join(d, "log")).read().split("\n")[:2], ["stop signagecast", "start signagecast"])


class B4OrtsabfrageFehlschlagNichtFuerImmer(unittest.TestCase):
    """B4: Scheiterte die Ortsabfrage einmal (kein Netz, 429), blieb das leere Ergebnis gemerkt – die automatische
    Zeitzone blieb UTC bis zum Neustart. Jetzt: Erfolg für immer merken, Fehlschlag nur 10 min."""
    def test_fehlschlag_nur_zehn_minuten(self):
        import radio
        aufrufe, netz = [], {"da": False}
        def osm(pfad):
            aufrufe.append(pfad)
            if not netz["da"]:
                raise OSError("kein Netz")
            return {"address": {"city": "Ulm", "country_code": "de"}}
        alt = (radio._osm, radio.time.time, dict(radio._ort_cache))
        jetzt = [1_000_000.0]
        radio._osm, radio.time.time = osm, lambda: jetzt[0]
        radio._ort_cache.clear()
        try:
            self.assertEqual(radio.ort_beschreiben(48.4, 10.0)["laendercode"], "")
            n = len(aufrufe)
            radio.ort_beschreiben(48.4, 10.0)
            self.assertEqual(len(aufrufe), n)                      # innerhalb von 10 min: nicht erneut fragen
            netz["da"], jetzt[0] = True, jetzt[0] + 601
            self.assertEqual(radio.ort_beschreiben(48.4, 10.0)["laendercode"], "DE")
            n = len(aufrufe)
            jetzt[0] += 10 ** 7
            radio.ort_beschreiben(48.4, 10.0)
            self.assertEqual(len(aufrufe), n)                      # Erfolg bleibt gemerkt
        finally:
            radio._osm, radio.time.time = alt[0], alt[1]
            radio._ort_cache.clear(); radio._ort_cache.update(alt[2])


class B5SchleifenSterbenNichtStill(unittest.TestCase):
    """B5: Eine Ausnahme beendete die Schleife der Datenquellen bzw. das stündliche Aufräumen still – alle Datenquellen
    froren ein. Jetzt: Fehler ins Protokoll, nächste Runde."""
    class Halt(BaseException):
        pass

    def test_datenquellen(self):
        import quellen as Q
        runden = []
        def einst():
            runden.append(1)
            if len(runden) == 1:
                raise ValueError("kaputt")
            raise self.Halt()
        qs = Q.Quellen(einst)
        alt = Q.time.sleep
        Q.time.sleep = lambda s: None
        try:
            with self.assertRaises(self.Halt):
                qs.schleife()
        finally:
            Q.time.sleep = alt
        self.assertEqual(len(runden), 2)

    def test_aufraeumen(self):
        import api_medien as AM
        runden = []
        def aufraeumen(*a):
            runden.append(1)
            if len(runden) == 1:
                raise OSError("kaputt")
            raise self.Halt()
        alt = (AM.PDF.aufraeumen, AM.time.sleep)
        AM.PDF.aufraeumen, AM.time.sleep = aufraeumen, (lambda s: None)
        try:
            with self.assertRaises(self.Halt):
                AM.pdf_schleife()
        finally:
            AM.PDF.aufraeumen, AM.time.sleep = alt
        self.assertEqual(len(runden), 2)


class B6SicherungNichtImArbeitsspeicher(unittest.TestCase):
    """B6: Die Sicherung hielt alle Dateien im Arbeitsspeicher (beim Erstellen bis zu dreimal, nachts automatisch), das
    Einspielen alle ausgepackt; die Einstellungen wurden vor den Dateien ersetzt (Abbruch: Verweise auf fehlende Dateien).
    Jetzt: Dateien fließen direkt zwischen Platte und ZIP, die Einstellungen kommen zuletzt."""
    GROSS = 16 * 2 ** 20

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401  (lädt den Dienst samt Querverweisen)
        import api_sicherung, kern, sicherung
        cls.AS, cls.K, cls.S = api_sicherung, kern, sicherung

    def spitze(self, f):
        import tracemalloc
        tracemalloc.start()
        try:
            f()
            return tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    def bild(self):
        os.makedirs(self.K.BILDER, exist_ok=True)
        pfad = os.path.join(self.K.BILDER, "b6b6b6b6b6b6b6b6.jpg")
        with open(pfad, "wb") as f:
            f.write(os.urandom(self.GROSS))
        self.addCleanup(os.remove, pfad)
        return pfad

    def test_erstellen(self):
        self.bild()
        ordner = tempfile.mkdtemp()
        name = []
        spitze = self.spitze(lambda: name.append(self.AS.sicherung_ablegen(ordner, False, None, auto=False)))
        self.assertLess(spitze, self.GROSS // 4)
        with open(os.path.join(ordner, name[0]), "rb") as f:
            self.assertIn("bilder/b6b6b6b6b6b6b6b6.jpg", self.S.lesen(f.read()))

    def test_einspielen(self):
        pfad = self.bild()
        roh = self.AS.sicherung_zip(False)
        os.remove(pfad)
        spitze = self.spitze(lambda: self.AS.sicherung_zip_einspielen(roh, mit_strikes=False))
        self.assertLess(spitze, self.GROSS // 4)
        self.assertEqual(os.path.getsize(pfad), self.GROSS)

    def test_einstellungen_zuletzt(self):
        from unittest import mock
        roh = self.S.erstellen({"manifest.json": b'{"art": "signagecast-sicherung-zip"}',
                                "sicherung.json": b'{"art": "signagecast-sicherung"}', "bilder/b6b6b6b6b6b6b6b6.jpg": b"x"})
        with mock.patch.object(self.AS, "einspielen") as e, \
             mock.patch.object(self.AS.JD, "roh_schreiben", side_effect=OSError("Platte voll")):
            with self.assertRaises(OSError):
                self.AS.sicherung_zip_einspielen(roh)
        e.assert_not_called()


class B7TvSeiteAbfragenMitZeitlimit(unittest.TestCase):
    """B7: Die TV-Seite fragte ohne Zeitlimit – nach einer halboffenen Verbindung kamen keine Aufrufe, Galerie-Bilder oder
    Bewertungen mehr bis zum Neuladen nach 6 h; laden() lief ohne Sperre, eine alte Antwort konnte eine neuere
    überschreiben. Jede Abfrage hat jetzt ein Zeitlimit (AbortController – AbortSignal.timeout fehlt älteren Fernsehern)."""
    def test_jede_abfrage_mit_zeitlimit(self):
        js = lesen("www", "seite.js")
        stellen = [m.start() for m in re.finditer(r"\bfetch\(", js)]
        self.assertGreaterEqual(len(stellen), 2)
        for i in stellen:
            with self.subTest(zeile=js.count("\n", 0, i) + 1):
                self.assertIn("signal:", js[i:i + 450])
        self.assertNotIn("AbortSignal.timeout(", js)

    def test_ohne_abortcontroller(self):
        """Review: Chromium < 66 (z. B. Tizen 4) kennt keinen AbortController – frist() darf dort nicht werfen."""
        z = next(z for z in lesen("www", "seite.js").splitlines() if z.startswith("const frist = "))
        self.assertRegex(z, r'typeof AbortController !== "function"\) return undefined;.*new AbortController\(\)')

    def test_abortcontroller_nur_in_frist(self):
        """Offen aus Block B: senden() (Wiedergabebericht) legte selbst einen AbortController an – auf Chromium < 66 warf
        das, und es gingen nie Berichte hinaus. Jetzt nur über frist(). Nutzer-Entscheidung 2026-12-16: alten Test
        (test_wiedergabe, wörtlicher Text des Zeitlimits) auf frist(30000) anpassen."""
        js = lesen("www", "seite.js")
        self.assertEqual(js.count("new AbortController()"), 1)
        self.assertIn("new AbortController()", next(z for z in js.splitlines() if z.startswith("const frist = ")))

    def test_laden_nur_einmal_zugleich(self):
        rumpf = re.search(r"\nasync function laden\(\) \{\n(.*?)\n\}\n", lesen("www", "seite.js"), re.S).group(1)
        self.assertRegex(rumpf.splitlines()[0], r"if \(laedt\) return")
        self.assertIn("finally { laedt = false; }", rumpf)


class B8LayoutwechselBeendetDieKette(unittest.TestCase):
    """B8: stoppen() (Layoutwechsel) rief einspielerEnde() – lief gerade eine Playlist als Einspieler, startete das das
    nächste Glied statt zu enden; „einspieler-ende“ kam nie, das Radio blieb stumm. Jetzt wird die Kette vorher geleert."""
    def test_kette_leeren(self):
        rumpf = re.search(r"\n  stoppen\(\) \{[^\n]*\n(.*?)\n  \}\n", lesen("www", "player.js"), re.S).group(1)
        zeile = next(z for z in rumpf.splitlines() if "einspielerEnde()" in z)
        self.assertRegex(zeile, r"kette = null.*einspielerEnde\(\)")


class B9NeuLadenHoltAlleDateien(unittest.TestCase):
    """B9: „Neu laden“ nach einem Update holte nur eine feste Liste von Dateien am Cache vorbei – Texte und spätere Teile
    fehlten (neuer Code mit alten Texten → TypeError). Jetzt kommt die Liste aus der Seite selbst."""
    def test_liste_aus_der_seite(self):
        js = lesen("cockpit", "signagecast", "gemeinsam.js")
        self.assertNotRegex(js, r"VERWALTUNG_DATEIEN = \[\s*\"")
        rumpf = js[js.index("function versionPruefen"):]
        rumpf = rumpf[:rumpf.index("\n}\n")]
        self.assertIn("document.scripts", rumpf)
        self.assertIn('link[rel=\"stylesheet\"]', rumpf)


class B10IcalUnbekannteZoneUeberSommerzeit(unittest.TestCase):
    """B10: Ein Termin mit unbekannter TZID (Outlook: „W. Europe Standard Time“) oder ohne Zone bekam den festen Versatz
    seines ersten Tages – Wiederholungen nach der Zeitumstellung standen 1 h daneben (EXDATE passten nicht mehr).
    Jetzt gilt die Ortszeit an jedem Tag neu."""
    def setUp(self):
        import time
        alt = os.environ.get("TZ")
        os.environ["TZ"] = "Europe/Berlin"
        time.tzset()
        def zurueck():
            if alt is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = alt
            time.tzset()
        self.addCleanup(zurueck)

    def test_sommer_gleiche_uhrzeit(self):
        import datetime
        import quellen as Q
        for param in ({"TZID": "W. Europe Standard Time"}, {}):
            with self.subTest(param=param):
                start = Q._ical_zeit("20270115T090000", param)[0]
                juli = [x for x in Q._wiederholungen(start, "FREQ=WEEKLY", datetime.date(2027, 8, 1)) if x.month == 7]
                self.assertTrue(juli)
                self.assertEqual({x.astimezone().strftime("%H:%M") for x in juli}, {"09:00"})


class B11IntegritaetNichtVorDemStart(unittest.TestCase):
    """B11: integrity_check lief beim Start vor allen Servern und hielt die Sperre der Datenbank – gemessen 11,7 s bei
    5 Mio. Zeilen Wiedergabe (CT 101; ein Pi mehrfach länger): so lange keine daten.json. Das Ergebnis zeigt nur
    „Zu erledigen“. Jetzt: nach dem Start im Hintergrund, mit eigener Verbindung."""
    def test_nicht_beim_start(self):
        from unittest import mock
        import datenbank as DB, umzug as U
        d = tempfile.mkdtemp()
        DB.oeffnen(os.path.join(d, "signagecast.db"))
        self.addCleanup(DB.oeffnen, None)
        with mock.patch.object(DB, "integritaet_pruefen") as p:
            U.beim_start(d)
        p.assert_not_called()
        self.assertRegex(lesen("app", "dienst.py"), r"Thread\(target=DB\.integritaet_pruefen")

    def test_ohne_die_sperre(self):
        import threading
        import datenbank as DB
        d = tempfile.mkdtemp()
        DB.oeffnen(os.path.join(d, "signagecast.db"))
        self.addCleanup(DB.oeffnen, None)
        erg = []
        with DB._sperre:
            t = threading.Thread(target=lambda: erg.append(DB.integritaet_pruefen()), daemon=True)
            t.start()
            t.join(5)
        self.assertEqual(erg, [""])


class B12LivePlayerBleibtNichtHaengen(unittest.TestCase):
    """B12: Die Durchsage-Listener am window hielten jeden alten LivePlayer samt Bausteinen fest (~72 in 6 h) und riefen
    bei jeder Durchsage noch tonSetzen() der alten. stoppen() nimmt jetzt jeden Listener wieder ab, den der Player setzt."""
    def test_alle_listener_ab(self):
        js = lesen("www", "player.js")
        klasse = js[js.index("class LivePlayer"):]
        rumpf = re.search(r"\n  stoppen\(\) \{[^\n]*\n(.*?)\n  \}\n", klasse, re.S).group(1)
        dazu = re.findall(r"window\.addEventListener\(\"([\w-]+)\", ([\w.]+)\)", klasse)
        self.assertEqual(sorted(n for n, _ in dazu), ["durchsage-ende", "durchsage-start", "message"])
        for name, f in dazu:
            self.assertIn(f'window.removeEventListener("{name}", {f})', rumpf)


class B13MpvAntwortenOhneAbnehmer(unittest.TestCase):
    """B13: Auch Befehle ohne Warten bekamen eine request_id – mpvs Antworten darauf holte niemand ab, sie sammelten sich
    (~29 000 am Tag bei kaputtem Stream). Jetzt ohne request_id (mpv antwortet dann mit 0), solche Antworten bleiben nicht."""
    def test_keine_sammlung(self):
        import json, socket, threading
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from agent_hilfe import lade
        lade()
        from agent import anzeige
        a = anzeige.Anzeige.__new__(anzeige.Anzeige)
        ich, mpv = socket.socketpair()
        a.sock, a.sperre, a.nr, a.antworten, a.puffer, a.ende_grund = ich, threading.Lock(), 0, {}, b"", ""
        for _ in range(3):
            a.befehl("osd-overlay", 1, "none", "", warten=False)
        gesendet = [json.loads(z) for z in mpv.recv(65536).decode().splitlines()]
        self.assertEqual(len(gesendet), 3)
        self.assertTrue(all("request_id" not in g for g in gesendet))
        mpv.sendall(b'{"request_id": 0, "error": "success"}\n' * 3)
        mpv.close()
        a._lesen()
        ich.close()
        self.assertEqual(a.antworten, {})


class B14UploadResteNachNeustart(unittest.TestCase):
    """B14: Abgebrochene Uploads (.upload-*, bis 1 GB) kannte nach einem Neustart niemand mehr – sie blieben für immer.
    Jetzt räumt der Start Reste weg, die älter als eine Stunde sind (ein laufender Upload schreibt laufend)."""
    def test_alte_reste_weg(self):
        import time
        import medien as MED
        d = tempfile.mkdtemp()
        alt, neu, fremd = (os.path.join(d, n) for n in (".upload-aaaaaaaaaaaaaaaa", ".upload-bbbbbbbbbbbbbbbb", "0123456789abcdef.mp4"))
        for p in (alt, neu, fremd):
            open(p, "wb").close()
        os.utime(alt, (time.time() - 7200,) * 2)
        os.utime(fremd, (time.time() - 7200,) * 2)
        MED.Hochladen(d)
        self.assertEqual(sorted(os.listdir(d)), sorted(os.path.basename(p) for p in (neu, fremd)))


class B15VorschauPrueftWirksamesLayout(unittest.TestCase):
    """B15: Vorschau/MCP preview mit Hinweisen nahm Geometrie und Bausteine vom Grundlayout, fotografiert wird aber das
    wirksame (Pult-Vorrang, Zeitplan, Karussell) – Hinweise passten nicht zum Bild. Jetzt layout_fuer()."""
    def test_vorrang(self):
        import time
        from unittest import mock
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401
        import api_layouts as AL, kern
        t = {"id": "b15tv", "layout": "grund"}
        e = {"fernseher": [t], "sprache": "de",
             "layouts": [{"id": "grund", "elemente": []}, {"id": "pult", "elemente": [{"id": "x1", "typ": "text"}]}]}
        def aufnehmen(url, b, h, s, ziel, sprache, dom=False):
            open(ziel, "wb").write(b"png")
            return ""
        with mock.patch.object(AL, "einst", return_value=e), mock.patch.object(AL, "fernseher", return_value=t), \
             mock.patch.object(AL.WB, "aufnehmen", aufnehmen), \
             mock.patch.dict(kern.layout_vorrang, {"b15tv": {"layout": "pult", "bis": time.time() + 600}}):
            _, info = AL.vorschau_bild("b15tv", "", True)
        self.assertEqual(info["layout"], "pult")


class B16NaechtlicheSucheUmMitternacht(unittest.TestCase):
    """B16: Die nächtliche Stream-Suche um genau 00:00 lief nie – nach 23:59 kam 00:00, „23:59“ < „00:00“ ist falsch,
    danach galt „00:00“ als schon vorbei."""
    class Halt(BaseException):
        pass

    def test_mitternacht(self):
        import types
        from unittest import mock
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401
        import api_live as AL
        uhr = iter(["23:59", "23:59", "00:00", "00:00", "00:01"])
        def schlafen(s):
            pass
        def strftime(f, *a):
            try:
                return next(uhr)
            except StopIteration:
                raise self.Halt()
        gesucht = []
        with mock.patch.object(AL, "time", types.SimpleNamespace(sleep=schlafen, strftime=strftime)), \
             mock.patch.object(AL, "einst", return_value={"suche": {"aktiv": True, "uhrzeit": "00:00"}}), \
             mock.patch.object(AL.streams, "suchen", lambda art: gesucht.append(art)):
            with self.assertRaises(self.Halt):
                AL.suche_schleife()
        self.assertEqual(gesucht, ["nacht"])


class B17SammelaktionZeitplanNichtStillGekuerzt(unittest.TestCase):
    """B17: Die Sammelaktion „Zeitplan“ nahm bis 50 Einträge an, gespeichert wurden still 12. Jetzt dieselbe Grenze,
    darüber eine Meldung."""
    def test_grenze(self):
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401
        import api_gruppen as AG, layouts as L
        from meldung import Meldung
        e = {"layouts": [{"id": "a"}], "galerie": {"ordner": []}, "radio": {"sender": []}}
        eintrag = {"layout": "a", "von": "08:00", "bis": "09:00"}
        AG.wert_pruefen({"zeitplan": [eintrag] * L.ZEITPLAN_MAX}, e)
        with self.assertRaises(Meldung):
            AG.wert_pruefen({"zeitplan": [eintrag] * (L.ZEITPLAN_MAX + 1)}, e)


class B18KameraNeustartNurEinmal(unittest.TestCase):
    """B18: Mehrere Fehler hintereinander (HLS, Video) legten je einen Neustart-Timer an und überschrieben den vorigen –
    kameraStoppen() löschte nur den letzten, die anderen liefen weiter. Jetzt wird der alte vorher gelöscht."""
    def test_alter_timer_weg(self):
        z = next(z for z in lesen("www", "seite.js").splitlines() if z.strip().startswith("const neu = () =>") and "neuVersuch" in z)
        self.assertRegex(z, r"clearTimeout\(b\.neuVersuch\);\s*b\.neuVersuch = setTimeout")


class B19GeraeteseiteBeiServerfehler(unittest.TestCase):
    """B19: Scheiterte die Abfrage der Geräte (Serverfehler), blieb der Zeitpunkt der letzten Antwort alt – die Seite
    fragte jede Sekunde neu. Jetzt zählt der letzte Versuch (der Zeitpunkt für „vor X s“ bleibt der der Antwort)."""
    def test_versuch_zaehlt(self):
        js = lesen("cockpit", "signagecast", "geraete.js")
        rumpf = js[js.index("const beobachten = () => {"):]
        rumpf = rumpf[:rumpf.index("\n  };\n")]
        pruef = next(z for z in rumpf.splitlines() if "Date.now() -" in z and "return;" in z)
        self.assertIn("versucht", pruef)
        self.assertLess(rumpf.index("versucht = Date.now()"), rumpf.index("await holenP()"))


class D2PlaylistsNachDemEinspielen(unittest.TestCase):
    """D2: Nach dem Einspielen einer Sicherung löschte das stündliche Aufräumen Playlists und Fotos, die die Sicherung
    nicht kannte, endgültig; die Einträge der Playlists kamen aus der Sicherungs-Datenbank gar nicht zurück.
    Jetzt: Verwaiste bleiben 7 Tage (Löschen in der Verwaltung weiter sofort), Einträge kommen zurück, soweit die
    Datei da ist. Nutzer-Entscheidung 2026-12-15: Schonfrist + Einträge."""
    H1, H2 = "0123456789abcdef", "fedcba9876543210"

    def galerie(self):
        import galerie as G
        g = G.Galerie(tempfile.mkdtemp())
        os.makedirs(g.dateien)
        for h in (self.H1, self.H2):
            open(os.path.join(g.dateien, h + ".jpg"), "wb").close()
        g.daten = {"pl1": [self.eintrag(self.H1)], "alt": [self.eintrag(self.H2)]}
        return g

    def eintrag(self, h):
        return {"id": h, "name": "x", "art": "bild", "datei": h + ".jpg", "seiten": 1, "zeit": 1, "bytes": 1}

    def test_schonfrist(self):
        import time
        from unittest import mock
        import galerie as G
        self.assertIn("schonfrist_s=GAL.SCHONFRIST_S", lesen("app", "api_medien.py"))   # das stündliche Aufräumen
        g = self.galerie()
        g.aufraeumen({"pl1"}, schonfrist_s=G.SCHONFRIST_S)
        self.assertIn("alt", g.daten)
        self.assertTrue(os.path.exists(os.path.join(g.dateien, self.H2 + ".jpg")))
        with mock.patch("time.time", return_value=time.time() + 8 * 86400):
            g.aufraeumen({"pl1"}, schonfrist_s=G.SCHONFRIST_S)
        self.assertNotIn("alt", g.daten)
        self.assertFalse(os.path.exists(os.path.join(g.dateien, self.H2 + ".jpg")))

    def test_loeschen_in_der_verwaltung_sofort(self):
        g = self.galerie()
        g.aufraeumen({"pl1"}, alter_s=0)                              # wie api_medien beim Löschen
        self.assertNotIn("alt", g.daten)

    def test_loeschen_trifft_nur_die_eine(self):
        """Review: Löschen einer Playlist in der Verwaltung entfernte auch alle verwaisten sofort (ohne Schonfrist)."""
        import galerie as G
        g = self.galerie()
        g.daten["x"] = []
        g.aufraeumen({"pl1"}, alter_s=0, schonfrist_s=G.SCHONFRIST_S, sofort={"x"})
        self.assertEqual(sorted(g.daten), ["alt", "pl1"])
        self.assertIn("schonfrist_s=GAL.SCHONFRIST_S, sofort={oid})", lesen("app", "api_medien.py"))

    def test_eintraege_einspielen(self):
        g = self.galerie()
        g.einspielen({"pl1": [self.eintrag(self.H2), self.eintrag("1111111111111111")], "neu": [self.eintrag(self.H1)]}, tempfile.mkdtemp())
        self.assertEqual([e["id"] for e in g.daten["pl1"]], [self.H2])      # ohne Datei: nicht
        self.assertEqual([e["id"] for e in g.daten["neu"]], [self.H1])
        self.assertIn("alt", g.daten)                                         # unbekannt: bleibt (Schonfrist)

    def test_pdf_und_video_bleiben(self):
        """Review: PDF (Seiten im Ordner dateien/<id>/, datei None) und Video (in medien/) fielen beim Einspielen raus."""
        g = self.galerie()
        medien = tempfile.mkdtemp()
        os.makedirs(os.path.join(g.dateien, "2222222222222222"))
        open(os.path.join(medien, "3333333333333333.mp4"), "wb").close()
        pdf = dict(self.eintrag("2222222222222222"), art="pdf", datei=None)
        video = dict(self.eintrag("3333333333333333"), art="video", datei="3333333333333333.mp4")
        weg = dict(self.eintrag("4444444444444444"), art="video", datei="4444444444444444.mp4")
        g.einspielen({"pl1": [self.eintrag(self.H1), pdf, video, weg]}, medien)
        self.assertEqual([e["id"] for e in g.daten["pl1"]], [self.H1, "2222222222222222", "3333333333333333"])

    def test_aus_der_datenbank(self):
        import datenbank as DB
        DB.oeffnen(os.path.join(tempfile.mkdtemp(), "signagecast.db"))
        self.addCleanup(DB.oeffnen, None)
        DB.eintraege_schreiben({"pl1": [self.eintrag(self.H1)]})
        self.assertEqual(DB.aus_sicherung(DB.sicherung_bytes(False))["eintraege"], {"pl1": [self.eintrag(self.H1)]})

    def test_einspielen_ruft_galerie(self):
        from unittest import mock
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401
        import api_sicherung as AS, sicherung as S
        roh = S.erstellen({"manifest.json": b'{"art": "signagecast-sicherung-zip"}', "sicherung.json": b'{"art": "signagecast-sicherung"}',
                           "signagecast.db": b"x"})
        teile = {"protokoll": [], "layouts": {}, "geloescht": {}, "konten": [], "gruppen": [], "eintraege": {"pl1": []}}
        with mock.patch.object(AS.DB, "aus_sicherung", return_value=teile), \
             mock.patch.object(AS.PROTOKOLL, "einspielen"), mock.patch.object(AS.VERSIONEN, "einspielen"), \
             mock.patch.object(AS.DB, "gruppen_schreiben"), mock.patch.object(AS, "einspielen"), \
             mock.patch.object(AS.GALERIE, "einspielen") as g:
            AS.sicherung_zip_einspielen(roh)
        g.assert_called_once_with({"pl1": []}, AS.MEDIEN)


class D1bMcpSchreibtNichtUeberNeueres(unittest.TestCase):
    """D1b: MCP-Werkzeuge lesen die Einstellungen, ändern eine Liste und schreiben sie zurück – was die Verwaltung
    dazwischen speicherte, war still weg. Jetzt schickt MCP den Abdruck des Gelesenen mit (Kopfzeile
    X-SignageCast-Stand); passt er nicht mehr, lehnt der Dienst ab und das Werkzeug läuft bis zu dreimal neu, danach
    „inzwischen geändert“. Die Verwaltung schickt keinen Abdruck – für sie bleibt alles gleich.
    Nutzer-Entscheidung 2026-12-15: Versionsprüfung bauen."""
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401
        import http_basis as HB, jsondatei as JD, kern, mcp
        cls.HB, cls.JD, cls.K, cls.MCP = HB, JD, kern, mcp

    def bearbeiter(self, kopf):
        class Kopf(dict):
            def get(self, k, standard=None):
                return super().get(k, standard)
        h = self.HB.Bearbeiter.__new__(self.HB.Bearbeiter)
        h.headers, h.protokoll_detail = Kopf(kopf), None
        h.antwort = lambda code, daten, typ=None: daten
        return h

    def test_dienst_prueft_den_abdruck(self):
        from meldung import Meldung
        sprache = self.K.einst()["sprache"]
        with self.assertRaises(Meldung) as m:
            self.bearbeiter({"X-SignageCast-Stand": "veraltet"}).post_einstellungen("/api/einstellungen", {"sprache": sprache})
        self.assertEqual(m.exception.code, "einst_geaendert")
        frisch = self.JD.abdruck(json.loads(json.dumps(self.K.einst_aussen())))
        self.bearbeiter({"X-SignageCast-Stand": frisch}).post_einstellungen("/api/einstellungen", {"sprache": sprache})
        self.bearbeiter({}).post_einstellungen("/api/einstellungen", {"sprache": sprache})      # Verwaltung: ohne

    def test_mcp_schickt_den_abdruck_des_gelesenen(self):
        from unittest import mock
        e = {"fernseher": [], "layouts": [{"id": "a", "name": "Ä"}]}
        gesendet = []
        class Antwort:
            headers = {"Content-Type": "application/json"}
            def __init__(self, roh):
                self.roh = roh
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def read(self):
                return self.roh
        def urlopen(r, timeout=None):
            gesendet.append((r.get_method(), r.get_header("X-signagecast-stand")))
            return Antwort(json.dumps({"einstellungen": e} if r.get_method() == "GET" else {"ok": True}).encode())
        def werkzeug(args):
            self.MCP.einst()
            self.MCP.post("/api/einstellungen", {"layouts": []})
            self.MCP.post("/api/einstellungen", {"layouts": []})              # ohne neues Lesen: ohne Abdruck
        with mock.patch.object(self.MCP.urllib.request, "urlopen", urlopen):
            self.MCP.mit_neuversuch(werkzeug, {})
            # außerhalb eines Werkzeugs (Skripte, die mcp direkt nutzen – Release-Test): nie ein Abdruck, wie bisher
            self.MCP.einst()
            self.MCP.post("/api/einstellungen", {"layouts": []})
        self.assertEqual(gesendet, [("GET", None), ("POST", self.JD.abdruck(e)), ("POST", None), ("GET", None), ("POST", None)])

    def test_werkzeug_laeuft_neu(self):
        from unittest import mock
        versuche = []
        def werkzeug(args):
            versuche.append(1)
            if len(versuche) < 3:
                raise self.MCP.Fehler("inzwischen geändert", "einst_geaendert")
            return "fertig"
        def immer(args):
            raise self.MCP.Fehler("inzwischen geändert", "einst_geaendert")
        with mock.patch.dict(self.MCP.WERKZEUGE, {"d1b": (werkzeug, "", {}, True), "d1b_immer": (immer, "", {}, True)}):
            self.assertEqual(self.MCP.aufrufen("d1b", {}), {"content": [{"type": "text", "text": "fertig"}]})
            self.assertTrue(self.MCP.aufrufen("d1b_immer", {})["isError"])
        self.assertEqual(len(versuche), 3)
        self.assertIn("MCP.mit_neuversuch(MCP.WERKZEUGE[werkzeug][0], a)", lesen("app", "api_v1.py"))   # API v1 ebenso


class B6ReviewSicherungRobust(unittest.TestCase):
    """Review B6: Dateien werden erst beim Packen gelesen – eine inzwischen gelöschte brach die ganze Sicherung ab; Reste
    abgebrochener Sicherungen (.zip.tmp, bis einige 100 MB) blieben für immer."""
    def test_geloeschte_datei_fehlt_nur(self):
        import io
        import sicherung as S
        d = tempfile.mkdtemp()
        da = os.path.join(d, "da.jpg")
        open(da, "wb").write(b"x")
        f = io.BytesIO()
        S.erstellen({"manifest.json": b'{"art": "signagecast-sicherung-zip"}', "bilder/da.jpg": da,
                     "bilder/weg.jpg": os.path.join(d, "weg.jpg")}, None, f)
        self.assertEqual(sorted(S.lesen(f.getvalue())), ["bilder/da.jpg", "manifest.json"])

    def test_alte_tmp_reste_weg(self):
        import time
        import sicherung as S
        d = tempfile.mkdtemp()
        alt, neu = os.path.join(d, "auto-2026-01-01_0300.zip.tmp"), os.path.join(d, "auto-2026-01-02_0300.zip.tmp")
        for p in (alt, neu):
            open(p, "wb").close()
        os.utime(alt, (time.time() - 2 * 86400,) * 2)
        S.ablegen(d, b"PK", False, False)
        self.assertFalse(os.path.exists(alt))
        self.assertTrue(os.path.exists(neu))                 # könnte gerade laufen


class P1HaNurWennGebraucht(unittest.TestCase):
    """P1: Mit HA-Adresse holte der Server alle 15 s die komplette /api/states (bei großem HA 1–3 MB), auch wenn kein
    Baustein, keine Bedingung und kein HA-Wetter eine Entität braucht. Dann jetzt nur die Erreichbarkeit (/api/)."""
    def setUp(self):
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401
        import tvseite as TS
        self.TS = TS

    def holen(self, e):
        from unittest import mock
        gefragt = []
        def get(pfad):
            gefragt.append(pfad)
            return [{"entity_id": "sensor.t", "state": "21", "attributes": {}}] if pfad == "/api/states" else {"message": "API running."}
        with mock.patch.object(self.TS, "einst", return_value=e), mock.patch.object(self.TS.ha, "get", get):
            erg = self.TS.holen()
        return gefragt, erg

    def e(self, elemente, wetter=""):
        return {"anzeige": {"wetter": wetter, "wetter_quelle": "eigen"}, "layouts": [{"id": "l", "elemente": elemente}]}

    def test_ohne_entitaet_nur_erreichbarkeit(self):
        gefragt, erg = self.holen(self.e([]))
        self.assertEqual(gefragt, ["/api/"])
        self.assertEqual(erg["werte"], {})

    def test_mit_entitaet_wie_bisher(self):
        el = {"id": "a", "typ": "wert", "optionen": {"entity": "sensor.t"}, "bedingung": None}
        gefragt, erg = self.holen(self.e([el]))
        self.assertEqual(gefragt, ["/api/states"])
        self.assertEqual(erg["werte"]["sensor.t"]["state"], "21")


class P3YoutubeNurBeiBedarf(unittest.TestCase):
    """P3: Die YouTube-Prüfung lief alle 5 min auch ohne Fernseher mit Live-Videos (Abrufe, 429-Gefahr). Jetzt nur mit
    derselben Bedingung wie die Internet-Wache (NETZ.bedarf); die Liste wird trotzdem gebaut (ohne YouTube)."""
    def setUp(self):
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401
        import api_live as AL
        self.AL = AL

    def lauf(self, bedarf):
        from unittest import mock
        class Halt(Exception):
            pass
        st = mock.Mock()
        warte = mock.Mock(side_effect=Halt)
        with mock.patch.object(self.AL, "streams", st), mock.patch.object(self.AL.NETZ, "bedarf", lambda: bedarf), \
                mock.patch.object(self.AL.neu_liste, "wait", warte):
            with self.assertRaises(Halt):
                self.AL.streams_schleife()
        return st.aktualisieren.call_args

    def test_ohne_bedarf_keine_pruefung(self):
        self.assertEqual(self.lauf(False).kwargs, {"pruefen": False})

    def test_mit_bedarf_wie_bisher(self):
        self.assertEqual(self.lauf(True).kwargs, {"pruefen": True})


class P4NetzNichtAlle3s(unittest.TestCase):
    """P4: Der Player startete jeden Schritt (3 s) nmcli (1–2 Prozesse mit D-Bus), um die Netzart zu kennen. Jetzt
    höchstens alle 15 s; nach dem WLAN-Versuch aus dem Hotspot sofort neu (sonst startete ein alter Wert „keins“ den
    Hotspot gleich wieder, obwohl das WLAN schon steht)."""
    def setUp(self):
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from agent_hilfe import lade, ersetzt
        self.A, self.ersetzt = lade(), ersetzt

    def test_hoechstens_alle_15_s(self):
        import types
        p = types.SimpleNamespace(netz_zeit=0, netz_art_alt="keins")
        art = types.MethodType(self.A.Player.netz_art, p)
        aufrufe = []
        with self.ersetzt(netz=lambda: aufrufe.append(1) or ("wlan", "", None, "")):
            for t in (100, 103, 106, 114):
                self.assertEqual(art(t), "wlan")
            self.assertEqual(len(aufrufe), 1)
            art(115)
            self.assertEqual(len(aufrufe), 2)

    def test_schritt_nutzt_es_und_fragt_nach_dem_wlan_versuch_neu(self):
        import inspect
        q = inspect.getsource(self.A.Player.schritt)
        self.assertIn("art = self.netz_art(jetzt)", q)
        self.assertEqual(q.count("netz()[0]"), 1)       # nur frisch vor dem Hotspot-Start (Review), nicht je Schritt
        i = q.index("wlan_verbinden(0, 60)")
        self.assertIn("self.netz_zeit = 0", q[i:i + 300])

    def test_vor_dem_hotspot_frisch_gefragt(self):
        """Review: ein bis zu 15 s alter Wert „keins“ startete den Hotspot auch, wenn das WLAN nach einem kurzen
        Router-Neustart schon wieder stand – vor dem Start wird jetzt frisch gefragt."""
        import inspect
        q = inspect.getsource(self.A.Player.schritt)
        z = next(z for z in q.splitlines() if z.strip().startswith('elif art == "keins"'))
        self.assertTrue(z.rstrip().endswith('and netz()[0] == "keins":'), z)


class P5NtpNurBeiPassenderEinstellung(unittest.TestCase):
    """P5: Jedes Speichern der Einstellungen weckte die Zeitmessung (NTP, 4 Abfragen an die Zeitquelle). Jetzt nur, wenn
    sich „zeit“ oder „standort“ ändern (Zeitquelle, Zeitzone, Land für die Zeitquelle). Die übrigen Schleifen weckt
    das Speichern weiter – sie fragen ohne Änderung nichts im Netz ab."""
    @classmethod
    def setUpClass(cls):
        D1bMcpSchreibtNichtUeberNeueres.setUpClass.__func__(cls)

    bearbeiter = D1bMcpSchreibtNichtUeberNeueres.bearbeiter

    def gespeichert(self, d):
        self.K.zeit_neu.clear()
        self.bearbeiter({}).post_einstellungen("/api/einstellungen", d)
        return self.K.zeit_neu.is_set()

    def test_andere_einstellung_weckt_die_zeit_nicht(self):
        self.assertFalse(self.gespeichert({"sprache": self.K.einst()["sprache"]}))

    def test_zeit_und_standort_wecken_sie(self):
        self.assertTrue(self.gespeichert({"zeit": dict(self.K.einst()["zeit"])}))
        self.assertTrue(self.gespeichert({"standort": dict(self.K.einst()["standort"])}))


class P7FolienEinmal(unittest.TestCase):
    """P7: Die Antwort für eine Playlist berechnete die Folien zweimal (einmal für den Stand, einmal für die Liste) – bei
    automatischen Playlists samt Katalog und Zeitregeln. Jetzt einmal; Stand und Liste passen so auch sicher zusammen."""
    def test_einmal_berechnet(self):
        from unittest import mock
        sys.path.insert(0, os.path.join(BASIS, "tests"))
        from dienst_ganz import D        # noqa: F401
        import api_playlists as AP
        folien = [{"u": "/a.jpg", "n": "a", "d": 10, "v": 1}]
        f = mock.Mock(return_value=folien)
        with mock.patch.object(AP, "pl_folien", f), mock.patch.object(AP, "pl_ordner", lambda oid: {"art": "hand"}):
            a = AP.pl_antwort("pl1", None)
        self.assertEqual(f.call_count, 1)
        self.assertEqual(a["folien"], folien)
        with mock.patch.object(AP, "pl_folien", lambda oid, ok=None: folien), mock.patch.object(AP, "pl_ordner", lambda oid: {"art": "hand"}):
            self.assertEqual(a["stand"], AP.pl_stand("pl1"))     # derselbe Stand wie bisher


class P8WiedergabeberichtGebuendeltSpeichern(unittest.TestCase):
    """P8: Der Wiedergabebericht schrieb nach jeder Folie die ganze Liste in den localStorage – offline bis 5000 Einträge
    (~0,5 MB) je Folie. Jetzt gebündelt (höchstens alle 5 s) und beim Verlassen der Seite (Neuladen) sofort."""
    def test_gebuendelt(self):
        js = lesen("www", "seite.js")
        rumpf = re.search(r"\n  function ende\(stelle, voll\) \{\n(.*?)\n  \}\n", js, re.S).group(1)
        self.assertIn("if (liste.length > 200) spaeter(); else merken();", rumpf)   # Review: online sofort (kill ohne pagehide)
        self.assertRegex(js, r"const spaeter = \(\) => \{ if \(!merkUhr\) merkUhr = setTimeout\(\(\) => \{ merkUhr = 0; merken\(\); \}, 5000\); \};")
        self.assertIn('if (aktiv) addEventListener("pagehide", merken);', js)   # Vorschau/Entwurf schreiben nie zurück


class P9NurBeiAenderungNeuZeichnen(unittest.TestCase):
    """P9: Vorhersage (mit bis zu 12 Mal Einpassen), Kalender und Diagramm wurden bei jedem Takt (15 s) neu ins DOM
    geschrieben, auch ohne Änderung. Jetzt nur, wenn sich Inhalt oder Größe ändern – wie schon bei „Liste“ und den
    Google-Bewertungen."""
    def setUp(self):
        self.js = lesen("www", "seite.js")

    def fall(self, name):
        i = self.js.index(f'      case "{name}": {{')
        return self.js[i:self.js.index("\n      case ", i + 10)]

    def test_vorhersage_mit_marke_vor_dem_einpassen(self):
        f = self.fall("vorhersage")
        self.assertRegex(f, r"const marke = JSON\.stringify\(tage\) \+ .*d\.clientWidth.*d\.clientHeight")
        self.assertLess(f.index("if (d._marke === marke) break;"), f.index("zeichnenV();"))

    def test_kalender_schreibt_nur_geaendertes(self):
        f = self.fall("kalender")
        self.assertNotIn("d.innerHTML =", f)
        self.assertEqual(f.count("html(d, "), 2)
        self.assertIn("const html = (d, h) => { if (d._html !== h) { d.innerHTML = h; d._html = h; } };", self.js)

    def test_diagramm_mit_marke(self):
        i = self.js.index("function diagrammZeichnen(z, punkte) {")
        rumpf = self.js[i:self.js.index("\n}\n", i)]
        self.assertLess(rumpf.index("if (z._marke === marke) return;"), rumpf.index("z.innerHTML"))

    def test_sprache_in_der_marke(self):
        """Review: Wochentage und Zahlen hängen an der Sprache – ein Sprachwechsel baut das Layout nicht neu."""
        self.assertRegex(self.fall("vorhersage"), r"const marke = .*T\.locale")
        i = self.js.index("function diagrammZeichnen(z, punkte) {")
        self.assertRegex(self.js[i:self.js.index("\n}\n", i)], r"const marke = .*T\.locale")


class P10IsoOhneDokuBilder(unittest.TestCase):
    """P10: Das Installations-ISO packte das ganze Repo – mit 77 MB Bildern der Doku (Screenshots, Tour, Vorlagen, Logo),
    die der Installer nie kopiert (installieren.sh nimmt nur app, www, render, werkzeug, player, kompakt, cockpit).
    Die Textdoku samt Lizenzhinweisen bleibt auf dem Medium."""
    def test_bilder_ausgeschlossen_lizenzen_nicht(self):
        z = next(z for z in lesen("iso", "bauen.sh").replace("\\\n", " ").splitlines() if "signagecast.tar.gz" in z and z.startswith("tar "))
        for o in ("docs/img", "docs/tour", "docs/vorlagen", "docs/logo"):
            self.assertIn(f"--exclude=./{o} ", z)
        self.assertNotIn("--exclude=./docs ", z)
        inst = lesen("installieren.sh")
        self.assertNotIn('"$QUELLE/docs', inst)        # der Installer braucht die Doku nicht


class P2HdmiCacheImRam(unittest.TestCase):
    """P2: Chromium des HDMI-Bilds (Kompakt-Image, Server-ISO) schrieb bis 64 MB Cache auf die SD-Karte/Platte
    (Verschleiß). Jetzt in /run/signagecast-hdmi (tmpfs, RuntimeDirectory des Dienstes), Größe wie bisher 64 MB.
    Nutzer-Entscheidung 2026-12-16: „Cache in den RAM, 64 MB“ (bis zu 64 MB RAM mehr; auf echtem Pi ungetestet)."""
    def test_cache_im_laufzeitordner(self):
        sys.path.insert(0, os.path.join(BASIS, "render"))
        import hdmi as H
        b = H.befehl("http://127.0.0.1:8890/tv/x", "de")
        self.assertIn(f"--disk-cache-dir={H.LAUF}/chromium-cache", b)
        self.assertIn("--disk-cache-size=67108864", b)
        self.assertIn("RuntimeDirectory=signagecast-hdmi", lesen("render", "signagecast-hdmi.service"))


if __name__ == "__main__":
    unittest.main()
