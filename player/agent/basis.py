# SignageCast Player – Grundlagen: Konstanten, Texte, Konfiguration, Hilfen für Befehle und Dateien, Systemwerte, Netz/WLAN, CEC.
import hashlib, hmac, json, os, re, socket, subprocess, time

VERSION = "2.9"                                   # 2.1 (0.78.1): Module, auf dem Gerät agent.pyz; 2.2 (0.81): Playlist-Einspieler offline; 2.3 (0.84): Wiedergabeberichte; 2.4 (0.89): Google-Bewertungen nie aufheben; 2.5 (0.90.1): Wächter „Seite zeichnet nicht“ auch ohne Server; 2.6 (0.92.1): Audit – negative Content-Length (Hotspot, Offline); 2.7 (0.92.2): Audit – Update-Schleife, Offline-Abgleich, Konfiguration nach Stromausfall, mpv-Antworten; 2.8 (0.92.3): Audit – Netzart höchstens alle 15 s (nmcli); 2.9 (0.94): Bootbild – Logo statt Schwarz, Übergabe von Plymouth ohne Flackern, Lebenszeichen für die Frist
PC = os.path.exists("/etc/signagecast-pc")       # PC-Player (seit 1.5)
BOOT = os.environ.get("SC_BOOT", "/boot/firmware")
KONFIG = os.environ.get("SC_KONFIG", BOOT + "/signagecast.json")
AGENT_BOOT = BOOT + "/signagecast/agent.pyz"      # vom Server aktualisiert; start.sh nimmt ihn vor dem eingebauten
# Die eigene Datei für den Vergleich mit dem Server (seit 0.78.1 ein zipapp agent.pyz; aus dem Quelltext gestartet: diese Datei)
EIGENE_DATEI = getattr(globals().get("__loader__"), "archive", None) or os.path.abspath(__file__)
LAUF = "/run/signagecast"
SOCK = LAUF + "/mpv.sock"
HOTSPOT_IP = "10.42.0.1"                          # NetworkManager „shared“
START = time.time()
STANDARD_ANZEIGE = {"lautstaerke": 100, "drehung": 0, "modus": "preferred", "hwdec": "auto"}
# Diffie-Hellman für die Kopplung: RFC 3526, 2048-Bit-Gruppe 14, Erzeuger 2 (wie app/player.py)
DH_P = int("FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
           "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7EDEE386BFB5A899FA5AE9F2411"
           "7C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB9ED529077096966D"
           "670C354E4ABC9804F1746C08CA18217C32905E462E36CE3BE39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6955817183995497C"
           "EA956AE515D2261898FA051015728E5A8AACAA68FFFFFFFFFFFFFFFF", 16)

TEXTE = {
    "de": {"start": "SignageCast startet …", "verbinde": "Verbinde mit dem Server …", "kein_server": "Server nicht erreichbar",
           "kein_stream": "Warte auf den Stream …", "kein_tv": "Diesem Player ist noch kein Fernseher zugewiesen.",
           "gesperrt": "Dieser Player wurde in der Verwaltung entfernt.", "unbekannt": "Der Server kennt diesen Player nicht.",
           "fern_weg": "Vom Tailnet getrennt – in der Verwaltung entfernt oder im Tailnet gelöscht. Für einen Neustart ein neues Image erstellen.",
           "fern_link": "Player freigeben: QR-Code scannen und bei Tailscale anmelden", "fern_link2": "oder in der SignageCast-Verwaltung „Player freigeben“",
           "leer": "Dieses Image ist noch nicht eingerichtet.",
           "leer2": "In der SignageCast-Verwaltung unter Fernseher → Player ein Image für diesen Bildschirm erstellen.",
           "wlan_titel": "WLAN einrichten", "wlan1": "1. Diesen Code mit dem Handy scannen",
           "wlan1b": "   oder mit dem WLAN „{ssid}“ verbinden, Passwort: {pw}",
           "wlan2": "2. Die Einrichtungsseite öffnet sich – sonst http://10.42.0.1 aufrufen",
           "wlan3": "3. WLAN auswählen und Passwort eingeben", "wlan_fehler": "„{ssid}“: Verbindung fehlgeschlagen – Passwort prüfen",
           "wlan_versuch": "Verbinde mit WLAN „{ssid}“ …", "suche": "Suche bekannte WLANs …", "update": "Systemupdate läuft – bitte nicht ausschalten …",
           "neustart": "Starte neu …", "direkt": "Lade die Seite …", "code": "Code: {code}",
           "koppeln1": "In der SignageCast-Verwaltung unter Fernseher → Player → „Player koppeln“ diesen Code eingeben.",
           "koppeln2": "Der Code gilt 10 Minuten, danach erscheint ein neuer.", "gekoppelt": "Gekoppelt – starte …", "seite_titel": "SignageCast – WLAN einrichten", "netz": "WLAN", "anderes": "anderes WLAN (Name eingeben)",
           "passwort": "Passwort", "speichern": "Verbinden", "fertig": "Der Player verbindet sich jetzt. Erscheint der QR-Code in einer Minute "
           "wieder auf dem Fernseher, war das Passwort falsch.", "name": "Name des WLANs",
           "fw_hinweis": "Fernwartung aktiv", "fw_titel": "Fernwartung", "fw_text": "Erlaubt ein Terminal (root) zu diesem Player aus der "
           "SignageCast-Verwaltung. Ab Werk aus. Jede Sitzung wird protokolliert und steht solange auf dem Fernseher.",
           "fw_erlauben": "Fernwartung erlauben", "fw_speichern": "Speichern", "fw_gespeichert": "Gespeichert."},
    "en": {"start": "SignageCast is starting …", "verbinde": "Connecting to the server …", "kein_server": "Server not reachable",
           "kein_stream": "Waiting for the stream …", "kein_tv": "No TV has been assigned to this player yet.",
           "gesperrt": "This player was removed in the admin.", "unbekannt": "The server does not know this player.",
           "fern_weg": "Disconnected from the tailnet – removed in the admin or deleted in the tailnet. Create a new image to start again.",
           "fern_link": "Approve this player: scan the QR code and log in to Tailscale", "fern_link2": "or “Approve player” in the SignageCast admin",
           "leer": "This image has not been set up yet.",
           "leer2": "In the SignageCast admin, create an image for this screen under TVs → Players.",
           "wlan_titel": "Set up Wi-Fi", "wlan1": "1. Scan this code with your phone",
           "wlan1b": "   or join the Wi-Fi “{ssid}”, password: {pw}",
           "wlan2": "2. The setup page opens – otherwise open http://10.42.0.1",
           "wlan3": "3. Choose your Wi-Fi and enter its password", "wlan_fehler": "“{ssid}”: connection failed – check the password",
           "wlan_versuch": "Connecting to Wi-Fi “{ssid}” …", "suche": "Looking for known Wi-Fi networks …", "update": "System update running – do not switch off …",
           "neustart": "Restarting …", "direkt": "Loading the page …", "code": "Code: {code}",
           "koppeln1": "In the SignageCast admin under TVs → Players → “Pair a player”, enter this code.",
           "koppeln2": "The code is valid for 10 minutes, then a new one appears.", "gekoppelt": "Paired – starting …", "seite_titel": "SignageCast – set up Wi-Fi", "netz": "Wi-Fi", "anderes": "other Wi-Fi (enter name)",
           "passwort": "Password", "speichern": "Connect", "fertig": "The player is connecting now. If the QR code appears on the TV again "
           "within a minute, the password was wrong.", "name": "Wi-Fi name",
           "fw_hinweis": "Remote maintenance active", "fw_titel": "Remote maintenance", "fw_text": "Allows a terminal (root) to this player "
           "from the SignageCast admin. Off by default. Every session is logged and shown on the TV while it lasts.",
           "fw_erlauben": "Allow remote maintenance", "fw_speichern": "Save", "fw_gespeichert": "Saved."},
}


def log(*a):
    print(*a, flush=True)


def lauf(*befehl, zeit=30, eingabe=None):
    """Befehl ausführen: (Rückgabecode, Ausgabe). Fehlt das Programm: (127, '')."""
    try:
        r = subprocess.run(befehl, capture_output=True, text=True, timeout=zeit, input=eingabe)
        return r.returncode, (r.stdout + r.stderr).strip()
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, "Zeitüberschreitung"


def lesen(pfad, ersatz=""):
    try:
        with open(pfad, errors="replace") as f:
            return f.read().strip().strip("\x00")
    except OSError:
        return ersatz


# ---------- Konfiguration auf der Boot-Partition ----------
def konfig_laden():
    """Die Datei ist im Image ein Platzhalter fester Länge; die Verwaltung schreibt JSON hinein (Rest: Leerzeichen).
    Seit 2.7 (Audit D7): ist sie nach einem Stromausfall beim Ersetzen leer oder weg (FAT benennt nicht atomar um),
    gilt die vollständige Kopie daneben (.neu, von schreiben_sicher)."""
    for pfad in (KONFIG, KONFIG + ".neu"):
        try:
            k = json.loads(lesen(pfad) or "{}")
        except ValueError:
            continue
        if isinstance(k, dict) and k.get("art") == "signagecast-player" and \
                ((k.get("id") and k.get("schluessel")) or (k.get("kopplung") and k.get("server"))):
            return k
    return None


def dh_ableiten(geheim, fremd, a_pub, b_pub):
    """(Code, Geräte-Schlüssel) aus dem gemeinsamen DH-Wert – wie app/player.py."""
    s = pow(fremd, geheim, DH_P)
    k = hashlib.sha256(b"signagecast-kopplung\n" + b"\n".join(format(x, "x").encode() for x in (s, a_pub, b_pub))).digest()
    code = int.from_bytes(hmac.new(k, b"code", "sha256").digest()[:8], "big") % 1_000_000
    return f"{code:06d}", hmac.new(k, b"geraet", "sha256").hexdigest()


def boot_beschreibbar():
    if lauf("findmnt", "-no", "OPTIONS", BOOT)[1].split(",")[:1] == ["ro"]:
        lauf("mount", "-o", "remount,rw", BOOT)


def schreiben_sicher(pfad, inhalt):
    """Auf die FAT-Partition: erst Kopie, dann umbenennen – ein Stromausfall lässt die alte oder die neue Datei zurück."""
    boot_beschreibbar()
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    tmp = pfad + ".neu"
    with open(tmp, "w" if isinstance(inhalt, str) else "wb") as f:
        f.write(inhalt)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, pfad)
    lauf("sync")


def konfig_speichern(k):
    schreiben_sicher(KONFIG, json.dumps(k, ensure_ascii=False, indent=1) + "\n")


# ---------- System ----------
def modell():
    if PC:                                      # z. B. „LENOVO ThinkCentre M720q“, „Fujitsu FUTRO S740“
        teile = [lesen(f"/sys/class/dmi/id/{n}") for n in ("sys_vendor", "product_version", "product_name")]
        teile = [t for t in teile if t and not re.search(r"to be filled|default string|^none$|^system", t, re.I)]
        if len(teile) > 2 and not re.search(r"[a-z]", teile[1], re.I):
            teile.pop(1)                        # Versionsnummer statt Name (Dell, HP)
        return ("PC " + " ".join(dict.fromkeys(teile))).strip()[:80]
    return lesen("/proc/device-tree/model", "unbekannt")


def temperatur():
    """CPU-Temperatur in °C (PC: coretemp/k10temp – die ACPI-Zone zeigt oft einen festen Wert)."""
    if PC:
        for h in sorted(glob_liste("/sys/class/hwmon/hwmon*")):
            if lesen(h + "/name") in ("coretemp", "k10temp", "zenpower", "cpu_thermal"):
                w = lesen(h + "/temp1_input")
                if w.isdigit():
                    return round(int(w) / 1000, 1)
    w = lesen("/sys/class/thermal/thermal_zone0/temp", "0")
    return round(int(w) / 1000, 1) if w.lstrip("-").isdigit() else 0


def ram_mb():
    """Arbeitsspeicher in MB (MemTotal; etwas unter der Nenngröße, z. B. 2-GB-Pi ≈ 1850). None, wenn unbekannt."""
    m = re.search(r"^MemTotal:\s+(\d+) kB", lesen("/proc/meminfo", ""), re.M)
    return int(m.group(1)) // 1024 if m else None


def schreibschutz_aktiv():
    if PC:                                      # live-System: immer schreibgeschützt (squashfs + RAM-Schicht)
        return True
    return "overlayroot=tmpfs" in lesen("/proc/cmdline")


def schreibschutz_setzen(an):
    """overlayroot (wie raspi-config): das Wort in cmdline.txt. Gibt True zurück, wenn sich die Datei geändert hat."""
    if PC or lauf("dpkg-query", "-W", "overlayroot")[0] != 0:
        return False
    pfad = BOOT + "/cmdline.txt"
    alt = lesen(pfad)
    ohne = " ".join(w for w in alt.split() if w != "overlayroot=tmpfs")
    neu = ("overlayroot=tmpfs " + ohne) if an else ohne
    if neu == alt:
        return False
    schreiben_sicher(pfad, neu + "\n")
    return True


def ausgaenge():
    """Status-Dateien der Bildschirm-Anschlüsse: Pi nur HDMI; PC alle außer Writeback (HDMI, DP, DVI, VGA, eDP, VM)."""
    if not PC:
        return sorted(glob_liste("/sys/class/drm/card*-HDMI-A-*/status"))
    alle = [p for p in glob_liste("/sys/class/drm/card*-*/status") if "-Writeback-" not in p]
    return sorted(alle, key=lambda p: ("-eDP-" in p or "-LVDS-" in p, p))    # eingebaute Bildschirme zuletzt


def hdmi():
    """Erster verbundener Ausgang: (verbunden, Name aus EDID, Ausgang)."""
    for st in ausgaenge():
        if lesen(st) == "connected":
            name = ""
            try:
                edid = open(os.path.dirname(st) + "/edid", "rb").read()
                for o in (54, 72, 90, 108):
                    if len(edid) >= o + 18 and edid[o:o + 3] == b"\0\0\0" and edid[o + 3] == 0xFC:
                        name = edid[o + 5:o + 18].split(b"\n")[0].decode(errors="replace").strip()
            except OSError:
                pass
            return True, name, os.path.basename(os.path.dirname(st)).split("-", 1)[1]
    return False, "", ""


def glob_liste(muster):
    import glob
    return glob.glob(muster)


def netz():
    """(art, ssid, signal, ip): art = kabel, wlan, hotspot oder keins."""
    ip = ""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
    except OSError:
        pass
    _, aus = lauf("nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device")
    art, ssid, signal = "keins", "", None
    for z in aus.splitlines():
        teile = z.split(":")
        if len(teile) < 4 or teile[2] != "connected":
            continue
        if teile[1] == "ethernet":
            art = "kabel"
            break
        if teile[1] == "wifi":
            art = "hotspot" if teile[3] == "sc-hotspot" else "wlan"
    if art == "wlan":
        _, aus = lauf("nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL", "device", "wifi", "list", "--rescan", "no")
        for z in aus.splitlines():
            if z.startswith("*:"):
                teile = z[2:].rsplit(":", 1)
                ssid, signal = teile[0].replace("\\:", ":"), int(teile[1]) if teile[1].isdigit() else None
    return art, ssid, signal, ip


def kabel_steckt():
    return any(lesen(p) == "1" for p in glob_liste("/sys/class/net/e*/carrier"))


def psk(ssid, passwort):
    """WPA2-Schlüssel (64 hex) – so steht das Passwort nicht im Klartext auf der Karte."""
    return hashlib.pbkdf2_hmac("sha1", passwort.encode(), ssid.encode(), 4096, 32).hex()


def wlan_einschalten():
    """Funk freigeben (seit 1.9). Raspberry Pi OS lässt WLAN im NetworkManager aus, bis eine Region gesetzt ist
    (WirelessEnabled=false; sonst schaltet der Imager es mit der OS-Anpassung ein) – rfkill allein reicht nicht."""
    lauf("rfkill", "unblock", "wifi")
    lauf("nmcli", "radio", "wifi", "on")


def wlan_verbindungen(netze, land):
    """Bekannte WLANs als NetworkManager-Verbindungen nur im Speicher (save no) – bei jedem Start neu aus der Konfiguration."""
    if land:
        lauf("iw", "reg", "set", land)
    wlan_einschalten()
    _, aus = lauf("nmcli", "-t", "-f", "NAME", "connection", "show")
    for name in aus.splitlines():
        if name.startswith("sc-wlan-"):
            lauf("nmcli", "connection", "delete", name)
    for i, n in enumerate(netze[:5]):
        lauf("nmcli", "connection", "add", "save", "no", "type", "wifi", "ifname", "wlan0", "con-name", f"sc-wlan-{i}",
             "ssid", n["ssid"], "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", n["psk"],
             "connection.autoconnect", "yes", "connection.autoconnect-priority", str(50 - i))


def wlan_verbinden(i, warten=45):
    lauf("nmcli", "connection", "up", f"sc-wlan-{i}", zeit=warten + 5)
    for _ in range(warten // 3):
        if netz()[0] == "wlan":
            return True
        time.sleep(3)
    return False


def wlan_suchen():
    _, aus = lauf("nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "yes", zeit=40)
    netze = {}
    for z in aus.splitlines():
        teile = re.split(r"(?<!\\):", z)
        if len(teile) >= 2 and teile[0]:
            ssid = teile[0].replace("\\:", ":")
            sig = int(teile[1]) if teile[1].isdigit() else 0
            netze[ssid] = max(sig, netze.get(ssid, 0))
    return sorted(netze, key=lambda s: -netze[s])[:30]


# ---------- HDMI-CEC ----------
def cec(an):
    """Fernseher per HDMI-CEC ein- oder ausschalten (Gerät /dev/cec0 bzw. cec1 am verbundenen Ausgang)."""
    geraete = sorted(glob_liste("/dev/cec*"))
    if not geraete:
        return False, "kein CEC-Gerät"
    ausgang = hdmi()[2]
    dev = geraete[1] if ausgang.endswith("-2") and len(geraete) > 1 else geraete[0]
    lauf("cec-ctl", "-d", dev, "--playback", "-o", "SignageCast")
    code, aus = lauf("cec-ctl", "-d", dev, "--to", "0", "--image-view-on" if an else "--standby", zeit=15)
    if an and code == 0:
        lauf("cec-ctl", "-d", dev, "--to", "0", "--active-source", "phys-addr=" + phys_adresse(dev), zeit=15)
    return code == 0, aus[-200:] if code else ""


def phys_adresse(dev):
    m = re.search(r"Physical Address\s*:\s*([0-9a-f.]+)", lauf("cec-ctl", "-d", dev)[1])
    return m.group(1) if m else "1.0.0.0"


def datei_hash(pfad):
    try:
        with open(pfad, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""
