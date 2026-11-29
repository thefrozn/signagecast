# Prüfstand für tests/test_endpunkte.py (seit 0.72.1): startet Datendienst, Pult-/Webhook-Port und Docker-Verwaltung
# in einem eigenen Prozess mit leerem Datenordner, ruft jeden Endpunkt aus endpunkte_liste.py einmal mit und (wo es einen
# Zugang gibt) einmal ohne gültige Anmeldung auf und schreibt das Ergebnis als JSON (Datei im ersten Argument).
# Abgeschottet: keine Verbindung außer zu 127.0.0.1, keine fremden Programme (subprocess), Pausen in Anfragen werden nur
# gezählt (z. B. die Bremse nach einem falschen Schlüssel), nicht abgewartet. So ist das Ergebnis überall gleich.
import errno, hashlib, hmac, http.client, http.server, json, os, re, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

HIER = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="sc-endpunkte-")
for k, v in {"SC_DATEN": "daten", "SC_EINSTELLUNGEN": "etc/einstellungen.json", "SC_MEDIAMTX": "etc/mediamtx.yml",
             "SC_HDMI_MARKE": "etc/hdmi", "SC_PLAYER_QUELLE": "player-quelle", "SC_CACHE": "cache"}.items():
    os.environ[k] = os.path.join(TMP, v)
os.makedirs(os.path.join(TMP, "daten"))
os.makedirs(os.path.join(TMP, "etc"))
os.environ.pop("SC_BETRIEB", None)
os.environ.pop("SC_VERWALTUNG_PORT", None)

# ---------- abschotten ----------
LOKAL = ("127.0.0.1", "::1", "localhost")
_connect, _connect_ex, _sendto, _gai = socket.socket.connect, socket.socket.connect_ex, socket.socket.sendto, socket.getaddrinfo


def _lokal(adresse):
    return not isinstance(adresse, tuple) or adresse[0] in LOKAL


def connect(self, adresse):
    if not _lokal(adresse):
        raise OSError(errno.ENETUNREACH, "Prüfstand: Netz gesperrt")
    return _connect(self, adresse)


def connect_ex(self, adresse):
    return _connect_ex(self, adresse) if _lokal(adresse) else errno.ENETUNREACH


def sendto(self, daten, *a):
    if not _lokal(a[-1]):
        raise OSError(errno.ENETUNREACH, "Prüfstand: Netz gesperrt")
    return _sendto(self, daten, *a)


def getaddrinfo(host, *a, **k):
    if host not in LOKAL and host is not None:
        raise socket.gaierror(socket.EAI_NONAME, "Prüfstand: Netz gesperrt")
    return _gai(host, *a, **k)


class Gesperrt:
    def __init__(self, befehl, *a, **k):
        raise FileNotFoundError(errno.ENOENT, "Prüfstand: Programme gesperrt", str((befehl or ["?"])[0]))


socket.socket.connect, socket.socket.connect_ex, socket.socket.sendto, socket.getaddrinfo = connect, connect_ex, sendto, getaddrinfo
subprocess.Popen = Gesperrt
pausen = []
_sleep = time.sleep


def sleep(s):
    if "process_request" in threading.current_thread().name:
        # Festgehalten wird nur die bewusste Bremse eines Anfrage-Bearbeiters (z. B. nach falschem Schlüssel) – nicht
        # Wartezeiten tieferer Funktionen (Wiederholversuche ohne Netz), die je nach Umgebung anders ausfallen.
        aufrufer = sys._getframe(1)
        if isinstance(aufrufer.f_locals.get("self"), http.server.BaseHTTPRequestHandler) or aufrufer.f_code.co_name == "ki_fehlversuch":
            pausen.append(s)
        return
    _sleep(s)


time.sleep = sleep

# ---------- Dienst starten ----------
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "app"))
sys.path.insert(0, HIER)
import endpunkte_liste as LISTE   # noqa: E402


def frei():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


PORT_D = frei()
os.environ["SC_PORT"] = str(PORT_D)
from dienst_ganz import D                # noqa: E402
import einstellungen as E         # noqa: E402
import player as PL               # noqa: E402
import verwaltung as VW           # noqa: E402

D.zustand["einstellungen"] = E.pruefen(dict(D.einst(), fernseher=[{"id": "tv", "name": "Wohnzimmer", "layout": "standard"}],
                                            webhook={"aktiv": True, "token": "W" * 32},
                                            pult={"zugaenge": [{"id": "abcd", "name": "Empfang", "meldung": True, "layout": True,
                                                                "schalten": True, "alarm": True}]}))
VW.K.einrichten_container()      # wie Docker: ein Konto (seit 0.75 benannte Konten)
server = {"d": D.Server(("127.0.0.1", PORT_D), D.Bearbeiter), "w": D.PultServer(("127.0.0.1", 0), D.WebhookBearbeiter),
          "v": VW.Server(("127.0.0.1", 0), VW.Bearbeiter)}
for s in server.values():
    threading.Thread(target=s.serve_forever, daemon=True).start()
PL.daten.clear()
PL.daten.update(PL._leer())
G = PL.neu({"name": "Flur", "tv": "tv", "anzeige_modus": "direkt"}, {"tv"})
G2 = PL.neu({"name": "Weg", "tv": "tv"}, {"tv"})
AKEY = PL.anzeige_schluessel(G)


def ki_schluessel():
    if "ki" not in ki_schluessel.__dict__:
        ki_schluessel.ki = D.KI.neu("Pruefstand", "code", "aendern")[1]
    return ki_schluessel.ki


def inhalt(k):
    if k == "@einstellungen":        # wie die Verwaltung: Einstellungen holen und unverändert zurückschicken
        return json.dumps(D.einst_aussen()).encode()
    if k == "@ki_code":              # Einmal-Code einer Claude-Desktop-Datei
        return json.dumps({"code": D.KI.neu("Desktop", "desktop", "lesen")[1]}).encode()
    if isinstance(k, bytes):
        return k
    return None if k is None else json.dumps(k).encode()


def zugang(art, mit, pfad, roh, kopf):
    """Kopfzeilen für den Zugangsweg – mit gültiger oder ohne Anmeldung."""
    if art == "verwaltung" and mit:
        kopf["X-SignageCast"] = "1"
    elif art == "webhook" and mit:
        kopf["Authorization"] = "Bearer " + D.einst()["webhook"]["token"]
    elif art == "pult":
        kopf["X-Pult"] = "1"
        if mit:
            t = "p" * 32
            D.pult_sitzungen[t] = {"zugang": "abcd", "bis": time.time() + 3600}
            kopf["Cookie"] = "sc_pult=" + t
    elif art == "ki" and mit:
        kopf["Authorization"] = "Bearer " + ki_schluessel()
    elif art == "anzeige" and mit:
        kopf["Cookie"] = "sc_anzeige=" + AKEY
    elif art == "geraet":
        zeit = str(int(time.time()))
        kopf.update({"X-Geraet": G["id"], "X-Zeit": zeit,
                     "X-Signatur": hmac.new(bytes.fromhex(G["schluessel"]), f"POST\n{pfad}\n{zeit}\n".encode() + (roh or b""),
                                            "sha256").hexdigest() if mit else "0" * 64})
    elif art == "sitzung" and mit:
        k = "s" * 43
        VW.sitzungen[k] = (time.time() + 3600, "admin")   # seit 0.75: (Ablauf, Konto)
        kopf["Cookie"] = "sc_sitzung=" + k
    if art == "sitzung":
        kopf["X-SignageCast"] = "1"          # schickt die Oberfläche der Docker-Verwaltung immer mit
    return kopf


def aufrufen(port, methode, pfad, k, art, mit, leeren=True):
    pfad = pfad.replace("{gid}", G["id"]).replace("{gid2}", G2["id"]).replace("{akey}", AKEY if mit else "f" * 32)
    roh = inhalt(k)
    kopf = {"Content-Type": "application/x-www-form-urlencoded" if port == "v" and pfad == "/anmelden" else "application/json"}
    zugang(art, mit, pfad.split("?")[0], roh, kopf)
    if leeren:                       # Bremsen (429) prüft erste_sperre() für sich
        for liste in (D.webhook_versuche, D.tv_koppel_versuche, D.KI_FEHLVERSUCHE):
            liste.clear()
    del pausen[:]
    anf = urllib.request.Request(f"http://127.0.0.1:{server[port].server_address[1]}{pfad}", data=roh, headers=kopf, method=methode)

    class OhneUmleiten(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **kw):
            return None
    try:
        with urllib.request.build_opener(OhneUmleiten).open(anf, timeout=120) as r:
            code, typ, daten, kopfe = r.status, r.headers.get("Content-Type") or "", r.read(), r.headers
    except urllib.error.HTTPError as f:
        code, typ, daten, kopfe = f.code, f.headers.get("Content-Type") or "", f.read(), f.headers
    except (http.client.HTTPException, ConnectionError) as f:     # Fehler im Bearbeiter: Verbindung ohne Antwort zu
        return {"code": "abbruch", "art": type(f).__name__}
    erg = {"code": code, "typ": typ.split(";")[0]}
    if kopfe.get("Location"):
        erg["ziel"] = kopfe["Location"].replace(G["id"], "{gid}").replace(AKEY, "{akey}").split("?")[0]
    if erg["typ"] == "application/json":
        try:
            j = json.loads(daten)
        except ValueError:
            j = None
        if isinstance(j, dict):
            erg["felder"] = sorted(j)
            if isinstance(j.get("ok"), bool):
                erg["ok"] = j["ok"]
            if isinstance(j.get("code"), str) and re.fullmatch(r"[a-z][a-z0-9_]*", j["code"]):   # Fehlercode, kein Kopplungscode
                erg["fehlercode"] = j["code"]
        else:
            erg["json"] = type(j).__name__
    else:
        erg["leer"] = not daten
        if port == "v" and erg["typ"] == "text/html" and b"Passwort / Password" in daten:
            erg["anmeldeseite"] = True        # Docker-Verwaltung ohne Sitzung zeigt statt der Seite die Anmeldung
    if pausen:
        erg["pause"] = round(sum(pausen), 1)
    return erg


ergebnis = {}
for name, port, methode, pfad, k, art in LISTE.ENDPUNKTE:
    if os.environ.get("SC_PRUEFSTAND_LAUT"):
        print("==", name, file=sys.stderr, flush=True)
    ergebnis[name] = {"mit": aufrufen(port, methode, pfad, k, art, True)}
    if art not in LISTE.OFFEN:
        ergebnis[name]["ohne"] = aufrufen(port, methode, pfad, k, art, False)


def erste_sperre(port, methode, pfad, k, art, mit, leeren=True):
    """Bremse: der wievielte Aufruf innerhalb einer Minute bekommt 429? (Listen vorher geleert)"""
    for liste in (D.webhook_versuche, D.tv_koppel_versuche, D.KI_FEHLVERSUCHE):
        liste.clear()
    for i in range(1, 200):
        e = aufrufen(port, methode, pfad, k, art, mit, leeren=False)
        if e["code"] == 429:
            return i
    return None


ergebnis["_bremsen"] = {
    "webhook_falsch": erste_sperre("w", "POST", "/meldung", {"text": "x"}, "webhook", False),
    "webhook_richtig": erste_sperre("w", "POST", "/meldung", {"text": "x"}, "webhook", True),
    "pult_angemeldet": erste_sperre("w", "GET", "/pult/liste", None, "pult", True),
    "pult_abgemeldet": erste_sperre("w", "GET", "/pult/liste", None, "pult", False),
    "test_info": erste_sperre("w", "GET", "/test/info", None, "offen", True),
    "tv_koppeln": erste_sperre("w", "POST", "/tv/koppeln", {"seite": "tv"}, "offen", True),
    "mcp_falsch": erste_sperre("w", "POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, "ki", False),
}
json.dump(ergebnis, open(sys.argv[1], "w"), indent=1, sort_keys=True)
os._exit(0)
