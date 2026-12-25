# SignageCast – Datendienst: Zugangsprüfung (seit 0.72.5). Die eine Stelle für Anmeldung und Rechte – jede Anfrage an den
# Datendienst (127.0.0.1:8080) und an den Pult-/Webhook-Port (8890) läuft hier durch, bevor ein Endpunkt sie sieht; kein
# Endpunkt prüft selbst. Wege (siehe SECURITY.md und tests/endpunkte_liste.py):
#   verwaltung    Verwaltungs-API: Kopf X-SignageCast: 1 (setzen nur Cockpit und die Docker-Verwaltung; fremde Seiten
#                 können ihn ohne CORS-Freigabe nicht senden)
#   webhook       /meldung, /alarm: Webhook-Schlüssel (Authorization: Bearer … oder ?token=…)
#   pult          /pult/…: Schutz gegen fremde Formulare (X-Pult: 1), Pult-Sitzung, Recht je Aktion (PULT_RECHTE)
#   ki            /mcp: kein Browser (Origin), Sperre nach Fehlversuchen, Schlüssel eines verbundenen Computers
#   ki_koppeln    /mcp/koppeln: wie ki, aber ohne Schlüssel – der Endpunkt tauscht den Einmal-Code (die Anmeldung selbst)
#   geraet        /player/…: signierte Anfrage eines Players (Schlüssel des Geräts, Zeit ± 5 min)
#   anzeige_link  /anzeige/<Schlüssel>: Anzeige-Schlüssel eines Geräts
#   anzeige       Direktmodus über das Cookie sc_anzeige: nur der eigene Kanal, nur Dateien der TV-Seite, nur seine Kameras
#   seite         Meldungen der TV-Seite an den Datendienst (seit 0.84 /wiedergabe): nur 127.0.0.1, nie mit dem Kopf der Verwaltung
# Bremse auch für die Anmeldung an der eigenen Verwaltung (verwaltung.py, seit 0.75).
# Bewusst offen: TV-Seite und Meldungen der TV-Seite an 127.0.0.1:8080, Leistungstest, Kopplungsseiten, Pult-Anmeldung.
# Abgelehnt wird mit Abgelehnt(code, antwort, pause, kopf) – der Bearbeiter antwortet damit (Pause = Bremse gegen Raten).
import hmac, re, ssl, time, urllib.parse

webhook_versuche = {}                             # IP -> [Zeitpunkte] (höchstens 20 Anfragen je Minute)
tv_koppel_versuche = {}                           # seit 0.70: IP -> [Zeitpunkte] der Kopplungsseite (Nachfragen alle 3 s)
verwaltung_versuche = {}                          # seit 0.75: IP -> [Zeitpunkte] der Anmeldung an der eigenen Verwaltung
pult_versuche = []                                # seit 0.92.1: Pult-Anmeldungen, alle Adressen zusammen (Audit S14)
KI_FEHLVERSUCHE = {}                              # IP -> [Zeitpunkte] falscher Schlüssel/Code (höchstens 10 je Minute)
# Recht je Pult-Aktion: (Pfad, Methode oder None = jede) -> (Recht, Fehlercode in der Antwort?)
PULT_RECHTE = {("/pult/alarm", None): ("alarm", False), ("/pult/meldung", "POST"): ("meldung", True),
               ("/pult/layout", "POST"): ("layout", True), ("/pult/schalten", "POST"): ("schalten", True),
               ("/pult/aufruf", None): ("aufruf", True)}           # seit 0.83: Aufrufsystem (auch lesen – die Schlange hat Namen)
ANZEIGE_COOKIE = re.compile(r"(?:^|;\s*)sc_anzeige=([0-9a-f]{32})")
ANZEIGE_NICHT = ("/test", "/pult", "/meldung", "/alarm", "/player/")   # gehören nie zum Direktmodus


class Abgelehnt(Exception):
    def __init__(self, code, antwort, pause=None, kopf=()):
        super().__init__(code)
        self.code, self.antwort, self.pause, self.kopf = code, antwort, pause, list(kopf)


def pult_zugang(handler):
    """Angemeldeter Pult-Zugang aus dem Sitzungs-Cookie (oder None)."""
    for teil in (handler.headers.get("Cookie") or "").split(";"):
        k, _, v = teil.strip().partition("=")
        if k == "sc_pult" and v in pult_sitzungen and pult_sitzungen[v]["bis"] > time.time():
            return next((z for z in einst()["pult"]["zugaenge"] if z["id"] == pult_sitzungen[v]["zugang"]), None)
    return None


def ki_fehlversuch(ip):
    """Falscher KI-Schlüssel oder Einmal-Code: merken und bremsen (ab 10 je Minute gesperrt)."""
    jetzt = time.time()
    KI_FEHLVERSUCHE[ip] = [t for t in KI_FEHLVERSUCHE.get(ip, []) if jetzt - t < 60][-20:] + [jetzt]
    time.sleep(1)


def ki_gesperrt(ip):
    return len([t for t in KI_FEHLVERSUCHE.get(ip, []) if time.time() - t < 60]) >= 10


def anzeige_cookie(handler):
    c = ANZEIGE_COOKIE.search(handler.headers.get("Cookie") or "")
    return c.group(1) if c else None


# Pult, Webhook und MCP nur über https (seit 0.96, Schalter „verschluesselung.nur_https“): Geräte, Kopplung und TV-Seiten
# nie – sie laufen weiter über http. Ohne Zertifikat am Port (Docker) gilt der Schalter nicht.
NUR_HTTPS_WEGE = ("webhook", "pult", "ki", "ki_koppeln")
token_in_adresse = {}                     # Webhook-Schlüssel zuletzt in der Adresse (?token=): nur Zeit, nur im Speicher


def ist_tls(handler):
    return isinstance(getattr(handler, "connection", None), ssl.SSLSocket)


def nur_https_pruefen(handler, weg):
    if weg not in NUR_HTTPS_WEGE or ist_tls(handler) or getattr(getattr(handler, "server", None), "tls", None) is None:
        return
    if not einst()["verschluesselung"]["nur_https"]:
        return
    host = re.sub(r"[^A-Za-z0-9.:\[\]-]", "", handler.headers.get("Host") or "")
    if weg == "pult" and handler.command == "GET" and host:   # die Pult-Seite selbst: gleich zur https-Adresse
        raise Abgelehnt(308, {"ok": False, "code": "nur_https"}, kopf=[("Location", f"https://{host}{handler.path.split('?')[0]}")])
    raise Abgelehnt(403, {"ok": False, "code": "nur_https", "fehler": "nur über https"})


def erlaubt(handler, weg):
    """True, wenn die Anfrage den Weg ohne Ablehnung passiert (für Entscheidungen vor dem eigentlichen Prüfen)."""
    try:
        pruefen(handler, weg)
        return True
    except Abgelehnt:
        return False


def bremse(handler, art, pfad=""):
    """Anfragen je Minute und Adresse begrenzen (gegen Raten von Passwort/Schlüssel)."""
    jetzt, ip = time.time(), handler.client_address[0]
    if art == "webhook":
        liste = [t for t in webhook_versuche.get(ip, []) if jetzt - t < 60]
        webhook_versuche[ip] = (liste + [jetzt])[-200:]
        # angemeldete Pult-Sitzungen fragen regelmäßig nach (Liste, Notfall, Stand) und teilen sich evtl. eine Adresse –
        # für sie 120 (seit 0.38), sonst 20
        grenze = 120 if pfad.startswith("/pult/") and pfad != "/pult/anmelden" and pult_zugang(handler) else 20
        if pfad == "/pult/anmelden":              # seit 0.92.1 auch über alle Adressen: 30 Anmeldungen je Minute, gezählt vor
            pult_versuche[:] = [t for t in pult_versuche if jetzt - t < 60][-60:] + [jetzt]   # der Passwortprüfung (S14)
            if len(pult_versuche) > 30:
                raise Abgelehnt(429, {"ok": False, "fehler": "zu viele Anfragen"})
        if len(liste) >= grenze:
            raise Abgelehnt(429, {"ok": False, "fehler": "zu viele Anfragen"})
    elif art == "verwaltung":                     # Anmeldung an der eigenen Verwaltung (Port 19090, seit 0.75)
        liste = [t for t in verwaltung_versuche.get(ip, []) if jetzt - t < 60]
        verwaltung_versuche[ip] = (liste + [jetzt])[-100:]
        if len(liste) >= 20:
            raise Abgelehnt(429, {"ok": False, "fehler": "zu viele Anfragen"})
    elif art == "tv_koppeln":
        liste = [t for t in tv_koppel_versuche.get(ip, []) if jetzt - t < 60]
        tv_koppel_versuche[ip] = (liste + [jetzt])[-100:]
        if len(liste) >= 40:
            raise Abgelehnt(429, {"ok": False})
    else:
        raise ValueError(art)


def pruefen(handler, weg, pfad="", roh=b""):
    """Zugang einer Anfrage prüfen. Gibt den angemeldeten Zugang zurück (je Weg: True, Pult-Zugang, KI-Computer,
    (Gerät, Zeit), Gerät oder (Gerät, Kanal)) – oder wirft Abgelehnt."""
    h, ip = handler.headers, handler.client_address[0]
    nur_https_pruefen(handler, weg)
    if weg == "seite":                                    # seit 0.84: Meldungen der TV-Seite (Render-Kette, nur 127.0.0.1) –
        if h.get("X-SignageCast"):                        # nie über die Verwaltung (19090/Cockpit) eingespielt
            raise Abgelehnt(403, {"ok": False})
        return True
    if weg == "verwaltung":                               # Host nur unter eigenem Namen – nie per DNS-Rebinding (Audit S12)
        if h.get("X-SignageCast") != "1" or not re.fullmatch(r"(127\.0\.0\.1|localhost|\[::1\])(:\d+)?", h.get("Host") or "localhost"):
            raise Abgelehnt(403, {"ok": False})
        return True
    if weg == "webhook":
        wh = einst()["webhook"]
        q = urllib.parse.parse_qs(urllib.parse.urlparse(handler.path).query)
        gegeben = (h.get("Authorization") or "").removeprefix("Bearer ").strip() or (q.get("token") or [""])[0]
        if not wh["aktiv"] or not wh["token"] or not hmac.compare_digest(gegeben.encode(), wh["token"].encode()):
            raise Abgelehnt(403, {"ok": False}, pause=1)
        if not h.get("Authorization"):            # geht weiter, die Verwaltung zeigt dann einen Hinweis (seit 0.96)
            token_in_adresse["zuletzt"] = int(time.time())
        return True
    if weg == "pult":
        m = handler.command
        if pfad == "/pult" and m == "GET":                # die Seite selbst
            return None
        if m == "POST" and h.get("X-Pult") != "1":        # gegen fremde Formulare (CSRF)
            raise Abgelehnt(403, {"ok": False})
        if pfad == "/pult/anmelden" and m == "POST":      # die Anmeldung selbst (Passwort prüft der Endpunkt)
            return None
        z = pult_zugang(handler)
        if not z:
            raise Abgelehnt(401, {"ok": False})
        r = PULT_RECHTE.get((pfad, m)) or PULT_RECHTE.get((pfad, None))
        if r and not z.get(r[0]):
            raise Abgelehnt(403, {"ok": False, "code": "p_recht"} if r[1] else {"ok": False})
        return z
    if weg in ("ki", "ki_koppeln"):
        if not KI.vorhanden():
            raise Abgelehnt(404, {"ok": False})
        if h.get("Origin"):                               # Webseiten im Browser haben hier nichts zu suchen (DNS-Rebinding, CSRF)
            raise Abgelehnt(403, {"ok": False})
        if ki_gesperrt(ip):
            raise Abgelehnt(429, {"ok": False, "fehler": "zu viele Fehlversuche"})
        if weg == "ki_koppeln":                           # Einmal-Code tauscht der Endpunkt (die Anmeldung selbst)
            return None
        x = KI.pruefen((h.get("Authorization") or "").removeprefix("Bearer ").strip(), ip)
        if not x:
            ki_fehlversuch(ip)
            raise Abgelehnt(401, {"ok": False, "fehler": "unbekannter Computer"}, kopf=[("WWW-Authenticate", 'Bearer realm="SignageCast"')])
        return x
    if weg == "geraet":
        g, code, zeit = PL.pruefen(h, pfad, roh)
        if not g:
            raise Abgelehnt(code, {"ok": False}, pause=1 if code in (403, 404) else None,
                            kopf=[("X-Server-Zeit", str(int(time.time())))])
        return g, zeit
    if weg == "anzeige_link":
        g = PL.geraet_fuer_anzeige(pfad.rsplit("/", 1)[1])
        if not g:
            raise Abgelehnt(403, {"ok": False}, pause=1)
        return g
    if weg == "anzeige":
        g = PL.geraet_fuer_anzeige(anzeige_cookie(handler) or "")
        t = next((t for t in einst()["fernseher"] if t["id"] == g["tv"]), None) if g else None
        if not t:
            raise Abgelehnt(403 if not g else 404, {"ok": False}, pause=0 if g else 1)
        m = (re.fullmatch(r"/hlscam/(cam_[a-z0-9_]{2,16})/[A-Za-z0-9_.\-]{1,80}", pfad)
             or re.fullmatch(r"/kamera/(camera\.[a-z0-9_]+)\.jpg", pfad) or re.fullmatch(r"/(qvideo/[a-z0-9_]{2,16})", pfad))
        if m:                                             # Kameras: nur die aus der letzten daten.json dieses Kanals (seit 0.92.1
            if m.group(1) not in PL.kameras_erlaubt.get(t["id"], set()):   # auch Kamerabild und MJPEG – Audit S6)
                raise Abgelehnt(404, {"ok": False})
            return g, t
        m = re.fullmatch(r"/radio/([a-z][a-z0-9]{0,11})/.*", pfad)
        if (m and m.group(1) != t["id"]) or not PL.anzeige_pfad_ok(pfad):   # nur der eigene Kanal, nie die Verwaltungs-API
            raise Abgelehnt(404, {"ok": False})
        return g, t
    raise ValueError("unbekannter Zugangsweg: " + str(weg))


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
import player as PL                                                     # noqa: E402
from api_kanaele import pult_sitzungen                                 # noqa: E402
from kern import KI, einst                                             # noqa: E402
