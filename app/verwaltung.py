# SignageCast – eigene Verwaltung (Port 19090). Liefert dieselbe Verwaltungsseite wie die Cockpit-Erweiterung aus und
# ersetzt die Cockpit-Funktionen, die sie braucht (cockpit.http, cockpit.language, cockpit.user), durch einen kleinen
# Ersatz (/base1/cockpit.js). Anfragen an /dienst/… reicht sie an den Datendienst (127.0.0.1:8080) weiter.
# Bis 0.74 nur im Docker-/Podman-Betrieb (http); seit 0.75 auf allen Installationsarten – außerhalb von Docker mit https
# (selbst erzeugtes Zertifikat des Pult-Ports) und erst, wenn es ein Konto gibt (bestehende Installationen ändern sich
# nicht; das erste Konto legt man in Cockpit unter Einstellungen › Konten & Zugang an).
# Schutz: benannte Konten (konten.py, PBKDF2), Sitzung als Cookie (HttpOnly, SameSite=Strict, bei https Secure); jede
# Anfrage an den Datendienst braucht zusätzlich den Kopf X-SignageCast: 1 (fremde Seiten können ihn ohne CORS-Freigabe
# nicht setzen). Den Namen des Kontos gibt sie als X-SignageCast-Benutzer weiter (Verlauf: wer hat was geändert).
# Seit 0.77 prüft sie vorher die Rolle des Kontos (rollen.py) – was die Rolle nicht darf, reicht sie gar nicht erst weiter.
# Seit 0.78 auch die Kanal-Liste eines Kontos mit „inhalte“ (rollen.kanal_rechte, Lage aus Einstellungen und Geräten),
# seit 0.82 samt seinen Kanalgruppen (konten.beschraenkung); seine Gruppen gehen als X-SignageCast-Gruppen mit.
# Docker-Startpasswort: SC_PASSWORT oder zufällig – steht dann bei jedem Start im Protokoll (docker logs), bis es
# geändert ist. Anmeldeversuche bremst zugang.py (20 je Minute und Adresse, 1,5 s nach jedem falschen).
import html, json, mimetypes, os, secrets, socket, sys, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import kompakt as KOMPAKT
import konten as K
import rollen as R


class Lage:
    """Was rollen.kanal_rechte über den Stand wissen muss (seit 0.78) – erst bei Bedarf gelesen."""

    def einst(self):
        import einstellungen as E
        return E.laden()

    def geraet_tv(self, gid):
        import player as P
        g = P.geraet(gid)
        return g.get("tv") if g else None

    def alarm_tvs(self):
        try:
            with urllib.request.urlopen(urllib.request.Request(DIENST + "/api/alarm", headers={"X-SignageCast": "1"}), timeout=10) as r:
                a = json.loads(r.read()).get("jetzt")
        except Exception:
            return [None]                                 # unbekannt: nur wer alle Kanäle hat, darf beenden
        return None if not a else a.get("tvs") or []


class Server(ThreadingHTTPServer):
    """Wie ThreadingHTTPServer, aber ohne Traceback, wenn der Browser die Verbindung abbricht (z. B. eine lange Anfrage
    beim Beenden einer Kette) – das ist normal (seit 0.32.1). Andere Fehler werden wie bisher protokolliert.
    Mit tls (seit 0.75, außerhalb von Docker) nur https; wer http spricht, bekommt eine Weiterleitung auf https."""
    tls = None
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)

    def finish_request(self, request, client_address):
        if not self.tls:
            return super().finish_request(request, client_address)
        try:
            request.settimeout(120)
            if request.recv(1, socket.MSG_PEEK) != b"\x16":          # kein TLS-Handshake: auf https umleiten
                kopf = request.recv(4096).decode("latin-1", "replace")
                host = next((z.split(":", 1)[1].strip() for z in kopf.split("\r\n") if z.lower().startswith("host:")), "")
                host = host if all(c.isalnum() or c in ".-:[]" for c in host) and host else "localhost"
                request.sendall(f"HTTP/1.1 301 Moved Permanently\r\nLocation: https://{host}/\r\nContent-Length: 0\r\n"
                                "Connection: close\r\n\r\n".encode())
                return
            request = self.tls.wrap_socket(request, server_side=True)
        except (OSError, ValueError):
            return
        try:
            self.RequestHandlerClass(request, client_address, self)
        finally:
            try:
                request.close()
            except OSError:
                pass


BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEITE = os.environ.get("SC_VERWALTUNG_DATEIEN", os.path.join(BASIS, "cockpit", "signagecast"))
CONTAINER = os.environ.get("SC_BETRIEB") == "container"
PORT = int(os.environ.get("SC_VERWALTUNG_PORT") or 19090)
DIENST = f"http://127.0.0.1:{os.environ.get('SC_PORT', '8080')}"
LADEN = {"/laden/player-image": "/api/player/image", "/laden/ki-datei": "/api/ki/datei",
         "/laden/sicherung": "/api/sicherung/datei", "/laden/ablage": "/api/ablage"}
SITZUNG_S = 30 * 86400
sitzungen = {}                 # Kennung -> (Ablaufzeit, Kontoname) (nur im Speicher: Neustart = neu anmelden)
sperre = threading.Lock()

# seit 0.45.1 ohne 'unsafe-inline' für Styles – wie Cockpit; Breiten usw. über Klassen bzw. element.style im Skript.
# Seit 0.88 frame-ancestors 'self' statt 'none' (Nutzer-Entscheidung 2026-12-04): das Seitenpanel lädt die Verwaltung in
# einem Rahmen derselben Adresse. Fremde Seiten können sie weiterhin nicht einbetten (Schutz vor Clickjacking bleibt).
CSP = ("default-src 'self'; img-src 'self' blob: data:; style-src 'self'; font-src 'self' data:; "
       "object-src 'none'; base-uri 'self'; form-action 'self'; frame-src 'self'; frame-ancestors 'self'")

# Live-Vorschau im Layout-Designer (seit 0.55): die TV-Seite in einem eingebetteten Fenster der Verwaltung. /tvseite/…
# reicht nur GET an den Datendienst weiter, OHNE den Kopf X-SignageCast – also nur, was auch ein Fernseher sieht.
CSP_TV = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
          "font-src 'self' data:; media-src 'self' blob:; frame-src https:; object-src 'none'; base-uri 'self'; frame-ancestors 'self'")

ERSATZ = """// Ersatz für die zwei Cockpit-Funktionen, die die Verwaltung nutzt (Docker/Podman-Betrieb)
"use strict";
window.cockpit = {
  language: navigator.language || "en",
  signagecastEigen: true,                     // ohne Cockpit (eigene Verwaltung)
  signagecastBetrieb: "{BETRIEB}",                // "container" (Docker/Podman) oder "server" (LXC, VM, ISO) – seit 0.75
  user: () => fetch("/verwaltung/info", { credentials: "same-origin" }).then((r) => r.json()).then((i) => ({ name: i.benutzer || "", rolle: i.rolle || "verwalten", kanaele: i.kanaele || [] })),
  http(port, opt) {
    const binaer = !!(opt && opt.binary);
    const anfrage = async (methode, pfad, params, inhalt, kopf) => {
      const q = params && Object.keys(params).length ? (pfad.includes("?") ? "&" : "?") + new URLSearchParams(params) : "";
      const r = await fetch("/dienst" + pfad + q, { method: methode, body: inhalt, credentials: "same-origin",
        headers: Object.assign({}, kopf || {}, { "X-SignageCast": "1" }) });
      if (r.status === 401) { location.reload(); throw new Error("Bitte neu anmelden"); }
      if (!r.ok) { const e = new Error((await r.text()) || r.statusText); e.status = r.status; throw e; }
      return binaer ? new Uint8Array(await r.arrayBuffer()) : r.text();
    };
    return { get: (p, params, k) => anfrage("GET", p, params, undefined, k),
             post: (p, inhalt, k) => anfrage("POST", p, null, inhalt, k) };
  },
};
"""

ANMELDUNG = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SignageCast</title><link rel="stylesheet" href="/tv.css"></head>
<body><header><h1>SignageCast</h1></header>
<main id="inhalt"><div class="karte anmeldung">
<form method="post" action="/anmelden">
<div class="zeile"><label for="name">Zugang / Account</label></div>
<div class="zeile"><input type="text" id="name" name="name" autocomplete="username" autocapitalize="none" spellcheck="false" value="{NAME}" {NAME_PFLICHT}></div>
<div class="zeile"><label for="pw">Passwort / Password</label></div>
<div class="zeile"><input type="password" id="pw" name="passwort" autofocus autocomplete="current-password" required></div>
{UHR}<div class="zeile"><button class="knopf haupt" type="submit">Anmelden / Log in</button></div>
{FEHLER}
{HILFE}
</form></div></main></body></html>
"""


# seit 0.98, nur im Inselbetrieb: Uhrzeit und Zeitzone des Browsers gehen mit der Anmeldung mit (cockpit/…/anmeldung.js)
UHR_FELDER = ('<input type="hidden" name="uhr"><input type="hidden" name="zone"><script src="/anmeldung.js"></script>\n')

HILFE_DOCKER = ('<p class="leise">Startpasswort (Zugang <code>admin</code>): <code>docker logs signagecast</code> (bzw. podman logs) '
                '· Initial password (account <code>admin</code>): see the container log.</p>')
HILFE_SERVER = ('<p class="leise">Zugänge legt man in der Verwaltung unter Einstellungen › Konten &amp; Zugang an (auch über Cockpit, '
                'Port 9090) · Accounts: Settings › Accounts &amp; access.</p>')


def anmeldeseite(fehler="", name=""):
    eins = len(K.liste()) == 1
    return (ANMELDUNG.replace("{FEHLER}", fehler).replace("{NAME}", html.escape(name))
            .replace("{NAME_PFLICHT}", "" if eins else "required")
            .replace("{UHR}", UHR_FELDER if KOMPAKT.insel() else "")
            .replace("{HILFE}", HILFE_DOCKER if CONTAINER else HILFE_SERVER))


def einrichten():
    """Docker/Podman: ohne Konto eines anlegen und das Startpasswort ins Protokoll schreiben, bis es geändert ist."""
    if not CONTAINER:
        return
    K.einrichten_container()
    pw = K.startpasswort()
    if pw:
        # zweisprachig: die NAS-Anleitungen verweisen auf „Startpasswort der Verwaltung“
        print(f"SignageCast – Startpasswort der Verwaltung (Zugang admin) / initial admin password (account admin): {pw}  "
              "(ändern unter Einstellungen → Konten & Zugang / change it under Settings → Accounts & access)", flush=True)


def uhr_uebernehmen(konto, uhr, zone, ab, knopf=False):
    """Seit 0.98 (Inselbetrieb): Uhrzeit des Browsers eines angemeldeten Kontos übernehmen – nie bei „Nur lesen“."""
    if not KOMPAKT.insel() or K.rechte(konto)[0] not in ("verwalten", "inhalte"):
        return False
    if not KOMPAKT.uhr_vom_browser(uhr, zone, time.monotonic() - ab, knopf):
        return False
    from tvseite import zeitzone_setzen
    zeitzone_setzen()
    return True


def abmelden_konto(name, ausser=None):
    """Alle Sitzungen eines Kontos beenden (Passwort geändert, Konto gelöscht) – bis auf die eigene."""
    with sperre:
        for k in [k for k, (_, n) in sitzungen.items() if n == name and k != ausser]:
            del sitzungen[k]


class Bearbeiter(BaseHTTPRequestHandler):
    server_version = "SignageCast"
    sys_version = ""

    def log_message(self, *a):
        pass

    def sitzung(self):
        for teil in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = teil.strip().partition("=")
            if k == "sc_sitzung":
                with sperre:
                    x = sitzungen.get(v)
                    if x and x[0] > time.time():
                        return v, x[1]
        return None

    def senden(self, code, inhalt=b"", art="text/plain; charset=utf-8", kopf=None, tv=False):
        if isinstance(inhalt, str):
            inhalt = inhalt.encode()
        self.send_response(code)
        self.send_header("Content-Type", art)
        self.send_header("Content-Length", str(len(inhalt)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "SAMEORIGIN")         # seit 0.88 auch die Verwaltung (Seitenpanel), nie fremd
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", CSP_TV if tv else CSP)
        for k, v in (kopf or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(inhalt)

    def inhalt(self, grenze=32 * 1024 * 1024):
        n = max(0, int(self.headers.get("Content-Length") or 0))   # -1 hieße read(-1): liest bis Verbindungsende (Audit S3)
        if n > grenze:
            raise ValueError("zu groß")
        return self.rfile.read(n) if n else b""

    def datei(self, pfad):
        ziel = os.path.realpath(os.path.join(SEITE, pfad.lstrip("/")))
        if not ziel.startswith(os.path.realpath(SEITE) + os.sep) or not os.path.isfile(ziel):
            return self.senden(404, "nicht gefunden")
        art = mimetypes.guess_type(ziel)[0] or "application/octet-stream"
        if art.startswith("text/") or art in ("application/javascript", "application/json"):
            art += "; charset=utf-8"
        self.senden(200, open(ziel, "rb").read(), art)

    def weiterreichen(self):
        if not self.sitzung():
            return self.senden(401, "abgemeldet")
        if self.headers.get("X-SignageCast") != "1":
            return self.senden(403, "Kopf X-SignageCast fehlt")
        name = self.sitzung()[1]
        kopf = {"X-SignageCast": "1", "X-SignageCast-Benutzer": name}   # Name aus der Sitzung, nie vom Browser
        if self.headers.get("Content-Type"):
            kopf["Content-Type"] = self.headers["Content-Type"]
        grenze = 420 * 1024 * 1024 if self.path.startswith("/dienst/api/sicherung/zip") else 32 * 1024 * 1024
        rolle, kanaele, gruppen = K.beschraenkung(name)   # seit 0.82: kanaele None = alle, sonst samt Gruppen
        if rolle != "verwalten" and self.command == "POST" and self.path.startswith("/dienst/api/sicherung/zip"):
            self.close_connection = True                  # große Sicherung gar nicht erst lesen
            return self.abgelehnt(rolle)
        daten = self.inhalt(grenze) if self.command == "POST" else None
        pfad = urllib.parse.urlparse(self.path).path[len("/dienst"):]
        if not R.erlaubt(rolle, self.command, pfad, daten or b""):
            return self.abgelehnt(rolle)
        if rolle != "verwalten" and pfad == "/api/einstellungen" and not R.ha_frei(daten or b"", Lage().einst()):
            return self.abgelehnt(rolle)                  # seit 0.92.1: HA-Felder eines Kanals nur „Verwalten“ (Audit S5)
        if kanaele is not None:                           # seit 0.82: der Datendienst zeigt nur diese Gruppen
            kopf["X-SignageCast-Gruppen"] = ",".join(gruppen) or "-"
        if kanaele is not None and self.command == "POST":
            try:
                ok, daten = R.kanal_rechte(kanaele, pfad, daten or b"", Lage(), gruppen)
            except Exception:
                ok = False                                # im Zweifel nicht weiterreichen
            if not ok:
                return self.abgelehnt(rolle, "z_kanal")
        anf = urllib.request.Request(DIENST + self.path[len("/dienst"):], data=daten, headers=kopf, method=self.command)
        try:
            with urllib.request.urlopen(anf, timeout=120) as r:
                self.senden(r.status, r.read(), r.headers.get("Content-Type") or "application/octet-stream")
        except urllib.error.HTTPError as e:
            self.senden(e.code, e.read(), e.headers.get("Content-Type") or "text/plain; charset=utf-8")
        except Exception as e:
            self.senden(502, f"Datendienst nicht erreichbar: {e}")

    def abgelehnt(self, rolle, code="z_rolle"):
        """Die Rolle darf das nicht (seit 0.77): POST wie die Fehler des Datendienstes (200, ok=false), sonst 403.
        z_kanal (seit 0.78): das Konto ist auf Kanäle beschränkt und die Anfrage betrifft einen anderen."""
        de = {"verwalten": "Verwalten", "inhalte": "Inhalte", "lesen": "Nur lesen"}.get(rolle or "", "?")
        if self.command == "POST":
            text = ("Das darf dein Zugang nicht (nur bestimmte Kanäle) / your account is limited to certain channels"
                    if code == "z_kanal" else f"Das darf dein Zugang nicht (Rolle „{de}“) / your account's role does not allow this")
            return self.senden(200, json.dumps({"ok": False, "code": code, "p": {"rolle": de}, "fehler": text}), "application/json")
        return self.senden(403, f"Das darf dein Zugang nicht (Rolle „{de}“) / your account's role does not allow this")

    def tvseite(self):
        """TV-Seite für die Live-Vorschau (seit 0.55): nur angemeldet, nur GET, ohne Verwaltungs-Kopf."""
        if not self.sitzung():
            return self.senden(401, "abgemeldet")
        if self.path.startswith(("/tvseite/durchsage.json", "/tvseite/durchsage/")):   # Vorschau holt keine Durchsagen/Aufrufe
            return self.senden(404, "nicht gefunden")
        try:
            with urllib.request.urlopen(urllib.request.Request(DIENST + self.path[len("/tvseite"):]), timeout=60) as r:
                csp = r.headers.get("Content-Security-Policy")     # Bilder aus Quellen: sandbox durchreichen (Audit S11)
                self.senden(r.status, r.read(), r.headers.get("Content-Type") or "application/octet-stream", tv=True,
                            kopf={"Content-Security-Policy": csp} if csp else None)
        except urllib.error.HTTPError as e:
            self.senden(e.code, e.read(), e.headers.get("Content-Type") or "text/plain; charset=utf-8", tv=True)
        except Exception as e:
            self.senden(502, f"Datendienst nicht erreichbar: {e}")

    def strom(self, ziel):
        """Großen Download (Player-Image, seit 0.23) direkt durchreichen, ohne ihn im Speicher zu sammeln."""
        s = self.sitzung()
        if not s:
            return self.senden(401, "abgemeldet")
        rolle = K.rechte(s[1])[0]
        if not R.erlaubt(rolle, "GET", ziel.split("?")[0]):
            return self.abgelehnt(rolle)
        try:
            r = urllib.request.urlopen(urllib.request.Request(DIENST + ziel, headers={"X-SignageCast": "1"}), timeout=120)
        except urllib.error.HTTPError as e:
            return self.senden(e.code, e.read(), e.headers.get("Content-Type") or "text/plain; charset=utf-8")
        except Exception as e:
            return self.senden(502, f"Datendienst nicht erreichbar: {e}")
        with r:
            self.send_response(200)
            for k in ("Content-Type", "Content-Disposition"):
                if r.headers.get(k):
                    self.send_header(k, r.headers[k])
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            while True:
                teil = r.read(1 << 20)
                if not teil:
                    break
                self.wfile.write(teil)

    def api(self):
        """Öffentliche API /api/v1 (seit 0.80): eigene Prüfstelle (api_v1.pruefen), keine Sitzung, keine Cookies."""
        import api_v1 as API
        try:
            roh = self.inhalt(API.MAX_KOERPER) if self.command not in ("GET", "HEAD") else b""
        except ValueError:
            self.close_connection = True
            return self.senden(413, json.dumps({"fehler": {"code": "zu_gross", "text": "Anfrage zu groß"}}), "application/json")
        status, antwort, kopf = API.bearbeiten(self.command, self.path, self.headers, roh, bool(self.server.tls), self.client_address[0])
        self.senden(status, json.dumps(antwort, ensure_ascii=False), "application/json; charset=utf-8", kopf=kopf)

    def do_GET(self):
        pfad = urllib.parse.urlparse(self.path).path
        if pfad.startswith("/api/v1/"):
            return self.api()
        if pfad in LADEN:                            # echte Downloads (Player-Image, seit 0.40.1 auch .mcpb und Sicherung)
            return self.strom(LADEN[pfad] + "?" + urllib.parse.urlparse(self.path).query)
        if pfad.startswith("/dienst/"):
            return self.weiterreichen()
        if pfad.startswith("/tvseite/"):
            return self.tvseite()
        if pfad == "/base1/cockpit.js":
            return self.senden(200, ERSATZ.replace("{BETRIEB}", "container" if CONTAINER else "server"), "application/javascript; charset=utf-8")
        if pfad == "/verwaltung/info":
            s = self.sitzung()
            if not s:
                return self.senden(401, "abgemeldet")
            eigen = next((k for k in K.liste() if k["name"] == s[1]), {})
            return self.senden(200, json.dumps({"startpasswort": bool(eigen.get("startpasswort")), "benutzer": s[1],
                                                "rolle": eigen.get("rolle") or R.STANDARD, "kanaele": eigen.get("kanaele") or []}),
                               "application/json")
        if pfad in ("/", "/index.html"):
            if not self.sitzung():
                return self.senden(200, anmeldeseite(), "text/html; charset=utf-8")
            return self.datei("index.html")
        self.datei(pfad)

    do_HEAD = do_GET

    def do_PUT(self):
        if urllib.parse.urlparse(self.path).path.startswith("/api/v1/"):
            return self.api()
        self.senden(405, "Methode nicht erlaubt")

    do_PATCH = do_DELETE = do_PUT

    def do_POST(self):
        pfad = urllib.parse.urlparse(self.path).path
        if pfad.startswith("/api/v1/"):
            return self.api()
        if pfad.startswith("/dienst/"):
            return self.weiterreichen()
        if pfad == "/anmelden":
            ab = time.monotonic()
            try:                                              # erst lesen – sonst bricht die Verbindung bei 429 ab
                f = urllib.parse.parse_qs(self.inhalt(4096).decode())
            except ValueError:
                f = {}
            try:
                ZG.bremse(self, "verwaltung")                 # 20 Versuche je Minute und Adresse (seit 0.75)
            except ZG.Abgelehnt as a:
                return self.senden(a.code, anmeldeseite('<p class="schlecht">Zu viele Versuche – bitte eine Minute warten / '
                                                         'Too many attempts – please wait a minute</p>'), "text/html; charset=utf-8")
            name, pw = f.get("name", [""])[0], f.get("passwort", [""])[0]
            konto = K.pruefen(name, pw)
            if konto:
                # vor der Sitzung: ein Sprung der Uhr um Monate (Pi nach langer Pause) ließe sie sonst gleich ablaufen
                uhr_uebernehmen(konto, f.get("uhr", [""])[0], f.get("zone", [""])[0], ab)
                kennung = secrets.token_urlsafe(32)
                with sperre:
                    jetzt = time.time()
                    for k in [k for k, (a, _) in sitzungen.items() if a < jetzt]:
                        del sitzungen[k]
                    sitzungen[kennung] = (jetzt + SITZUNG_S, konto)
                sicher = "; Secure" if self.server.tls else ""
                return self.senden(303, "", kopf={"Location": "/", "Set-Cookie":
                                   f"sc_sitzung={kennung}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SITZUNG_S}{sicher}"})
            time.sleep(1.5)          # Raten bremsen
            return self.senden(401, anmeldeseite('<p class="schlecht">Zugang oder Passwort falsch / Wrong account or password</p>', name),
                               "text/html; charset=utf-8")
        if pfad == "/abmelden":
            k = self.sitzung()
            if k:
                with sperre:
                    sitzungen.pop(k[0], None)
            return self.senden(303, "", kopf={"Location": "/", "Set-Cookie": "sc_sitzung=; Path=/; Max-Age=0"})
        if pfad == "/verwaltung/uhr":                 # seit 0.98: Knopf „Uhrzeit vom Handy übernehmen“ (nur Inselbetrieb)
            ab, s = time.monotonic(), self.sitzung()
            if not s:
                return self.senden(401, "abgemeldet")
            if self.headers.get("X-SignageCast") != "1":
                return self.senden(403, "Kopf X-SignageCast fehlt")
            if K.rechte(s[1])[0] not in ("verwalten", "inhalte"):
                return self.abgelehnt(K.rechte(s[1])[0])
            try:
                d = json.loads(self.inhalt(4096) or b"{}")
            except ValueError:
                d = {}
            ok = isinstance(d, dict) and uhr_uebernehmen(s[1], d.get("uhr"), d.get("zone"), ab, knopf=True)
            if ok:
                with sperre:                          # die eigene Sitzung überlebt den Sprung
                    sitzungen[s[0]] = (time.time() + SITZUNG_S, s[1])
            return self.senden(200, json.dumps({"ok": ok}), "application/json")
        if pfad == "/verwaltung/passwort":
            s = self.sitzung()
            if not s:
                return self.senden(401, "abgemeldet")
            if self.headers.get("X-SignageCast") != "1":
                return self.senden(403, "Kopf X-SignageCast fehlt")
            try:
                d = json.loads(self.inhalt(4096) or b"{}")
            except ValueError:
                d = {}
            alt, neu = str(d.get("alt", "")), str(d.get("neu", ""))
            if K.pruefen(s[1], alt) != s[1]:
                time.sleep(1.5)
                return self.senden(200, json.dumps({"ok": False, "fehler": "altes Passwort falsch"}), "application/json")
            try:
                K.passwort(s[1], neu)
            except K.Fehler:
                return self.senden(200, json.dumps({"ok": False, "fehler": "mindestens 8 Zeichen"}), "application/json")
            abmelden_konto(s[1], ausser=s[0])  # andere Sitzungen dieses Kontos abmelden, diese behalten
            return self.senden(200, json.dumps({"ok": True}), "application/json")
        self.senden(404, "nicht gefunden")


_laeuft = threading.Lock()
server = None


def starten(port=PORT, tls=None):
    """Verwaltung starten (blockiert). tls = ssl.SSLContext (außerhalb von Docker) oder None (http)."""
    global server
    einrichten()
    try:
        srv = Server(("0.0.0.0", port), Bearbeiter)
    except OSError as f:
        print(f"Verwaltung: Port {port} nicht verfügbar ({f})", flush=True)
        return
    srv.tls = tls
    server = srv
    print(f"Verwaltung auf Port {port} ({'https' if tls else 'http'})", flush=True)
    srv.serve_forever()


def einschalten(tls=None):
    """Außerhalb von Docker: einmal starten, sobald es ein Konto gibt (beim Start des Dienstes und nach dem ersten
    angelegten Konto). Gibt True zurück, wenn die Verwaltung läuft oder gerade gestartet wurde."""
    import apitoken as AT
    if not K.vorhanden() and not AT.an():               # seit 0.80 auch für die öffentliche API (https)
        return False
    with _laeuft:
        if server is None and not getattr(einschalten, "gestartet", False):
            einschalten.gestartet = True
            threading.Thread(target=starten, args=(PORT, tls), daemon=True).start()
    return True


import zugang as ZG   # noqa: E402  (unten: zugang braucht kern, kern nicht verwaltung)
