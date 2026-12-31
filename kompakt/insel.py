# SignageCast Kompakt-Image – Inselbetrieb (seit 0.98): der Pi spannt dauerhaft ein eigenes WLAN auf, ohne Router und
# ohne Internet. Teile für kompakt.py (läuft als root, nur Python-Standardbibliothek):
#   Netzwerk-Modus     .system/netz.json (nur root: Modus, WLAN-Name, Passwort), öffentlich ohne Passwort in LAUF/netz.json
#   Wiederherstellung  dreimal kurz hintereinander Strom aus -> beim nächsten Start 10 min Zugangsdaten am Fernseher
#   Uhr                verlässlich? (NTP, Echtzeituhr, seit dem Start vom Browser gestellt) – LAUF/uhr
#   Bote               Unix-Socket, über den nur der Datendienst (Benutzer signagecast) Uhr und Netzwerk anfragt
#   QR-Codes           für die Konsole am HDMI-Ausgang (Matrix von qrencode aus dem Debian-Paket)
#   Startseite         http://10.42.0.1 und die Antworten auf die Internet-Prüfung der Handys
import fcntl, functools, gzip, html, json, os, re, secrets, socket, struct, subprocess, termios, threading, time

IP = "10.42.0.1"
VERWALTUNG = f"https://{IP}:19090"
NETZ = "netz.json"
ZAEHLER = "kurzstarts"
KURZ_S, KURZ_ANZAHL, FENSTER_S = 60, 3, 600
PW_MIN = 12
RTC = "/sys/class/rtc/rtc0/since_epoch"
RTC_GERAET = "/dev/rtc0"
NTP_MARKE = "/run/systemd/timesync/synchronized"      # legt systemd-timesyncd nach dem ersten Abgleich an
ZEIT_MAX = 4102444800                                 # 1.1.2100


# ---------- Netzwerk-Modus ----------
def ssid_ok(s):
    return isinstance(s, str) and s == s.strip() and 1 <= len(s.encode()) <= 32 and s.isprintable()


def pw_ok(p):
    return isinstance(p, str) and PW_MIN <= len(p) <= 63 and all(" " <= c <= "~" for c in p) and p == p.strip()


def passwort(zeichen):
    return "".join(secrets.choice(zeichen) for _ in range(14))


def netz_lesen(sy):
    """{"modus", "ssid", "pw"} – alles Ungültige oder Fehlende heißt Heimnetz (wie vor 0.98)."""
    d = sy.json(NETZ)
    if isinstance(d, dict) and d.get("modus") == "insel" and ssid_ok(d.get("ssid")) and pw_ok(d.get("pw")):
        return {"modus": "insel", "ssid": d["ssid"], "pw": d["pw"]}
    return {"modus": "heimnetz", "ssid": "", "pw": ""}


def netz_schreiben(sy, netz):
    if netz["modus"] == "insel":
        sy.schreiben(NETZ, json.dumps(netz))
    else:
        sy.weg(NETZ)


def datei(pfad, inhalt):
    """Kleine Datei in /run (für alle lesbar, nur root schreibt)."""
    tmp = pfad + ".neu"
    with open(tmp, "w") as f:
        f.write(inhalt)
    os.chmod(tmp, 0o644)
    os.replace(tmp, pfad)


def oeffentlich(ordner, netz, wlan, fehler=""):
    """Was der Datendienst wissen darf – nie das Passwort."""
    datei(os.path.join(ordner, "netz.json"), json.dumps({"modus": netz["modus"], "ssid": netz["ssid"], "wlan": wlan, "fehler": fehler}))


# ---------- Wiederherstellung ----------
def _zaehler(sy):
    try:
        return int(sy.lesen(ZAEHLER) or 0)
    except ValueError:
        return 0


def zaehler_setzen(sy, n):
    sy.schreiben(ZAEHLER, str(n))
    os.fsync(sy.fd)                                    # auch das Umbenennen muss einen Stromausfall gleich danach überstehen


def start_zaehlen(sy):
    """Einmal je Start (nur im Inselbetrieb). True: die letzten drei Starts waren kurz – Zugangsdaten zeigen. Dann wird
    nicht weitergezählt; der Zähler fällt erst nach 60 s Laufzeit (zaehler_zurueck)."""
    n = _zaehler(sy)
    if n >= KURZ_ANZAHL:
        return True
    zaehler_setzen(sy, n + 1)
    return False


def zaehler_zurueck(sy):
    """Nach 60 s Laufzeit oder beim sauberen Herunterfahren: dieser Start war nicht „kurz vom Strom getrennt“."""
    if _zaehler(sy):
        zaehler_setzen(sy, 0)


# ---------- Uhr ----------
def rtc_lesen():
    try:
        with open(RTC) as f:
            return int(f.read())
    except (OSError, ValueError):
        return None


def rtc_schreiben(t):
    """Echtzeituhr mitstellen, falls es eine gibt (UTC) – sonst nichts."""
    g = time.gmtime(t)
    try:
        fd = os.open(RTC_GERAET, os.O_RDWR)
        try:
            fcntl.ioctl(fd, 0x4024700A, struct.pack("9i", g.tm_sec, g.tm_min, g.tm_hour, g.tm_mday, g.tm_mon - 1,
                                                    g.tm_year - 1900, 0, 0, 0))              # RTC_SET_TIME
        finally:
            os.close(fd)
    except OSError:
        pass


class Uhr:
    """Ist die Uhrzeit verlässlich? Quelle steht in LAUF/uhr (fehlt sie: unbekannt). Nach jedem Start wieder unbekannt."""
    def __init__(self, sy, ordner, boden):
        self.sy, self.pfad, self.boden, self.sperre = sy, os.path.join(ordner, "uhr"), boden, threading.Lock()

    def quelle(self):
        try:
            with open(self.pfad) as f:
                return f.read().strip()
        except OSError:
            return ""

    def gespeichert(self):
        try:
            return int(self.sy.lesen("uhr") or 0)
        except ValueError:
            return 0

    def pruefen(self):
        """NTP abgeglichen? Sonst Echtzeituhr – sie zählt nur, wenn sie nicht hinter dem zuletzt gespeicherten Stand liegt
        (ohne Batterie beginnt sie nach einem Stromausfall 1970). Eine Stunde Spielraum: beide Uhren laufen etwas verschieden."""
        with self.sperre:
            q = self.quelle()
            if q != "ntp" and os.path.exists(NTP_MARKE):
                datei(self.pfad, "ntp")
            elif not q:
                t = rtc_lesen()
                if t and max(self.boden, self.gespeichert() - 3600) <= t < ZEIT_MAX:
                    if abs(t - time.time()) > 2:
                        time.clock_settime(time.CLOCK_REALTIME, t)
                    datei(self.pfad, "rtc")

    def stellen(self, ts, knopf):
        """Zeit des Browsers übernehmen. Ohne Knopf nur, solange die Uhrzeit unbekannt ist. True, wenn gestellt."""
        if isinstance(ts, bool) or not isinstance(ts, (int, float)) or not self.boden - 86400 <= ts < ZEIT_MAX:
            return False
        with self.sperre:
            if self.quelle() and not knopf:
                return False
            time.clock_settime(time.CLOCK_REALTIME, ts)
            datei(self.pfad, "browser")
        self.sy.schreiben("uhr", str(int(ts)))
        rtc_schreiben(ts)
        return True


# ---------- Bote: Anfragen des Datendienstes ----------
class Bote:
    """Unix-Socket LAUF/bote: eine Zeile JSON hin, eine zurück. Der Kernel nennt den Absender (SO_PEERCRED) – nur root und
    der Dienst-Benutzer dürfen fragen. bearbeiten(anfrage) -> Antwort (dict)."""
    def __init__(self, pfad, uid, bearbeiten):
        self.erlaubt, self.bearbeiten = {0, uid}, bearbeiten
        try:
            os.unlink(pfad)
        except FileNotFoundError:
            pass
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.bind(pfad)
        os.chown(pfad, -1 if os.getuid() else uid, -1)
        os.chmod(pfad, 0o600)
        self.s.listen(8)
        threading.Thread(target=self.schleife, daemon=True).start()

    def schleife(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            with c:
                try:
                    c.settimeout(5)
                    uid = struct.unpack("3i", c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]
                    if uid not in self.erlaubt:
                        continue
                    with c.makefile("rb") as f:
                        d = json.loads(f.readline(4096) or b"{}")
                    a = self.bearbeiten(d) if isinstance(d, dict) else {"ok": False}
                    c.sendall(json.dumps(a).encode() + b"\n")
                except Exception as f:                 # eine kaputte Anfrage hält den Boten nicht an
                    print("Bote:", repr(f), flush=True)


# ---------- QR-Codes für die Konsole ----------
def wlan_text(ssid, pw):
    """Standardformat zum Beitreten; \\ ; , : " werden mit \\ geschützt."""
    def e(s):
        return re.sub(r'([\\;,:"])', r"\\\1", s)
    return f"WIFI:T:WPA;S:{e(ssid)};P:{e(pw)};;"


def qr_matrix(text, stufe="M", rand=4):
    """Zeilen aus True (dunkel)/False samt Ruhezone – [] ohne qrencode. Der Text geht über die Eingabe, nicht als Argument."""
    try:
        r = subprocess.run(["qrencode", "-l", stufe, "-m", str(rand), "-t", "ASCII", "-o", "-"], input=text.encode(),
                           capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    return [[z[i] == "#" for i in range(0, len(z), 2)] for z in r.stdout.decode().splitlines() if z]


# Die große Konsolenschrift kennt keine Halbblöcke: das Zeichen ¬ bekommt in einer Kopie der Schrift das Bild „obere
# Hälfte voll“. Eine Zelle zeigt so zwei quadratische Punkte übereinander (Vordergrund oben, Hintergrund unten).
HALB = "¬"
# Farben: 0 = schwarz, 7 = weiß. „Helles Weiß“ gibt es auf der Linux-Konsole nicht als Hintergrund – deshalb stellt WEISS
# die Farbe 7 von Hellgrau auf echtes Weiß, sonst fehlt dem QR-Code Kontrast.
S, W, AUS, WEISS = 0, 7, "\033[0m", "\033]P7ffffff"


def schrift_mit_halbblock(quelle, ziel):
    """Kopie der PSF2-Schrift mit dem Halbblock schreiben. False, wenn die Schrift anders aussieht als erwartet."""
    try:
        with gzip.open(quelle) as f:
            d = bytearray(f.read())
        magie, _, kopf, merkmale, anzahl, groesse, hoehe, breite = struct.unpack("<8I", d[:32])
        if magie != 0x864AB572 or not merkmale & 1:
            return False
        tabelle = bytes(d[kopf + anzahl * groesse:]).split(b"\xff")[:anzahl]
        nr = next((i for i, t in enumerate(tabelle) if HALB.encode() in t), None)
        if nr is None:
            return False
        je_zeile = groesse // hoehe
        bild = b"\xff" * (je_zeile * (hoehe // 2)) + b"\0" * (je_zeile * (hoehe - hoehe // 2))
        d[kopf + nr * groesse:kopf + (nr + 1) * groesse] = bild
        with open(ziel, "wb") as f:
            f.write(d)
        return True
    except (OSError, EOFError, struct.error, ValueError):
        return False


def _farbe(vorn, hinten):
    return f"\033[{30 + vorn};{40 + hinten}m"


def qr_zeilen(m, gross):
    """Matrix -> Konsolenzeilen. gross: ein Punkt = zwei Zellen (4K-Konsole), sonst zwei Punkte je Zelle übereinander."""
    aus = []
    if gross:
        for z in m:
            aus.append("".join(_farbe(S, S if p else W) + "  " for p in z) + AUS)
        return aus
    for y in range(0, len(m), 2):
        unten = m[y + 1] if y + 1 < len(m) else [False] * len(m[y])
        aus.append("".join(_farbe(S if o else W, S if u else W) + HALB for o, u in zip(m[y], unten)) + AUS)
    return aus


def konsolengroesse(tty="/dev/tty1"):
    try:
        with open(tty) as t:
            zeilen, spalten = struct.unpack("4H", fcntl.ioctl(t, termios.TIOCGWINSZ, b"\0" * 8))[:2]
        return spalten, zeilen
    except OSError:
        return 0, 0


@functools.lru_cache(maxsize=1)                       # der Wächter fragt alle 5 s – neu gerechnet wird nur bei Änderungen
def zugangsbild(ssid, pw, benutzer_zeilen, groesse, kabel=(), halb=True):
    """Text für die Konsole: zwei QR-Codes nebeneinander (WLAN beitreten, Verwaltung öffnen) und alles in Klarschrift.
    halb: die Schrift mit Halbblock ist geladen. Passt es nicht auf die Konsole oder fehlt qrencode: nur Klarschrift."""
    spalten, zeilen = groesse
    text = [f"   WLAN / Wi-Fi:         {ssid}", f"   Passwort / password:  {pw}",
            f"   Verwaltung / admin:   http://{IP}   ({VERWALTUNG})"]
    text += [f"                         https://{a}:19090" for a in kabel[:1]] + list(benutzer_zeilen)
    kopf = ["", "   SignageCast - Betrieb ohne Router / running without a router", ""]
    for stufe, rand in (("M", 4), ("L", 2)):             # langer Name/langes Passwort: weniger Fehlerkorrektur, schmalerer Rand
        a, b = qr_matrix(wlan_text(ssid, pw), stufe, rand), qr_matrix(f"http://{IP}", stufe, rand)
        if not a or not b:
            break
        for gross in (True, False) if halb else (True,):
            f = 2 if gross else 1
            breit, hoch = (len(a[0]) + len(b[0])) * f + 9, (len(a) if gross else (len(a) + 1) // 2)
            if breit <= spalten and len(kopf) + 1 + hoch + 1 + len(text) < zeilen:      # letzte Zeile frei, sonst rollt das Bild
                qa, qb = qr_zeilen(a, gross), qr_zeilen(b, gross)
                titel = "1. WLAN beitreten / join Wi-Fi"
                reihen = ["   " + titel.ljust(len(a[0]) * f + 6) + "2. Verwaltung / admin"]
                leer = " " * (len(a[0]) * f)
                for i in range(max(len(qa), len(qb))):
                    reihen.append("   " + (qa[i] if i < len(qa) else leer) + "      " + (qb[i] if i < len(qb) else ""))
                return WEISS + "\n".join(kopf + reihen + [""] + text)
    return "\n".join(kopf + text)


# ---------- Startseite im Insel-WLAN ----------
# So prüfen Handys, ob ein WLAN Internet hat. Bis jemand auf „Weiter“ tippt, führt die Prüfung auf die Startseite (das
# Handy öffnet sie von selbst); danach bekommt dieses Handy die erwartete Antwort und bleibt im WLAN.
PRUEFUNG = {"/generate_204": (204, b""), "/gen_204": (204, b""),
            "/hotspot-detect.html": (200, b"<HTML><HEAD><TITLE>Success</TITLE></HEAD><BODY>Success</BODY></HTML>"),
            "/library/test/success.html": (200, b"<HTML><HEAD><TITLE>Success</TITLE></HEAD><BODY>Success</BODY></HTML>")}
STIL = ("body{font:17px system-ui,sans-serif;max-width:28em;margin:2em auto;padding:0 16px;background:#111;color:#eee}"
        "label{display:block;margin:1em 0}select,input,button,a.k{display:block;width:100%;font:inherit;padding:.6em;margin-top:.3em;"
        "box-sizing:border-box}button,a.k{background:#2f7d4f;color:#fff;border:0;border-radius:6px;text-align:center;text-decoration:none}"
        "hr{border:0;border-top:1px solid #444;margin:2em 0}.l{color:#aaa;font-size:15px}.f{color:#f88}")


def seite(titel, inhalt):
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>SignageCast</title><style>{STIL}</style><h1>{html.escape(titel)}</h1>{inhalt}")


def startseite(weiter=False):
    if not weiter:
        return seite("SignageCast", "<p>Du bist mit SignageCast verbunden. Dieses WLAN hat kein Internet – das ist so gewollt.</p>"
                     "<p class=l>You are connected to SignageCast. This Wi-Fi has no internet access – that is intended.</p>"
                     "<a class=k href='/weiter'>Weiter / Continue</a>")
    return seite("SignageCast", f"<a class=k href='{VERWALTUNG}'>Verwaltung öffnen / Open admin</a>"
                 "<p>Beim ersten Mal warnt der Browser vor dem Zertifikat: SignageCast hat es selbst erstellt. Auf „Erweitert“ und dann "
                 "auf „Weiter“ tippen.</p>"
                 f"<p>Öffnet sich nichts? Im normalen Browser des Handys <b>http://{IP}</b> eingeben.</p>"
                 "<p class=l>The first time, the browser warns about the certificate: SignageCast created it itself. Tap “Advanced”, then "
                 f"“Proceed”. If nothing opens, enter <b>http://{IP}</b> in the phone's normal browser.</p>")


class Startseite:
    """Antworten auf GET im Insel-WLAN: (Status, Kopf, Inhalt)."""
    def __init__(self):
        self.weiter = set()

    def antwort(self, pfad, adresse):
        pfad = pfad.split("?")[0]
        if pfad in PRUEFUNG:
            if adresse in self.weiter:
                return PRUEFUNG[pfad][0], {}, PRUEFUNG[pfad][1]
            return 302, {"Location": f"http://{IP}/"}, b""
        if pfad == "/weiter":
            if len(self.weiter) > 250:                 # ein /24 hat nicht mehr Adressen
                self.weiter.clear()
            self.weiter.add(adresse)
            return 200, {}, startseite(True).encode()
        return 200, {}, startseite().encode()


def einrichtung_fertig(ssid, pw):
    """Seite nach der Wahl „Ohne Router betreiben“ – Name und Passwort bleiben dieselben, das Handy bleibt verbunden."""
    e = html.escape
    return seite("SignageCast", "<p><b>Fertig.</b> SignageCast läuft jetzt ohne Router. Dieses WLAN bleibt an:</p>"
                 "<p class=l>Done. SignageCast now runs without a router. This Wi-Fi stays on:</p>"
                 f"<p>WLAN / Wi-Fi: <b>{e(ssid)}</b><br>Passwort / password: <b>{e(pw)}</b></p>"
                 "<a class=k href='/weiter'>Weiter / Continue</a>")


# ---------- kein Durchgang ins Kabelnetz ----------
NFT = """table inet signagecast_insel
delete table inet signagecast_insel
table inet signagecast_insel {
  chain weiter {
    type filter hook forward priority -10; policy accept;
    iifname "wlan0" drop
    oifname "wlan0" drop
  }
}
"""
