# Tests für SignageCast – Fernstandorte (Tailscale/Headscale), Fernverwaltung, WLAN am Pi (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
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


class Fernnetz041(unittest.TestCase):
    """Seit 0.41: Player an anderem Standort über Tailscale/Headscale – Einmal-Schlüssel, Entfernen, Agent."""

    def setUp(self):
        import threading, fernnetz, player as PL
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        self.FN, self.PL = fernnetz, PL
        self.ordner = tempfile.mkdtemp()
        self.anfragen = anfragen = []
        self.zaehler = [0]
        test = self

        class Api(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def antwort(self, d, code=200):
                roh = json.dumps(d).encode()
                self.send_response(code); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(roh))); self.end_headers(); self.wfile.write(roh)

            def bearbeiten(self):
                n = int(self.headers.get("Content-Length") or 0)
                roh = self.rfile.read(n).decode() if n else ""
                anfragen.append((self.command, self.path, roh, self.headers.get("Authorization", "")))
                p = self.path
                if p == "/api/v2/oauth/token":
                    return self.antwort({"access_token": "zugriff", "expires_in": 3600})
                if self.command == "POST" and p == "/api/v2/tailnet/-/keys":
                    test.zaehler[0] += 1
                    return self.antwort({"id": f"k{test.zaehler[0]}", "key": f"tskey-auth-{test.zaehler[0]}"})
                if p in ("/api/v2/tailnet/-/devices", "/api/v1/node") and self.command == "GET":
                    if p.startswith("/api/v2"):
                        return self.antwort({"devices": [{"nodeId": "nSRV", "hostname": "signagecast", "addresses": ["100.64.0.1"]},
                                                         {"nodeId": "nP1", "hostname": "sc-x", "addresses": ["100.64.0.7", "fd7a:115c:a1e0::7"]}]})
                    return self.antwort({"nodes": [{"id": "1", "givenName": "signagecast", "ipAddresses": ["100.64.0.1"]},
                                                   {"id": "3", "givenName": "sc-x", "ipAddresses": ["100.64.0.7"]}]})
                if p == "/api/v1/preauthkey" and self.command == "POST":
                    return self.antwort({"preAuthKey": {"id": "5", "key": "hskey-5"}})
                if self.command == "DELETE" or p == "/api/v1/preauthkey/expire":
                    return self.antwort({})
                return self.antwort({"message": "unbekannt"}, 404)

            do_GET = do_POST = do_DELETE = bearbeiten

        self.api = ThreadingHTTPServer(("127.0.0.1", 0), Api)
        threading.Thread(target=self.api.serve_forever, daemon=True).start()
        self.basis = f"http://127.0.0.1:{self.api.server_address[1]}"
        self.alt_ts = fernnetz.TS_API
        fernnetz.TS_API = self.basis + "/api/v2"

    def tearDown(self):
        import shutil
        self.FN.TS_API = self.alt_ts
        self.api.shutdown(); self.api.server_close()
        shutil.rmtree(self.ordner, ignore_errors=True)

    def neues_netz(self, art="tailscale"):
        f = self.FN.Fernnetz(os.path.join(self.ordner, "fernnetz.json"))
        if art == "tailscale":
            f.speichern({"art": "tailscale", "server": "100.64.0.1", "client_id": "kCLIENT123", "client_secret": "tskey-client-geheim"})
        else:
            f.speichern({"art": "headscale", "server": "100.64.0.1", "url": self.basis, "api_key": "hs-geheim-123", "benutzer": "2"})
        return f

    def test_einstellungen(self):
        FN = self.FN
        f = FN.Fernnetz(os.path.join(self.ordner, "fernnetz.json"))
        self.assertFalse(f.aktiv())
        for falsch, code in (({"art": "tailscale", "server": "10.0.0.5", "client_id": "kCLIENT", "client_secret": "x" * 10}, "fn_server"),
                             ({"art": "tailscale", "server": "100.64.0.1", "client_id": "kCLIENT", "client_secret": ""}, "fn_zugang"),
                             ({"art": "headscale", "server": "100.64.0.1", "url": "ftp://x", "api_key": "x" * 10}, "fn_zugang"),
                             ({"art": "headscale", "server": "100.64.0.1", "url": "https://hs.example.org", "api_key": "x" * 10, "benutzer": "anna"}, "fn_benutzer"),
                             ({"art": "tailscale", "server": "100.64.0.1", "client_id": "kCLIENT", "client_secret": "x" * 10, "tag": "player"}, "fn_tag"),
                             ({"art": "vpn"}, "fn_art")):
            with self.assertRaises(FN.Fehler) as e:
                f.speichern(falsch)
            self.assertEqual(e.exception.code, code)
        f = self.neues_netz()
        self.assertTrue(f.aktiv())
        self.assertEqual(os.stat(f.pfad).st_mode & 0o777, 0o600)
        self.assertEqual(f.aussen()["client_secret"], FN.MASKE)
        f.speichern({"client_secret": FN.MASKE, "tag": ""})          # •••• lässt das Geheimnis, wie es ist
        self.assertEqual(FN.Fernnetz(f.pfad).k["client_secret"], "tskey-client-geheim")
        self.assertEqual(f.k["tag"], FN.TAG_STD)
        r = f.regel(8890, 8888)
        self.assertEqual(r["acls"][0], {"action": "accept", "src": ["tag:signagecast-player"], "dst": ["100.64.0.1:8890,8888"]})

    def test_tailscale(self):
        f = self.neues_netz()
        self.assertEqual(f.pruefen()["server_name"], "signagecast")
        schluessel, kid = f.schluessel("SignageCast Praxis/Süd")
        self.assertEqual((schluessel, kid), ("tskey-auth-1", "k1"))
        post = [a for a in self.anfragen if a[1] == "/api/v2/tailnet/-/keys"][0]
        d = json.loads(post[2])
        self.assertEqual(d["capabilities"]["devices"]["create"], {"reusable": False, "ephemeral": False, "preauthorized": True,
                                                                   "tags": ["tag:signagecast-player"]})
        self.assertEqual(d["expirySeconds"], 7 * 86400)
        self.assertEqual(d["description"], "SignageCast Praxis-S-d")
        self.assertEqual(post[3], "Bearer zugriff")
        self.assertEqual(len([a for a in self.anfragen if a[1] == "/api/v2/oauth/token"]), 1)    # Token wird wiederverwendet
        self.assertIn("client_secret=tskey-client-geheim", [a for a in self.anfragen if a[1] == "/api/v2/oauth/token"][0][2])
        self.assertEqual(f.entfernen("100.64.0.7"), "sc-x")
        self.assertIn(("DELETE", "/api/v2/device/nP1"), [(a[0], a[1]) for a in self.anfragen])
        self.assertIsNone(f.entfernen("100.64.0.99"))
        f.schluessel_zurueck("k1")
        self.assertIn(("DELETE", "/api/v2/tailnet/-/keys/k1"), [(a[0], a[1]) for a in self.anfragen])
        f.speichern({"server": "100.64.0.2"})
        with self.assertRaises(self.FN.Fehler) as e:
            f.pruefen()
        self.assertEqual(e.exception.code, "fn_server_fehlt")
        f.speichern({"client_id": "kANDERS99"})                     # neuer Zugang: neues Token holen
        f.geraete()
        self.assertEqual(len([a for a in self.anfragen if a[1] == "/api/v2/oauth/token"]), 2)

    def test_headscale(self):
        f = self.neues_netz("headscale")
        self.assertEqual(f.pruefen()["geraete"], 2)
        self.assertEqual(f.schluessel("SignageCast X"), ("hskey-5", "5"))
        d = json.loads([a for a in self.anfragen if a[1] == "/api/v1/preauthkey"][0][2])
        self.assertEqual((d["user"], d["aclTags"], d["reusable"], d["ephemeral"]), ("2", ["tag:signagecast-player"], False, False))
        self.assertTrue(d["expiration"].endswith("Z"))
        self.assertEqual([a[3] for a in self.anfragen][-1], "Bearer hs-geheim-123")
        self.assertEqual(f.entfernen("100.64.0.7"), "sc-x")
        self.assertIn(("DELETE", "/api/v1/node/3"), [(a[0], a[1]) for a in self.anfragen])
        f.schluessel_zurueck("5")
        self.assertEqual(json.loads([a for a in self.anfragen if a[1] == "/api/v1/preauthkey/expire"][0][2]), {"id": "5"})

    def test_link_modus(self):
        """Seit 0.42: Anmelde-Link statt OAuth – Server per tailscale up, Player ohne Schlüssel, Entfernen ohne API."""
        import threading, urllib.request
        from dienst_ganz import D   # setzt ersetzte Namen in allen Teilen des Datendienstes
        PL = self.PL
        PL.DATEI, PL.ORDNER, PL.GRUND = os.path.join(self.ordner, "player.json"), os.path.join(self.ordner, "p"), os.path.join(self.ordner, "p", "basis")
        PL.daten.clear(); PL.daten.update(PL._leer()); PL.stand.clear(); PL.einmal.clear()
        alt = (D.FERN, PL.basis_meta, D.tailscale_hier)
        D.FERN = self.FN.Fernnetz(os.path.join(self.ordner, "fernnetz.json"))
        PL.basis_meta = lambda art="pi": {"version": "0.42.0"}
        hier = {"ip": "100.64.0.1", "tun": True, "laeuft": False, "zustand": "NeedsLogin", "url": "", "name": "signagecast", "konto": "", "tailnet": ""}
        D.tailscale_hier = lambda: dict(hier)
        srv = D.Server(("127.0.0.1", 0), D.Bearbeiter)
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def post(pfad, d):
            r = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{pfad}", data=json.dumps(d).encode(),
                                       headers={"X-SignageCast": "1", "Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=20) as a:
                return json.load(a)
        try:
            self.assertEqual(post("/api/fernnetz", {"art": "link"})["code"], "fn_nicht_verbunden")
            hier.update(laeuft=True, zustand="Running")
            r = post("/api/fernnetz", {"art": "link", "server": "100.99.0.9"})
            self.assertEqual((r["fernnetz"]["art"], r["fernnetz"]["server"]), ("link", "100.64.0.1"))   # eigene Adresse
            self.assertEqual(r["regel"]["acls"][1], {"action": "accept", "src": ["autogroup:member"], "dst": ["*:*"]})
            self.assertEqual(post("/api/fernnetz/pruefen", {})["pruefung"]["server_name"], "signagecast")
            self.assertTrue(post("/api/fernnetz/anmelden", {})["hier"]["laeuft"])                       # schon verbunden
            gid = post("/api/player/neu", {"name": "Praxis", "modell": "pc"})["geraet"]
            r = post(f"/api/player/{gid}/image", {"fern": True, "server": "http://signagecast.local:8890"})
            self.assertTrue(r["ok"], r)
            e = PL.einmal[r["kennung"]]
            self.assertEqual(e["server"], "http://100.64.0.1:8890")
            k = json.loads(PL.konfig(PL.geraet(gid), [], e["server"], "de", "", fern=e["fern"]))
            self.assertEqual(k["fern"], {"art": "link", "lan": "http://signagecast.local:8890", "tag": "tag:signagecast-player"})
            self.assertEqual(self.anfragen, [])                                      # keine API-Aufrufe im Link-Modus
            PL.melden(PL.geraet(gid), {"fern": {"ip": "100.64.0.8", "weg": "direkt"}}, "100.64.0.8", None, None)
            self.assertEqual(post(f"/api/player/{gid}/entfernen", {}), {"fern": "link", "fern_ip": "100.64.0.8", "ok": True})
        finally:
            srv.shutdown(); srv.server_close()
            D.FERN, PL.basis_meta, D.tailscale_hier = alt
            PL.daten.clear(); PL.daten.update(PL._leer()); PL.einmal.clear()

    def test_ueber_den_dienst(self):
        """Image mit „anderer Standort“: Schlüssel ins Image, alter zurückgezogen, bei Fehler kein Schlüssel übrig; Entfernen."""
        import threading, urllib.request
        from dienst_ganz import D   # setzt ersetzte Namen in allen Teilen des Datendienstes
        PL = self.PL
        PL.DATEI, PL.ORDNER, PL.GRUND = os.path.join(self.ordner, "player.json"), os.path.join(self.ordner, "p"), os.path.join(self.ordner, "p", "basis")
        PL.daten.clear(); PL.daten.update(PL._leer()); PL.stand.clear(); PL.einmal.clear()
        alt = (D.FERN, PL.basis_meta, D.tailscale_hier)
        D.tailscale_hier = lambda: None
        D.FERN = self.neues_netz()
        srv = D.Server(("127.0.0.1", 0), D.Bearbeiter)
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def post(pfad, d):
            r = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{pfad}", data=json.dumps(d).encode(),
                                       headers={"X-SignageCast": "1", "Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=20) as a:
                return json.load(a)
        try:
            gid = post("/api/player/neu", {"name": "Praxis", "modell": "pi45"})["geraet"]
            r = post(f"/api/player/{gid}/image", {"fern": True, "server": "http://signagecast.local:8890"})
            self.assertFalse(r["ok"])                                  # kein Grundimage – Schlüssel wieder weg
            self.assertIn(("DELETE", "/api/v2/tailnet/-/keys/k1"), [(a[0], a[1]) for a in self.anfragen])
            PL.basis_meta = lambda art="pi": {"version": "0.41.0"}
            r = post(f"/api/player/{gid}/image", {"fern": True, "server": "http://signagecast.local:8890"})
            self.assertTrue(r["ok"], r)
            e = PL.einmal[r["kennung"]]
            self.assertEqual(e["server"], "http://100.64.0.1:8890")
            k = json.loads(PL.konfig(PL.geraet(gid), [], e["server"], "de", "", fern=e["fern"]))
            self.assertEqual(k["fern"], {"art": "tailscale", "schluessel": "tskey-auth-2", "login": ""})
            self.assertEqual(PL.geraet(gid)["fern"]["kennung"], "k2")
            self.assertNotIn("tskey", json.dumps(PL.daten))           # der Schlüssel selbst wird nicht gespeichert
            post(f"/api/player/{gid}/image", {"fern": True})
            self.assertIn(("DELETE", "/api/v2/tailnet/-/keys/k2"), [(a[0], a[1]) for a in self.anfragen])   # unbenutzter alter
            r = post(f"/api/player/{gid}/image", {"fern": False})      # ohne: normales Image, kein neuer Schlüssel
            self.assertEqual(self.zaehler[0], 3)
            PL.melden(PL.geraet(gid), {"fern": {"ip": "100.64.0.7", "weg": "direkt"}}, "100.64.0.7", None, None)
            self.assertEqual(PL.geraet(gid)["fern"]["ip"], "100.64.0.7")
            self.assertEqual(post(f"/api/player/{gid}/entfernen", {})["fern"], "entfernt")
            self.assertIn(("DELETE", "/api/v2/device/nP1"), [(a[0], a[1]) for a in self.anfragen])
            D.tailscale_hier = lambda: {"ip": "100.64.0.1", "tun": False, "laeuft": True}     # Userspace-Modus: gesperrt
            gid = post("/api/player/neu", {"name": "Userspace", "modell": "pi45"})["geraet"]
            self.assertEqual(post(f"/api/player/{gid}/image", {"fern": True})["code"], "fn_userspace")
            self.assertEqual(post("/api/fernnetz", {"art": "tailscale"})["code"], "fn_userspace")
            self.assertEqual(post("/api/fernnetz/pruefen", {})["code"], "fn_userspace")
            self.assertTrue(post("/api/fernnetz", {"art": "aus"})["ok"])                     # ausschalten geht immer
            D.FERN = self.neues_netz()
            D.tailscale_hier = lambda: {"ip": "100.64.0.1", "tun": True, "laeuft": True}
            gid = post("/api/player/neu", {"name": "Sammel", "modell": "pi45"})["geraet"]
            self.assertEqual(post("/api/player/sammel-image", {"fern": True})["code"], "fn_nur_geraet")
            D.FERN = self.FN.Fernnetz(os.path.join(self.ordner, "leer.json"))
            self.assertEqual(post(f"/api/player/{gid}/image", {"fern": True})["code"], "fn_aus")
        finally:
            srv.shutdown(); srv.server_close()
            D.FERN, PL.basis_meta, D.tailscale_hier = alt
            PL.daten.clear(); PL.daten.update(PL._leer()); PL.einmal.clear()

    def test_agent(self):
        """Agent: tailscaled starten, mit dem Schlüssel aus einer Datei beitreten, Schlüssel löschen, Zustand sichern, melden."""
        import types, stat
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        o = self.ordner
        bin_ = os.path.join(o, "bin"); os.makedirs(bin_)
        with open(os.path.join(bin_, "tailscaled"), "w") as f:
            f.write("#!/bin/sh\nexec sleep 30\n")
        with open(os.path.join(bin_, "tailscale"), "w") as f:
            f.write(f"""#!{sys.executable}
import json, os, sys
o = {o!r}
a = sys.argv[1:]
open(o + "/aufrufe", "a").write(" ".join(a) + "\\n")
if "status" in a:
    if not os.path.exists(o + "/drin"):
        print(json.dumps({{"BackendState": "NeedsLogin"}})); sys.exit(0)
    print(json.dumps({{"BackendState": "Running", "Self": {{"TailscaleIPs": ["100.64.0.7", "fd7a:115c:a1e0::7"]}},
                      "Peer": {{"x": {{"TailscaleIPs": ["100.64.0.1"], "CurAddr": "203.0.113.5:41641", "Relay": "fra"}}}}}}))
elif "up" in a:
    datei = [x for x in a if x.startswith("--auth-key=file:")][0].split(":", 1)[1]
    if open(datei).read() != "tskey-auth-2": sys.exit(1)
    open(o + "/drin", "w").write("1")
    open(o + "/ts/tailscaled.state", "w").write("{{zustand}}")
""")
        for n in ("tailscaled", "tailscale"):
            os.chmod(os.path.join(bin_, n), stat.S_IRWXU)
        alt = (os.environ["PATH"], agent.Fernnetz.ORDNER, agent.Fernnetz.SOCK, agent.konfig_speichern, agent.netz, agent.schreiben_sicher)
        os.environ["PATH"] = bin_ + os.pathsep + os.environ["PATH"]
        agent.Fernnetz.ORDNER, agent.Fernnetz.SOCK = os.path.join(o, "ts"), os.path.join(o, "ts.sock")
        gespeichert = []
        agent.konfig_speichern = lambda k: gespeichert.append(json.loads(json.dumps(k)))
        agent.netz = lambda: ("kabel", "", None, "10.0.0.9")
        def schreiben(pfad, inhalt):
            with open(pfad, "wb") as d:
                d.write(inhalt)
        agent.schreiben_sicher = schreiben
        p = types.SimpleNamespace(k={"server": "http://100.64.0.1:8890", "hostname": "sc-praxis",
                                     "fern": {"art": "tailscale", "schluessel": "tskey-auth-2", "login": ""}})
        f = agent.Fernnetz(p)
        f.zustand = os.path.join(o, "ts", "tailscaled.state")
        f.dauerhaft = os.path.join(o, "boot-tailscale.state")
        try:
            t = time.time()
            f.schritt(t)
            self.assertIsNotNone(f.proc)
            f.schritt(t + 1)
            f.faden.join(10)
            self.assertEqual(gespeichert[-1]["fern"], {"art": "tailscale", "login": ""})     # Schlüssel verbraucht und gelöscht
            self.assertFalse(os.path.exists(os.path.join(o, "ts", "schluessel")))
            with open(os.path.join(o, "aufrufe")) as d:
                up = [z for z in d.read().splitlines() if z.split()[1:2] == ["up"]][0]
            self.assertIn("--hostname=sc-praxis --accept-dns=false --accept-routes=false", up)
            self.assertNotIn("tskey", up)                              # nie auf der Befehlszeile
            f.schritt(t + 30)
            self.assertEqual(f.bericht(), {"ip": "100.64.0.7", "weg": "direkt", "art": "tailscale", "fehler": ""})
            with open(f.dauerhaft) as d:
                self.assertEqual(d.read(), "{zustand}")
            os.remove(os.path.join(o, "drin"))                         # im Tailnet gelöscht (Player entfernt)
            p.zustand = "direkt"
            f.schritt(t + 60)
            self.assertEqual((p.zustand, f.bericht()["fehler"]), ("fern_weg", "abgemeldet"))
            self.assertIn("fern_weg", agent.TEXTE["de"])
            p.k["fern"]["login"] = "https://hs.example.org"
            self.assertIn("--login-server=https://hs.example.org", f.optionen(p.k["fern"]))
            p.k.pop("fern")
            self.assertIsNone(f.bericht())
        finally:
            if f.proc:
                f.proc.kill(); f.proc.wait()
            os.environ["PATH"], agent.Fernnetz.ORDNER, agent.Fernnetz.SOCK, agent.konfig_speichern, agent.netz, agent.schreiben_sicher = alt

    def test_agent_link(self):
        """Agent im Link-Modus: Tag abgelehnt → ohne Tag, Link melden (über das Heimnetz), danach Tailnet; entfernt → abmelden."""
        import types, stat
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        o = self.ordner
        bin_ = os.path.join(o, "bin"); os.makedirs(bin_)
        with open(os.path.join(bin_, "tailscaled"), "w") as f:
            f.write("#!/bin/sh\nexec sleep 30\n")
        with open(os.path.join(bin_, "tailscale"), "w") as f:
            f.write(f"""#!{sys.executable}
import json, os, sys, time
o = {o!r}
a = sys.argv[1:]
open(o + "/aufrufe", "a").write(" ".join(a) + "\\n")
if "status" in a:
    if os.path.exists(o + "/drin"):
        print(json.dumps({{"BackendState": "Running", "Self": {{"TailscaleIPs": ["100.64.0.9"]}}, "Peer": {{}}}}))
    else:
        print(json.dumps({{"BackendState": "NeedsLogin", "AuthURL": "https://login.tailscale.com/a/test123"}}))
elif "up" in a:
    if any(x.startswith("--advertise-tags") for x in a):
        sys.stderr.write("requested tags [tag:signagecast-player] are invalid or not permitted\\n"); sys.exit(1)
    time.sleep(20)
elif "logout" in a:
    open(o + "/abgemeldet", "w").write("1")
""")
        for n in ("tailscaled", "tailscale"):
            os.chmod(os.path.join(bin_, n), stat.S_IRWXU)
        alt = (os.environ["PATH"], agent.Fernnetz.ORDNER, agent.Fernnetz.SOCK, agent.netz)
        os.environ["PATH"] = bin_ + os.pathsep + os.environ["PATH"]
        agent.Fernnetz.ORDNER, agent.Fernnetz.SOCK = os.path.join(o, "ts"), os.path.join(o, "ts.sock")
        agent.netz = lambda: ("kabel", "", None, "10.0.0.9")
        k = {"server": "http://100.64.0.1:8890", "hostname": "sc-praxis", "schluessel": "00" * 32, "id": "abcd1234",
             "fern": {"art": "link", "lan": "http://signagecast.local:8890", "tag": "tag:signagecast-player"}}
        p = types.SimpleNamespace(k=k, server=agent.Server(k), zustand="start")
        f = agent.Fernnetz(p)
        f.zustand, f.dauerhaft = os.path.join(o, "ts", "tailscaled.state"), os.path.join(o, "boot.state")
        try:
            t = time.time()
            f.schritt(t)
            f.schritt(t + 30)                                          # NeedsLogin: Anmeldung mit Tag starten
            self.assertEqual(p.server.basis(), "http://signagecast.local:8890")       # bis dahin übers Heimnetz
            f.anmeldung.wait(10)
            f.schritt(t + 60)                                          # Tag abgelehnt → ohne Tag
            self.assertTrue(f.ohne_tag)
            self.assertNotIn("--advertise-tags=tag:signagecast-player", f.optionen(k["fern"]))
            self.assertEqual(f.bericht()["url"], "https://login.tailscale.com/a/test123")
            self.assertTrue(f.bericht()["ohne_tag"])
            open(os.path.join(o, "drin"), "w").close()                 # Nutzer hat freigegeben
            f.schritt(t + 90)
            self.assertEqual(p.server.basis(), "http://100.64.0.1:8890")
            self.assertEqual((f.bericht()["ip"], f.bericht()["url"]), ("100.64.0.9", ""))
            f.abmelden()                                               # in der Verwaltung entfernt (410)
            f.abmelden()
            with open(os.path.join(o, "aufrufe")) as d:
                self.assertEqual(d.read().count(" logout"), 1)
            self.assertTrue(os.path.exists(os.path.join(o, "abgemeldet")))
        finally:
            for x in (f.anmeldung, f.proc):
                if x and x.poll() is None:
                    x.kill(); x.wait()
            os.environ["PATH"], agent.Fernnetz.ORDNER, agent.Fernnetz.SOCK, agent.netz = alt


class Fernverwaltung043(unittest.TestCase):
    """Fernverwaltung (seit 0.43): gesendet → abgeholt → Ergebnis, ohne neuen Agent."""
    def setUp(self):
        import player as PL
        self.PL, d = PL, tempfile.mkdtemp()
        PL.DATEI, PL.ORDNER = os.path.join(d, "player.json"), os.path.join(d, "p")
        PL.daten.clear()
        PL.daten.update(PL._leer())
        PL.verlauf.clear(); PL.befehle.clear(); PL.stand.clear()
        self.g = PL.neu({"name": "Flur", "tv": "tv"}, {"tv"})

    def eintrag(self, was):
        return next(e for e in self.PL.verlauf[self.g["id"]] if e["was"] == was)

    def test_befehl_drei_stufen(self):
        PL, g = self.PL, self.g
        PL.befehl(g["id"], "bild", "anna")
        e = self.eintrag("bild")
        self.assertEqual((e["wer"], e["abgeholt"], e["fertig"]), ("anna", None, None))
        a = PL.melden(g, {}, "", None, None)
        self.assertTrue(e["abgeholt"]); self.assertIsNone(e["fertig"])
        PL.melden(g, {"ergebnisse": [{"id": a["befehle"][0]["id"], "art": "bild", "ok": False, "hinweis": "kein Bild"}]}, "", None, None)
        self.assertEqual((e["ok"], e["hinweis"]), (False, "kein Bild"))
        self.assertTrue(e["fertig"])

    def test_gleicher_befehl_ersetzt_den_alten(self):
        PL, g = self.PL, self.g
        PL.befehl(g["id"], "neustart"); PL.befehl(g["id"], "neustart")
        alt, neu = PL.verlauf[g["id"]][1], PL.verlauf[g["id"]][0]
        self.assertEqual((alt["hinweis"], neu["fertig"]), ("ersetzt", None))

    def test_einstellungen(self):
        PL, g = self.PL, self.g
        PL.aendern(g["id"], {"drehung": 90, "lautstaerke": 100, "name": "Flur 2"}, {"tv"})
        self.assertEqual([e["was"] for e in PL.verlauf[g["id"]]], ["drehung"])        # nur geänderte, nur am Pi wirksame
        PL.melden(g, {}, "", None, None)
        e = self.eintrag("drehung")
        self.assertEqual((e["alt"], e["wert"], e["ok"]), (0, 90, True))

    def test_anzeigemodus_wartet_auf_den_ist_zustand(self):
        PL, g = self.PL, self.g
        PL.aendern(g["id"], {"anzeige_modus": "direkt"}, {"tv"})
        e = self.eintrag("anzeige_modus")
        PL.melden(g, {"modus_ist": "stream", "browser": True}, "", None, None)
        self.assertTrue(e["abgeholt"]); self.assertIsNone(e["fertig"])
        e["abgeholt"] -= 20                                           # nächste Meldung
        PL.melden(g, {"modus_ist": "stream", "browser": True}, "", None, None)
        self.assertIsNone(e["fertig"])
        PL.melden(g, {"modus_ist": "direkt", "browser": True}, "", None, None)
        self.assertEqual((e["ok"], e["hinweis"]), (True, ""))

    def test_anzeigemodus_ohne_browser_und_zeitgrenze(self):
        PL, g = self.PL, self.g
        PL.aendern(g["id"], {"anzeige_modus": "direkt"}, {"tv"})
        e = self.eintrag("anzeige_modus")
        PL.melden(g, {"modus_ist": "stream"}, "", None, None)
        e["abgeholt"] -= 20
        PL.melden(g, {"modus_ist": "stream", "browser": False}, "", None, None)
        self.assertEqual((e["ok"], e["hinweis"]), (False, "kein_browser"))
        PL.aendern(g["id"], {"anzeige_modus": "stream"}, {"tv"})
        PL.aendern(g["id"], {"anzeige_modus": "direkt"}, {"tv"})
        e = PL.verlauf[g["id"]][0]
        self.assertEqual(PL.verlauf[g["id"]][1]["hinweis"], "ersetzt")
        PL.melden(g, {"modus_ist": "stream", "browser": True}, "", None, None)
        e["abgeholt"] -= 400
        PL.melden(g, {"modus_ist": "stream", "browser": True}, "", None, None)
        self.assertEqual((e["ok"], e["hinweis"]), (False, "keine_bestaetigung"))

    def test_wlan_und_speichern(self):
        PL, g = self.PL, self.g
        PL.wlan_wechseln(g["id"], {"ssid": "Praxis", "passwort": "abcdefgh"}, "anna")
        PL.melden(g, {"wlan_rev": 0}, "", None, None)
        e = self.eintrag("wlan")
        self.assertEqual((e["wert"], bool(e["abgeholt"])), ("Praxis", True))
        PL.melden(g, {"wlan_rev": 1, "ergebnisse": [{"art": "wlan", "rev": 1, "ok": False, "hinweis": "nicht_erreichbar"}]}, "", None, None)
        self.assertEqual((e["ok"], e["hinweis"]), (False, "nicht_erreichbar"))
        roh = open(PL.verlauf_pfad()).read()
        self.assertNotIn("abcdefgh", roh); self.assertNotIn("psk", roh)
        self.assertEqual(oct(os.stat(PL.verlauf_pfad()).st_mode & 0o777), "0o600")
        l = PL.liste(lambda g: [])[0]
        self.assertEqual((len(l["verlauf"]), type(l["zuletzt_vor"])), (1, int))

    def test_dienst_neustart_und_grenze(self):
        PL, g = self.PL, self.g
        for _ in range(25):
            PL.aendern(g["id"], {"lautstaerke": 50 if PL.daten["geraete"][0]["lautstaerke"] != 50 else 60}, {"tv"})
        PL.befehl(g["id"], "bild")
        self.assertEqual(len(PL.verlauf[g["id"]]), PL.VERLAUF_MAX)
        PL.verlauf_laden()
        self.assertEqual(PL.verlauf[g["id"]][0]["hinweis"], "dienst_neu")
        PL.entfernen(g["id"])
        self.assertNotIn(g["id"], PL.verlauf)
        self.assertEqual(json.load(open(PL.verlauf_pfad())), {})

    def test_browser_geraet_ohne_verlauf(self):
        PL = self.PL
        b = PL.neu({"name": "Kiosk", "tv": "tv", "modell": "browser"}, {"tv"})
        PL.aendern(b["id"], {"drehung": 90}, {"tv"})
        self.assertNotIn(b["id"], PL.verlauf)


class Wlan0421(unittest.TestCase):
    """0.42.1: Raspberry Pi OS lässt WLAN im NetworkManager aus, bis eine Region gesetzt ist – der Agent schaltet es ein."""
    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player"))
        from agent_hilfe import agent as _agent
        agent = _agent()
        self.agent = agent

    def test_funk_an_vor_den_netzen(self):
        agent, aufrufe = self.agent, []
        alt = agent.lauf
        agent.lauf = lambda *a, **kw: (aufrufe.append(a), (0, ""))[1]
        try:
            agent.wlan_verbindungen([{"ssid": "Netz", "psk": "a" * 64}], "DE")
        finally:
            agent.lauf = alt
        self.assertIn(("nmcli", "radio", "wifi", "on"), aufrufe)
        self.assertIn(("rfkill", "unblock", "wifi"), aufrufe)
        an = aufrufe.index(("nmcli", "radio", "wifi", "on"))
        neu = next(i for i, a in enumerate(aufrufe) if a[:3] == ("nmcli", "connection", "add"))
        self.assertLess(an, neu)

    def test_hotspot_schaltet_funk_ein(self):
        agent, aufrufe = self.agent, []
        alt = agent.lauf, agent.wlan_suchen
        agent.lauf = lambda *a, **kw: (aufrufe.append(a), (1, "Fehler"))[1]     # Hotspot scheitert danach – egal
        agent.wlan_suchen = lambda: []
        try:
            import types
            h = agent.Hotspot(types.SimpleNamespace(k={"name": "Test", "hotspot_pw": "x" * 10}, t=agent.TEXTE["de"]))
            try:
                h.starten()
            except Exception:
                pass
        finally:
            agent.lauf, agent.wlan_suchen = alt
        self.assertEqual(aufrufe[1], ("nmcli", "radio", "wifi", "on"))

    def test_image_schaltet_wlan_ein(self):
        bau = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player", "bauen.sh")).read()
        self.assertIn("WirelessEnabled=true", bau)


if __name__ == "__main__":
    unittest.main()
