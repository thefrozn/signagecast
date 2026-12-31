# SignageCast – Datendienst: gemeinsamer Zustand (Einstellungen, Pfade, geteilte Objekte) und kleine Helfer.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import json, os, re, socket, subprocess, sys, threading, time
from streams import DATEN, Streams
from ha import HA
from http.server import ThreadingHTTPServer
import benachrichtigung as BN
import bewertungen as BW
import durchsage as DS
import einstellungen as E
import fernnetz as FN
import kizugang as KZ
import kompakt as KOMPAKT
import layouts as L
import meldung as M
import netz as NZ
import protokoll as PR
import quellen as Q
import speicherorte as SO
import todo as TD
import wetter as W


class Server(ThreadingHTTPServer):
    """Wie ThreadingHTTPServer, aber ohne Traceback, wenn der Browser die Verbindung abbricht (z. B. eine lange Anfrage
    beim Beenden einer Kette) – das ist normal (seit 0.32.1). Andere Fehler werden wie bisher protokolliert."""
    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


class PultServer(Server):
    """Port des Pults/Webhooks (seit 0.40 auch MCP im Heimnetz): versteht http und https auf demselben Port. Ob eine
    Verbindung TLS spricht, steht im ersten Byte (0x16 = Handshake). Ohne Zertifikat (tls=None) nur http."""
    tls = None

    def finish_request(self, request, client_address):
        verpackt = None
        try:
            request.settimeout(120)
            if self.tls and request.recv(1, socket.MSG_PEEK) == b"\x16":
                request = verpackt = self.tls.wrap_socket(request, server_side=True)
        except (OSError, ValueError):
            return
        try:
            self.RequestHandlerClass(request, client_address, self)
        finally:
            if verpackt is not None:
                try:
                    verpackt.close()
                except OSError:
                    pass

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.path.join(BASIS, "www")
VERSION = open(os.path.join(BASIS, "VERSION")).read().strip() if os.path.exists(os.path.join(BASIS, "VERSION")) else "dev"
MEDIAMTX_YML = os.environ.get("SC_MEDIAMTX", "/etc/signagecast/mediamtx.yml")
MEDIAMTX_VORLAGE = os.path.join(BASIS, "render", "mediamtx.yml")
HLS_PORT = int(os.environ.get("SC_STREAM_PORT", "8888"))   # Stream für die Fernseher (MediaMTX); änderbar über SC_STREAM_PORT
PROJEKT = "thefrozn/signagecast"            # GitHub: Projektseite, Fehlermeldungen, Hinweis auf neue Versionen
CONTAINER = os.environ.get("SC_BETRIEB") == "container"     # Docker/Podman statt LXC
START = time.time()

zustand = {"einstellungen": E.laden(), "kodier_fehler": {}, "probe": {}, "ha_teil": {"wetter": {}, "vorhersage": [], "werte": {}},
           "vorhersage": [], "vh_zeit": 0, "kalender": {}, "wache": {}, "cpu": None, "ha_fehler": None}
BILDER = os.path.join(DATEN, "bilder")
Q.DATEIEN = os.path.join(DATEN, "quelldateien")       # hochgeladene Dateien der Datenquellen (seit 0.26)
BW.ZAEHLER = os.path.join(DATEN, "google-abrufe.json")  # Google-Abrufe je Monat (seit 0.89, nur Zahlen, nie Inhalte)
met = W.MetWetter()
zeit_neu = threading.Event()
wetter_neu = threading.Event()
sperre = threading.Lock()
einst_sperre = threading.RLock()         # seit 0.92.1: lesen → ändern → speichern der Einstellungen, nie zwei zugleich (Audit D1)
neu_liste = threading.Event()
einspieler_neu = threading.Event()


def einst():
    return zustand["einstellungen"]


def einst_aussen():
    """Einstellungen für die Verwaltung: geheime Kopfzeilen der Datenquellen und das Sicherungs-Passwort nur als ••••."""
    e = einst()
    return dict(e, quellen=Q.maskieren(e["quellen"]),
                sicherung=dict(e["sicherung"], passwort=Q.MASKE if e["sicherung"]["passwort"] else ""),
                webhook=dict(e["webhook"], token=Q.MASKE if e["webhook"]["token"] else ""),
                suche=dict(e["suche"], api_schluessel=Q.MASKE if e["suche"]["api_schluessel"] else ""),
                google={"gesetzt": bool(e["google"]["schluessel"]), "kostenlos": e["google"]["kostenlos"],   # seit 0.89: nie der
                        "grenze": e["google"]["grenze"]},                                             # Schlüssel, nicht einmal maskiert
                benachrichtigung=bn_geheim(e["benachrichtigung"], lambda w: Q.MASKE if w else ""),
                pult=dict(e["pult"], zugaenge=[dict(z, passwort=Q.MASKE if z["passwort"] else "") for z in e["pult"]["zugaenge"]]))


def bn_geheim(b, ersatz):
    """Kopie der Benachrichtigungs-Einstellungen mit ersetzten Geheimnissen (Bot-Token, SMTP-Passwort)."""
    b = json.loads(json.dumps(b))
    for kanal, feld in BN.GEHEIM:
        if isinstance(b.get(kanal), dict) and feld in b[kanal]:
            b[kanal][feld] = ersatz(b[kanal][feld])
    return b


def pult_behalten(neu):
    """Pult-Zugänge: neues Passwort (passwort_neu) hashen, sonst den vorhandenen Hash (gleiche id) behalten."""
    if not (isinstance(neu, dict) and isinstance(neu.get("pult"), dict) and isinstance(neu["pult"].get("zugaenge"), list)):
        return
    alt = {z["id"]: z["passwort"] for z in einst()["pult"]["zugaenge"]}
    for z in neu["pult"]["zugaenge"]:
        if not isinstance(z, dict):
            continue
        pw = str(z.pop("passwort_neu", "") or "")
        if pw:
            if len(pw) < 6:
                raise E.Fehler("e_pult_pw")
            z["passwort"] = DS.passwort_hash(pw)
        elif z.get("passwort") in (None, "", Q.MASKE):
            z["passwort"] = alt.get(z.get("id"), "")


def bn_behalten(neu, auch_leer=False):
    """Maskierte (beim Einspielen ohne Geheimnisse auch leere) Geheimnisse durch die vorhandenen ersetzen."""
    if isinstance(neu, dict) and isinstance(neu.get("benachrichtigung"), dict):
        alt = einst()["benachrichtigung"]
        for kanal, feld in BN.GEHEIM:
            k = neu["benachrichtigung"].get(kanal)
            if isinstance(k, dict) and feld in k and (k[feld] == Q.MASKE or auch_leer and not k[feld]):
                k[feld] = alt[kanal][feld]


qn = Q.Quellen(lambda: einst(), os.path.join(DATEN, "verlauf.json"))
TODO = TD.Liste(os.path.join(DATEN, "todo.json"))   # ausgeblendete Einträge von „Zu erledigen“ (seit 0.35)
NETZ = NZ.Wache(bedarf=lambda: einst()["video"]["aktiv"] and any(t["video"] for t in einst()["fernseher"]))   # Internet? (seit 0.38)
PROTOKOLL = PR.Protokoll(os.path.join(DATEN, "protokoll.json"))          # wer hat wann was geändert (seit 0.38)
VERSIONEN = PR.Versionen(os.path.join(DATEN, "layout-versionen.json"))   # alte Fassungen der Layouts (seit 0.38)
KI = KZ.Zugaenge(os.path.join(DATEN, "ki-zugaenge.json"))                 # verbundene Computer für MCP im Heimnetz (seit 0.40)
FERN = FN.Fernnetz(os.path.join(DATEN, "fernnetz.json"))                  # Player an anderem Standort per Tailscale/Headscale (seit 0.41)
ORTE = SO.Speicherorte(os.path.join(DATEN, "speicherorte.json"))          # NAS/Cloud/Server-Ordner für Dateidialoge (seit 0.48)
Q.SPEICHERORT_LESEN = lambda ort, pfad, n: ORTE.lesen(ort, pfad, n, DATEN)
SO_LESEN_MAX = 25 * 2 ** 20                       # „Aus Speicherort“ über den Browser (CSV, Playlist, Layout …): höchstens 25 MB


def fern(aufruf, *a):
    """Fernnetz-Aufruf; Fehler als Meldung für die Verwaltung."""
    try:
        return aufruf(*a)
    except FN.Fehler as f:
        raise M.Meldung(f.code, d=f.innen) from None


def tailscale_hier():
    """Tailscale auf diesem Server: {"ip", "tun"} oder None (nicht installiert, z. B. im Container).
    tun = False heißt Userspace-Modus (--tun=userspace-networking): dann reicht tailscaled Verbindungen aus dem Tailnet
    an 127.0.0.1 weiter – auch an die Verwaltungs-API (127.0.0.1:8080, ohne Anmeldung). Das darf nie sein."""
    try:
        r = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=5)
        d = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(d, dict) or "TUN" not in d:
        return None
    s = d.get("Self") or {}
    ips = s.get("TailscaleIPs") or []
    konto = ((d.get("User") or {}).get(str(s.get("UserID"))) or {}).get("LoginName", "")
    return {"ip": next((a for a in ips if FN._adresse_ok(a)), ""), "tun": bool(d.get("TUN")),
            "laeuft": d.get("BackendState") == "Running", "zustand": d.get("BackendState", ""),
            "url": d.get("AuthURL", "") if re.match(r"https?://", str(d.get("AuthURL", ""))) else "",
            "name": s.get("HostName", ""), "konto": konto, "tailnet": (d.get("CurrentTailnet") or {}).get("Name", "")}


TS_ANMELDUNG = {"proc": None}


def tailscale_anmelden():
    """Server per Link ins Tailnet (seit 0.42): tailscale up im Hintergrund (als Dienst-Benutzer – dafür setzt die
    Einrichtung --operator), dann den Anmelde-Link aus tailscale status lesen. Der Nutzer öffnet ihn und meldet sich an."""
    h = tailscale_hier()
    if not h:
        raise M.Meldung("fn_kein_tailscale")
    if not h["tun"]:
        raise M.Meldung("fn_userspace")
    if h["laeuft"]:
        return h
    p = TS_ANMELDUNG["proc"]
    if not p or p.poll() is not None:
        TS_ANMELDUNG["proc"] = p = subprocess.Popen(
            ["tailscale", "up", "--accept-dns=false", "--hostname=" + (h["name"] or "signagecast"), "--timeout=900s"]
            + (["--login-server=" + FERN.k["url"]] if FERN.k["url"] else []),
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    for _ in range(30):
        time.sleep(0.5)
        h = tailscale_hier() or h
        if h["url"] or h["laeuft"]:
            return h
        if p.poll() is not None:
            fehler = (p.stderr.read() or "")[-300:]
            raise M.Meldung("fn_operator" if re.search(r"access denied|operator|permission", fehler, re.I) else "fn_anmeldung", d=fehler.strip())
    raise M.Meldung("fn_anmeldung", d="kein Anmelde-Link")


def fern_sicher():
    """Fernstandorte nur, wenn Tailscale hier nicht im Userspace-Modus läuft (sonst wäre die Verwaltungs-API offen)."""
    h = tailscale_hier()
    if h and not h["tun"]:
        raise M.Meldung("fn_userspace")
layout_vorrang = {}                                # tv -> {"layout", "bis", "von"}: vom Pult gewählt (seit 0.38, nur im Speicher)


def layout_fuer(t, layouts=None):
    """Layout, das der Fernseher jetzt zeigt: vom Pult vorübergehend gewähltes vor Zeitplan, Karussell und Grundlayout."""
    layouts = layouts if layouts is not None else einst()["layouts"]
    v = layout_vorrang.get(t["id"])
    if v and v["bis"] > time.time():
        l = next((x for x in layouts if x["id"] == v["layout"]), None)
        if l:
            return l
    if KOMPAKT.uhr_unbekannt():                  # seit 0.98 (Inselbetrieb): ohne Uhrzeit kein Zeitplan und kein Karussell
        return L.aktuelles_layout({"layout": t.get("layout")}, layouts, "00:00")
    # seit 0.86: auf dem Kompakt-Image bis zum ersten Uhrabgleich die zuletzt gültige Uhrzeit (sonst die echte)
    return L.aktuelles_layout(t, layouts, KOMPAKT.plan_uhrzeit())


ha = HA(lambda: einst()["ha"]["url"])
streams = Streams(einst)
streams.melden = lambda aktion, detail: PROTOKOLL.eintragen("SignageCast", "system", aktion, detail, laenge=1500)


def fernseher(tv_id=None):
    """Einstellungen eines Fernsehers (ohne Kennung: der erste)."""
    liste = einst()["fernseher"]
    return next((t for t in liste if t["id"] == tv_id), None) if tv_id else liste[0]
