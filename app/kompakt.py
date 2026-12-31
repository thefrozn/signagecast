# Kompakt-Image für Raspberry Pi 4 und 5 (seit 0.86): Server und Anzeige auf einem Pi. Das System liegt
# schreibgeschützt in zwei Systempartitionen (A/B), die Daten auf einer eigenen Partition (kompakt/bauen.sh).
# Dieses Modul läuft im Datendienst (ohne root, nur Standardbibliothek) und liefert, was Verwaltung und Übersicht brauchen:
#   aktiv()             läuft SignageCast auf dem Kompakt-Image? (Marke im schreibgeschützten System)
#   drosselung()        Unterspannung, Überhitzung, Drosselung – gelesen aus der Firmware (wie vcgencmd get_throttled)
#   uhr_abgeglichen()   ohne Echtzeituhr: hat der Pi seine Uhr seit dem Start schon abgeglichen?
#   plan_uhrzeit()      Uhrzeit für die Zeitpläne – bis zum ersten Abgleich die zuletzt gültige (bleibt stehen)
#   netz(), insel()     Inselbetrieb (seit 0.98): eigenes WLAN ohne Router – Modus und WLAN-Name, nie das Passwort
#   uhr_unbekannt()     nur im Inselbetrieb: Uhrzeit nicht verlässlich -> Zeitpläne, Zeiträume und Uhren ausgesetzt
#   uhr_vom_browser()   Uhrzeit des Browsers nach einer Anmeldung übernehmen (stellt das root-Werkzeug, Bote in insel.py)
#   hostname_ok()       gültiger Hostname (geändert wird er vom root-Werkzeug, siehe werkzeug/aktualisieren.sh)
#   hintergrund()       Befehl für Arbeiten im Hintergrund: ein Kern, niedrigste Priorität für Rechenzeit und Platte,
#                       Speichergrenze – damit die Anzeige am HDMI nie ausgebremst wird
import json, os, re, secrets, socket, time
import jsondatei as JD
import zeit as ZEIT

MARKE = os.environ.get("SC_KOMPAKT_MARKE", "/usr/lib/signagecast-kompakt/kompakt")
DROSSEL = os.environ.get("SC_DROSSEL", "/sys/devices/platform/soc/soc:firmware/get_throttled")
DATEN = os.environ.get("SC_DATEN", "/var/lib/signagecast")
PLAN_UHR = os.path.join(DATEN, "plan-uhrzeit.json")
LAUF = os.environ.get("SC_KOMPAKT_LAUF", "/run/signagecast-kompakt")      # schreibt nur das root-Werkzeug (kompakt/insel.py)
BROWSER_ZONE = os.path.join(DATEN, "browser-zone")
ZONE = re.compile(r"[A-Za-z_]+(/[A-Za-z0-9_+-]+){0,2}")
PW_ZEICHEN = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"   # wie kompakt/kompakt.py (gut abzutippen)
HOSTNAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
# Speichergrenze für Hintergrundarbeiten (virtueller Speicher je Prozess; ffmpeg braucht für 4K-H.265 rund 1 GB)
SPEICHER_MB = 1536

# Bits von get_throttled laut Raspberry-Pi-Doku: 0–3 jetzt, 16–19 seit dem Start
BITS = {0: "unterspannung", 1: "takt_begrenzt", 2: "gedrosselt", 3: "temperaturgrenze"}


def aktiv():
    return os.path.exists(MARKE)


def drosselung():
    """{"jetzt": [...], "seit_start": [...], "roh": "0x…"} – None, wenn die Firmware nichts meldet (kein Pi)."""
    try:
        with open(DROSSEL) as f:
            roh = f.read().strip()
        w = int(roh, 16)                     # der Treiber schreibt hexadezimal (wie vcgencmd: throttled=0x50005)
    except (OSError, ValueError):
        return None
    return {"jetzt": [n for b, n in BITS.items() if w >> b & 1],
            "seit_start": [n for b, n in BITS.items() if w >> (b + 16) & 1], "roh": hex(w)}


def netz():
    """{"modus": "heimnetz"|"insel", "ssid", "wlan": Funkchip da?, "fehler"} vom root-Werkzeug."""
    aus = {"modus": "heimnetz", "ssid": "", "wlan": False, "fehler": ""}
    if aktiv():
        try:
            with open(os.path.join(LAUF, "netz.json")) as f:
                aus.update({k: v for k, v in json.load(f).items() if k in aus})
        except (OSError, ValueError, AttributeError):
            pass
    return aus


def insel():
    return aktiv() and netz()["modus"] == "insel"


def uhr_quelle():
    """Inselbetrieb: woher die Uhrzeit seit dem Start kommt – ntp, rtc (Echtzeituhr), browser oder "" (unbekannt)."""
    try:
        with open(os.path.join(LAUF, "uhr")) as f:
            q = f.read(20).strip()
        return q if q in ("ntp", "rtc", "browser") else ""
    except OSError:
        return ""


def uhr_unbekannt():
    return insel() and not uhr_quelle()


def bote(anfrage, zeit=5):
    """Anfrage an das root-Werkzeug (nur Kompakt-Image). None, wenn es nicht antwortet."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(zeit)
            s.connect(os.path.join(LAUF, "bote"))
            s.sendall(json.dumps(anfrage).encode() + b"\n")
            with s.makefile("rb") as f:
                d = json.loads(f.readline(4096) or b"null")
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def browser_zone():
    try:
        with open(BROWSER_ZONE) as f:
            z = f.read(64).strip()
        return z if ZONE.fullmatch(z) else ""
    except OSError:
        return ""


def uhr_vom_browser(ms, zone, seit=0.0, knopf=False):
    """Zeit (Millisekunden seit 1970) und Zeitzone des Browsers übernehmen – nur im Inselbetrieb und, außer per Knopf, nur
    bei unbekannter Uhrzeit. Aufrufen darf das nur, wer die Anmeldung geprüft hat. seit: Sekunden seit dem Eintreffen.
    True, wenn die Uhr gestellt wurde."""
    if not insel() or (uhr_quelle() and not knopf):
        return False
    try:
        ts = float(ms) / 1000 + seit
    except (TypeError, ValueError, OverflowError):
        return False
    if not 0 < ts < 4102444800:                 # auch NaN
        return False
    if not (bote({"art": "uhr", "ts": ts, "knopf": bool(knopf)}) or {}).get("gestellt"):
        return False
    zone = str(zone or "")[:64]
    if ZONE.fullmatch(zone) and os.path.isfile(os.path.join("/usr/share/zoneinfo", zone)) and zone != browser_zone():
        try:
            JD.roh_schreiben(BROWSER_ZONE, zone, 0o600)
        except OSError:
            pass
    return True


def uhr_abgeglichen():
    """False nur auf dem Kompakt-Image, solange die Uhr seit dem Start nicht abgeglichen ist (keine Echtzeituhr am Pi:
    bis dahin steht sie auf dem zuletzt gespeicherten Stand). Sonst True."""
    if not aktiv():
        return True
    if insel():                                 # seit 0.98: auch Echtzeituhr oder Browser zählen
        return bool(uhr_quelle())
    return ZEIT.host_synchronisiert() is not False


def plan_uhrzeit(jetzt=None):
    """HH:MM für Zeitpläne und Karussell. Solange die Uhr nicht abgeglichen ist, die zuletzt mit abgeglichener Uhr
    gemerkte – die Zeitpläne bleiben so auf dem zuletzt gültigen Stand, statt nach einer falschen Uhr zu springen."""
    echt = time.strftime("%H:%M", time.localtime(jetzt))
    if uhr_abgeglichen():
        return echt
    try:
        with open(PLAN_UHR) as f:
            gemerkt = json.load(f).get("uhrzeit")
        if isinstance(gemerkt, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", gemerkt):
            return gemerkt
    except (OSError, ValueError, AttributeError):
        pass
    return echt


def plan_merken():
    """Jede Minute (Schleife im Dienst): mit abgeglichener Uhr die Uhrzeit merken. Nur auf dem Kompakt-Image."""
    if not aktiv() or not uhr_abgeglichen():
        return
    try:
        JD.roh_schreiben(PLAN_UHR, json.dumps({"uhrzeit": time.strftime("%H:%M"), "ts": int(time.time())}), 0o600)
    except OSError:
        pass


def streammodus(e):
    """Darf ein Gerät den Stream nehmen? Die Einstellung „Streammodus“ gilt nur auf dem Kompakt-Image – eine von dort
    eingespielte Sicherung (streammodus: false) ändert auf LXC, ISO und Docker nichts."""
    return bool(e.get("streammodus", True)) or not aktiv()


def hostname_ok(name):
    return isinstance(name, str) and len(name) <= 63 and bool(HOSTNAME.fullmatch(name))


def hostname():
    return socket.gethostname()


def hintergrund(befehl, kern=None):
    """Befehl (Liste) für eine Arbeit im Hintergrund. Auf dem Kompakt-Image: genau ein Kern (der letzte – die Anzeige
    nutzt die anderen), niedrigste Priorität für Rechenzeit (nice 19) und Platte (ionice Klasse 3: nur wenn sie frei ist),
    Speichergrenze (prlimit). Sonst unverändert (ISO, LXC und Docker wie bisher)."""
    if not aktiv():
        return list(befehl)
    befehl = list(befehl)
    if befehl[:3] == ["nice", "-n", "19"] or befehl[:3] == ["nice", "-n", "10"]:
        befehl = befehl[3:]
    k = (os.cpu_count() or 1) - 1 if kern is None else kern
    return ["taskset", "-c", str(max(0, k)), "nice", "-n", "19", "ionice", "-c", "3",
            "prlimit", f"--as={SPEICHER_MB * 2 ** 20}", "--"] + befehl
