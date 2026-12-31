#!/usr/bin/python3
# SignageCast Kompakt-Image für Raspberry Pi 4 und 5 (seit 0.86) – root-Werkzeug, nur Python-Standardbibliothek.
#
# Aufbau der Karte (MBR – auch ein Pi 3 muss sie lesen können, um die Meldung „zu klein“ zu zeigen):
#   p1  FAT  SCBOOT   128 MB  autoboot.txt (Pi 4/5: tryboot_a_b, welche Seite startet) + Startdateien der festen Seite
#                             (für Pi 3 und alte Pi-4-Bootloader ohne autoboot.txt)
#   p2  FAT  Boot A   256 MB  Kernel und Firmware der Seite A, cmdline.txt -> p5
#   p3  FAT  Boot B   256 MB  dasselbe für B -> p6
#   p4  erweitert
#   p5  ext4 System A  5 GB   schreibgeschützt (overlayroot: Änderungen nur im RAM)
#   p6  ext4 System B  5 GB   legt der erste Start an, das erste Update befüllt sie
#   p7  ext4 SCDATEN   Rest   legt der erste Start an: /var/lib/signagecast (Daten, Einstellungen unter config/ –
#                             /etc/signagecast ist ein Link dorthin), .staende/ (Stände vor dem Update, nur root),
#                             .system/ (nur root: A/B-Zustand, Passwort-Datei, Hostname, WLAN, Uhrzeit)
#
# Updates schreiben in die freie Seite (System klonen, dann darin installieren bzw. Pakete aktualisieren), sichern den
# Stand der Daten und starten die neue Seite genau einmal (reboot "0 tryboot"). Läuft sie gesund, wird sie fest
# eingetragen; sonst startet der Bootloader beim nächsten Mal wieder die alte Seite und die Daten kommen zurück.
# Server und Anzeige liegen auf derselben Seite – sie werden immer zusammen aktualisiert und zurückgerollt.
#
#   kompakt.py start         früh beim Start (vor dem Datendienst): Modell prüfen, Datenpartition, A/B-Auswertung …
#   kompakt.py waechter      Dienst: Startbildschirm am HDMI, Hotspot ohne Netz, Passwort-Datei sichern, Uhrzeit merken,
#                            Inselbetrieb (seit 0.98, insel.py): eigenes WLAN, Uhr vom Browser, Netzwerk-Modus wechseln
#   kompakt.py bestaetigen   nach dem Start einer neuen Seite: gesund? dann fest eintragen, sonst zurück
#   kompakt.py ab <aktion>   für werkzeug/aktualisieren.sh: signagecast <quelle> | system alle|sicherheit | zurueck |
#                            kompakt (Hostname, Streammodus)
#   kompakt.py status <ziel> <json>   Status-Datei für die Verwaltung sicher ablegen
import json, os, pwd, queue, re, secrets, shutil, signal, socket, subprocess, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # „python3 -I“ sucht hier nicht von selbst
import insel as I                            # noqa: E402  Inselbetrieb (seit 0.98)

MARKE = os.environ.get("SC_KOMPAKT_MARKE", "/usr/lib/signagecast-kompakt/kompakt")
VORLAGE = "/usr/lib/signagecast-kompakt/daten-vorlage"
DATEN = os.environ.get("SC_DATEN", "/var/lib/signagecast")
CONFIG = os.path.join(DATEN, "config")
STAENDE = os.path.join(DATEN, ".staende")
PROGRAMM = "/opt/signagecast"
STAND = os.path.join(PROGRAMM, "werkzeug", "stand.py")
LAUF = "/run/signagecast-kompakt"
ZUGANG = os.path.join(LAUF, "zugang-zeigen")  # solange es sie gibt, macht das Bild am HDMI der Konsole Platz (render/hdmi.py)
ZU_KLEIN = "/run/signagecast-zu-klein"
WURZEL = {"A": 5, "B": 6}
BOOT = {5: 2, 6: 3}
ROOT_MB = 5120
NUR_ROOT = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
RAM_MIN_KB = 3500 * 1024                    # ein Pi mit 4 GB meldet rund 3,7–3,8 GB
PW_ZEICHEN = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"   # ohne 0/O, 1/l/I (vom Bildschirm abtippen)
HOSTNAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
SHADOW = "/etc/shadow"
ROOT_UID = 0                                # im Betrieb root; die Tests setzen ihre eigene Kennung


def log(*a):
    print(*a, flush=True)


def lauf(*befehl, zeit=600, eingabe=None, pruefen=True, umgebung=None):
    r = subprocess.run(list(befehl), capture_output=True, text=True, timeout=zeit, input=eingabe,
                       env=dict(os.environ, **(umgebung or {})))
    if pruefen and r.returncode != 0:
        raise RuntimeError(f"{befehl[0]}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


# ---------- Ordner nur für root auf der Datenpartition ----------
def root_ordner(pfad):
    """Handle auf einen Ordner, der root gehört (700) und kein Link ist. /var/lib/signagecast gehört dem Dienst-Benutzer:
    Ist dort ein fremder Eintrag (Link, Datei, anderer Besitzer), wird er beiseitegelegt und ein eigener angelegt."""
    try:
        st = os.lstat(pfad)
        if not (os.path.isdir(pfad) and not os.path.islink(pfad) and st.st_uid == ROOT_UID and st.st_mode & 0o777 == 0o700):
            os.rename(pfad, f"{pfad}-ungueltig-{int(time.time())}")
            log("fremden Eintrag beiseitegelegt:", pfad)
    except FileNotFoundError:
        pass
    try:
        os.mkdir(pfad, 0o700)
    except FileExistsError:
        pass
    fd = os.open(pfad, NUR_ROOT)
    st = os.fstat(fd)
    if st.st_uid != ROOT_UID:
        os.close(fd)
        raise RuntimeError(f"{pfad} gehört nicht root")
    return fd


class System:
    """.system/ auf der Datenpartition (nur root) – alle Zugriffe über das Handle, nie über den Pfad."""
    def __init__(self):
        self.fd = root_ordner(os.path.join(DATEN, ".system"))

    def lesen(self, name, standard=None):
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=self.fd)
        except OSError:
            return standard
        with os.fdopen(fd) as f:
            return f.read()

    def json(self, name):
        try:
            return json.loads(self.lesen(name) or "{}")
        except ValueError:
            return {}

    def schreiben(self, name, inhalt, modus=0o600):
        tmp = f".{name}.{secrets.token_hex(4)}"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, modus, dir_fd=self.fd)
        with os.fdopen(fd, "w") as f:
            f.write(inhalt)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, name, src_dir_fd=self.fd, dst_dir_fd=self.fd)

    def weg(self, name):
        try:
            os.unlink(name, dir_fd=self.fd)
        except FileNotFoundError:
            pass

    def ordner(self, name):
        try:
            os.mkdir(name, 0o700, dir_fd=self.fd)
        except FileExistsError:
            pass
        return os.open(name, NUR_ROOT, dir_fd=self.fd)


def status(ziel, aktion, phase, meldung, extra=None):
    """Status für die Verwaltung (wie werkzeug/aktualisieren.sh): neue Datei im Datenordner über ein Handle anlegen und
    umbenennen – ein untergeschobener Link wird ersetzt, nie verfolgt."""
    d = {"aktion": aktion, "phase": phase, "meldung": meldung, "zeit": time.strftime("%Y-%m-%d %H:%M:%S"),
         "ts": int(time.time()), "neustart_noetig": False}
    d.update(extra or {})
    roh = json.dumps(d, ensure_ascii=False) + "\n"
    dfd = os.open(DATEN, NUR_ROOT)
    try:
        for name in ([f"aktualisierung-{ziel}.json"] if ziel else []) + ["aktualisierung.json"]:
            tmp = f".status.{secrets.token_hex(4)}"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dfd)
            with os.fdopen(fd, "w") as f:
                f.write(roh)
            os.replace(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        os.close(dfd)


def status_aus_shell(ziel, json_text):
    """Für aktualisieren.sh: fertiges JSON (eine Zeile) ablegen."""
    d = json.loads(json_text)
    dfd = os.open(DATEN, NUR_ROOT)
    try:
        name = f"aktualisierung{'-' + ziel if ziel else ''}.json"
        if not re.fullmatch(r"aktualisierung(-[a-z]{1,20})?\.json", name):
            raise SystemExit("ungültiges Ziel")
        tmp = f".status.{secrets.token_hex(4)}"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dfd)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
        os.replace(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        os.close(dfd)


# ---------- Karte, Seiten, autoboot.txt ----------
def wurzel_geraet():
    spec = next((t[5:] for t in open("/proc/cmdline").read().split() if t.startswith("root=")), "")
    if spec.startswith("/dev/"):
        return os.path.realpath(spec)
    return lauf("findfs", spec, zeit=30).stdout.strip()


def karte():
    """(Platte, Nummer der laufenden Systempartition, Kennung der Platte) – z. B. ("/dev/mmcblk0", 5, "4f2a1c9e")."""
    g = wurzel_geraet()
    name = os.path.basename(g)
    nr = int(open(f"/sys/class/block/{name}/partition").read())
    platte = "/dev/" + os.path.basename(os.path.dirname(os.path.realpath(f"/sys/class/block/{name}")))
    spec = next((t[5:] for t in open("/proc/cmdline").read().split() if t.startswith("root=")), "")
    m = re.fullmatch(r"PARTUUID=([0-9a-f]{8})-0\d", spec)
    return platte, nr, (m.group(1) if m else "")


def teil(platte, nr):
    return f"{platte}p{nr}" if platte[-1].isdigit() else f"{platte}{nr}"


def andere(nr):
    return WURZEL["B"] if nr == WURZEL["A"] else WURZEL["A"]


def seite(nr):
    return "A" if nr == WURZEL["A"] else "B"


def autoboot_text(fest, probe):
    return (f"# SignageCast Kompakt-Image: welche Seite startet (Pi 4/5, tryboot_a_b) – schreibt kompakt.py\n"
            f"[all]\ntryboot_a_b=1\nboot_partition={fest}\n[tryboot]\nboot_partition={probe}\n")


def autoboot_lesen(text):
    """{"all": n, "tryboot": m} aus autoboot.txt."""
    erg, abschnitt = {}, "all"
    for z in (text or "").splitlines():
        z = z.strip()
        m = re.fullmatch(r"\[(\w+)\]", z)
        if m:
            abschnitt = m.group(1)
        m = re.fullmatch(r"boot_partition=(\d+)", z)
        if m and abschnitt in ("all", "tryboot"):
            erg[abschnitt] = int(m.group(1))
    return erg


class P1:
    """p1 (SCBOOT) kurz einhängen – beschreibbar nur, wenn geschrieben wird (FAT verträgt Stromausfälle schlecht)."""
    def __init__(self, platte, schreiben=True):
        self.platte, self.ziel, self.rw = platte, os.path.join(LAUF, "p1"), schreiben

    def __enter__(self):
        os.makedirs(self.ziel, exist_ok=True)
        lauf("mount", "-t", "vfat", "-o", ("rw" if self.rw else "ro") + ",noatime,umask=022", teil(self.platte, 1), self.ziel)
        return self.ziel

    def __exit__(self, *a):
        os.sync()
        lauf("umount", self.ziel, pruefen=False)


def autoboot_setzen(platte, fest_wurzel, probe_wurzel):
    with P1(platte) as p1:
        tmp = os.path.join(p1, "autoboot.neu")
        with open(tmp, "w") as f:
            f.write(autoboot_text(BOOT[fest_wurzel], BOOT[probe_wurzel]))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, os.path.join(p1, "autoboot.txt"))


def autoboot(platte):
    with P1(platte, schreiben=False) as p1:
        try:
            return autoboot_lesen(open(os.path.join(p1, "autoboot.txt")).read())
        except OSError:
            return {}


def p1_auffrischen(platte, kennung, wurzel):
    """Startdateien der festen Seite nach p1 (für Pi 3 – zeigt dann die Meldung – und alte Pi-4-Bootloader ohne
    autoboot.txt, die p1 direkt starten). Scheitert es, startet ein Pi 4/5 trotzdem über autoboot.txt."""
    quelle = os.path.join(LAUF, "boot-fest")
    os.makedirs(quelle, exist_ok=True)
    lauf("mount", "-o", "ro", teil(platte, BOOT[wurzel]), quelle)
    try:
        with P1(platte) as p1:
            # erst überschreiben, dann Überzähliges löschen: ein Stromausfall mittendrin lässt einen startbaren Satz zurück
            for n in os.listdir(quelle):
                q = os.path.join(quelle, n)
                if os.path.isdir(q):
                    shutil.copytree(q, os.path.join(p1, n), dirs_exist_ok=True)
                else:
                    shutil.copy2(q, os.path.join(p1, n))
            for n in set(os.listdir(p1)) - set(os.listdir(quelle)) - {"autoboot.txt"}:
                p = os.path.join(p1, n)
                shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.unlink(p)
            cmd = os.path.join(p1, "cmdline.txt")
            if os.path.exists(cmd) and kennung:
                t = re.sub(r"root=PARTUUID=[0-9a-f]{8}-0\d", f"root=PARTUUID={kennung}-0{wurzel}", open(cmd).read())
                open(cmd, "w").write(t)
    finally:
        lauf("umount", quelle, pruefen=False)


def neustart(parameter=None):
    """Neu starten – mit Parameter für die Firmware („0 tryboot“: die Probe-Seite genau einmal). Den Parameter schreibt
    das Werkzeug selbst nach /run/systemd/reboot-param (dorthin legt ihn auch „systemctl reboot ARG“; so hängt es nicht
    an logind). Scheitert der Neustart, nie einfach weiterlaufen (der Dienst ist dann angehalten): ohne Parameter, zuletzt
    erzwungen. Ohne tryboot startet die alte Seite, und die Daten kommen zurück – sicher."""
    try:
        if parameter:
            with open("/run/systemd/reboot-param", "w") as f:
                f.write(parameter + "\n")
        else:
            os.unlink("/run/systemd/reboot-param")
    except OSError:
        pass
    os.sync()
    try:                                    # auf der Konsole (auch mit „quiet“): wohin der Neustart geht
        with open("/dev/kmsg", "w") as k:
            k.write(f"<2>SignageCast: Neustart{' mit ' + parameter if parameter else ''}\n")
    except OSError:
        pass
    for befehl in (["systemctl", "reboot"], ["systemctl", "reboot", "--force"], ["reboot", "-f"]):
        try:
            r = lauf(*befehl, pruefen=False, zeit=120)
        except subprocess.TimeoutExpired:
            r = subprocess.CompletedProcess(befehl, 1, "", "Zeit abgelaufen")
        if r.returncode == 0:
            return
        log("Neustart gescheitert:", " ".join(befehl), (r.stderr or r.stdout).strip()[-200:])
        try:
            status("", "neustart", "fehler", f"Neustart gescheitert ({' '.join(befehl)}): {(r.stderr or r.stdout).strip()[-200:]}")
        except Exception:
            pass


def p1_passend(platte, kennung, fest):
    """p1 muss auf die fest eingetragene Seite zeigen (Pi 3 und alte Bootloader starten p1 direkt) – auch nach einem
    Wiederherstellen oder einer misslungenen Probe, nicht nur nach einer Bestätigung. Sonst auffrischen."""
    try:
        with P1(platte, schreiben=False) as p1:
            cmd = open(os.path.join(p1, "cmdline.txt")).read()
        if kennung and f"root=PARTUUID={kennung}-0{fest}" in cmd:
            return
    except Exception:
        pass
    try:
        log("p1 zeigte nicht auf die feste Seite", seite(fest), "– aufgefrischt")
        p1_auffrischen(platte, kennung, fest)
    except Exception as f:
        log("p1 nicht aufgefrischt:", f)


# ---------- Modell ----------
def modell():
    try:
        return open("/proc/device-tree/model", "rb").read().rstrip(b"\0").decode(errors="replace")
    except OSError:
        return ""


def zu_klein(m=None, ram_kb=None):
    """Grund (Text) oder None. Ein Raspberry Pi muss ein Pi 4/400/CM4 oder Pi 5/500/CM5 sein, alle Geräte brauchen
    mindestens 4 GB RAM. Andere Modelle (z. B. der Emulator der Tests) gelten als passend, wenn der RAM reicht."""
    m = modell() if m is None else m
    if ram_kb is None:
        ram_kb = next((int(z.split()[1]) for z in open("/proc/meminfo") if z.startswith("MemTotal:")), 0)
    if m.startswith("Raspberry Pi") and not re.search(r"Raspberry Pi (4|400|5|500|Compute Module (4|5))\b", m):
        return m
    if ram_kb < RAM_MIN_KB:
        return f"{m or 'Rechner'}, {round(ram_kb / 1024 / 1024, 1)} GB RAM"
    return None


SCHRIFT = "/usr/share/consolefonts/Lat15-TerminusBold32x16.psf.gz"   # groß genug für den Fernseher (vom Sofa lesbar)
_schrift = {"gesetzt": False, "bootbild": False}


def konsole_bereit():
    """Einmal je Lauf: Bootbild weg, große Schrift – erst danach stimmt die Größe der Konsole (insel.konsolengroesse)."""
    if not _schrift["bootbild"]:            # seit 0.94: das Bootbild (Plymouth) macht dem Startbildschirm Platz
        _schrift["bootbild"] = True
        try:
            os.makedirs("/run/signagecast", exist_ok=True)
            open("/run/signagecast/bootbild-frei", "a").close()     # Frist (bootfrist.sh) erledigt
        except OSError:
            pass
        if shutil.which("plymouth"):
            try:
                lauf("plymouth", "quit", zeit=10, pruefen=False)
            except (OSError, subprocess.SubprocessError):
                pass
    if not _schrift["gesetzt"]:
        _schrift["gesetzt"] = True
        for s in (SCHRIFT, "/usr/share/consolefonts/Lat2-TerminusBold32x16.psf.gz"):
            if os.path.exists(s) and lauf("setfont", "-C", "/dev/tty1", s, pruefen=False).returncode == 0:
                break


def halbschrift():
    """Schrift mit Halbblock für QR-Codes laden (einmal; sonst gleich wie die normale). False: gibt es nicht."""
    konsole_bereit()
    if "halb" not in _schrift:
        ziel = os.path.join(LAUF, "schrift.psf")
        _schrift["halb"] = I.schrift_mit_halbblock(SCHRIFT, ziel) and lauf("setfont", "-C", "/dev/tty1", ziel, pruefen=False).returncode == 0
    return _schrift["halb"]


def konsole(text):
    """Text auf dem HDMI-Ausgang (Konsole tty1) – nur, solange dort nicht schon das Bild läuft. Die Konsolenschrift kennt
    nur Latin-1 (Umlaute ja, Gedankenstrich und Pfeile nicht): solche Zeichen werden ersetzt."""
    text = text.translate(str.maketrans({"–": "-", "›": ">", "„": '"', "“": '"', "…": "..."}))
    konsole_bereit()
    try:
        with open("/dev/tty1", "w") as t:
            t.write("\033[2J\033[H\033[?25l" + text + "\n")
    except OSError:
        pass


def meldung_zu_klein(grund):
    konsole("\n\n   SignageCast – Kompakt-Image\n\n"
            "   Dieses Gerät ist zu klein für den SignageCast-Server:\n"
            f"   {grund}\n\n"
            "   Nötig ist ein Raspberry Pi 4 oder 5 mit mindestens 4 GB Arbeitsspeicher.\n"
            "   Als Bildschirm-Player nutzt du dieses Gerät mit dem Player-Image (Geräte › Neues Gerät).\n\n"
            "   This device is too small for the SignageCast server.\n"
            "   A Raspberry Pi 4 or 5 with at least 4 GB of RAM is required.\n"
            "   Use this device as a screen player with the player image (Devices › New device).\n")


# ---------- erster Start ----------
P1_NEU = "sc-daten-neu"                      # Marke auf p1 (nur root): Datenpartition gerade angelegt, noch nie gefüllt


def partitionen_anlegen(platte):
    """p6 (System B, leer) und p7 (Daten bis zum Ende der Karte) in EINEM Schreibvorgang der Tabelle anlegen – ein
    Stromausfall lässt sie also entweder ganz oder gar nicht zurück. sfdisk statt parted: das System läuft aus p5 (in der
    erweiterten Partition) – nur die Tabelle ändern und dem Kernel die neuen Partitionen einzeln melden (partx)."""
    alt = lauf("sfdisk", "-d", platte).stdout
    zeilen = alt.splitlines()
    if any(re.search(r"\D7 : ", z) for z in zeilen):
        return
    if any(re.search(r"\D6 : ", z) for z in zeilen):                # aus einer älteren, halben Einteilung: weg damit
        zeilen = [z for z in zeilen if not re.search(r"\D6 : ", z)]
    neu = []
    for z in zeilen:
        if re.search(r"\D4 : ", z):                                  # erweiterte Partition bis zum Ende der Karte
            z = re.sub(r"size= *\d+, *", "", z)
        neu.append(z)
    neu += [f"size={ROOT_MB}MiB, type=83", "type=83"]
    lauf("sfdisk", "-q", "--no-reread", "--no-tell-kernel", "--force", platte, eingabe="\n".join(neu) + "\n")
    lauf("partx", "-u", "--nr", "4", platte, pruefen=False)
    lauf("partx", "-a", "--nr", "6:7", platte, pruefen=False)
    lauf("udevadm", "settle", pruefen=False)


def p1_marke(platte, setzen=None):
    """Marke auf p1 lesen (setzen=None) oder setzen/löschen. Nur root kann p1 beschreiben – anders als alles im Datenordner."""
    with P1(platte, schreiben=setzen is not None) as p1:
        p = os.path.join(p1, P1_NEU)
        if setzen is None:
            return os.path.exists(p)
        if setzen:
            with open(p, "w") as f:
                f.write("1")
        elif os.path.exists(p):
            os.unlink(p)


def datenpartition(platte):
    """Beim ersten Start p6 und p7 anlegen, p7 formatieren und aus der Vorlage füllen; danach nur einhängen.
    Formatiert wird NUR, wenn die Datenpartition nachweislich noch nie Daten hatte: gerade angelegt (Marke auf p1) oder
    das Füllen wurde unterbrochen (Label SCDATEN-NEU – das Label ändert nur root, nicht der Dienst-Benutzer). Gefüllt
    wird nur direkt nach dem Formatieren (leeres Dateisystem, keine Links des Dienst-Benutzers). Ist eine fertige
    Datenpartition (SCDATEN) nicht lesbar, wird nichts gelöscht: Meldung am HDMI, die Dienste starten nicht."""
    p7 = teil(platte, 7)
    if not os.path.exists(p7):
        log("erster Start: System B und Datenpartition anlegen")
        p1_marke(platte, True)
        partitionen_anlegen(platte)
        for _ in range(50):
            if os.path.exists(p7):
                break
            time.sleep(0.2)
    if os.path.ismount(DATEN):
        lauf("umount", DATEN, pruefen=False)
    os.makedirs(DATEN, exist_ok=True)
    typ = lauf("blkid", "-o", "value", "-s", "TYPE", p7, pruefen=False).stdout.strip()
    label = lauf("blkid", "-o", "value", "-s", "LABEL", p7, pruefen=False).stdout.strip()
    if typ == "ext4" and label == "SCDATEN":
        lauf("e2fsck", "-p", p7, pruefen=False)                      # nach einem Stromausfall still reparieren
        lauf("mount", "-o", "noatime,nosuid,nodev", p7, DATEN)
        return
    if not ((typ == "ext4" and label == "SCDATEN-NEU") or p1_marke(platte)):
        konsole("\n\n   SignageCast\n\n   Die Datenpartition ist nicht lesbar - es wird nichts gelöscht.\n"
                "   Karte bzw. SSD prüfen (am PC: e2fsck), sonst eine Sicherung auf eine neue Karte einspielen.\n\n"
                "   The data partition cannot be read - nothing is erased.\n")
        raise RuntimeError(f"Datenpartition {p7} nicht lesbar (Typ {typ or '-'}, Label {label or '-'}) – nichts formatiert")
    lauf("mkfs.ext4", "-q", "-F", "-L", "SCDATEN-NEU", "-m", "1", p7)
    lauf("mount", "-o", "noatime,nosuid,nodev", p7, DATEN)
    log("Datenpartition aus der Vorlage füllen")
    lauf("cp", "-a", VORLAGE + "/.", DATEN + "/")                    # in ein frisch formatiertes, leeres Dateisystem
    st = os.stat(VORLAGE)
    os.chown(DATEN, st.st_uid, st.st_gid)
    os.chmod(DATEN, 0o750)
    os.sync()
    lauf("tune2fs", "-L", "SCDATEN", p7)                             # fertig: ab jetzt nie mehr formatieren
    p1_marke(platte, False)


def startpasswort(sy):
    """Zufälliges Startpasswort für tvadmin (Anmeldung am Pi/Cockpit und Verwaltung auf 19090) – je Gerät neu, nie im
    Image. Steht am HDMI-Ausgang, bis es geändert ist."""
    if sy.lesen("eingerichtet"):
        return
    # erst das Passwort ablegen, dann setzen: unterbricht ein Stromausfall den ersten Start, nimmt der nächste dasselbe
    # (sonst hätte der Zugang auf 19090 ein nie gezeigtes Passwort)
    pw = (sy.lesen("startpasswort") or "").strip()
    if len(pw) < 12 or any(c not in PW_ZEICHEN for c in pw):
        pw = "".join(secrets.choice(PW_ZEICHEN) for _ in range(14))
        sy.schreiben("startpasswort", pw)
    lauf("chpasswd", eingabe=f"tvadmin:{pw}\n")
    sy.schreiben("startpasswort.abdruck", shadow_eintrag("tvadmin"))
    py = ('import sys; sys.path.insert(0, "/opt/signagecast/app"); import konten\n'
          'if not konten.vorhanden(): konten.anlegen("tvadmin", sys.stdin.read(), start=True)')
    lauf("runuser", "-u", "signagecast", "--", "env", "SC_EINSTELLUNGEN=/etc/signagecast/einstellungen.json",
         f"SC_DATEN={DATEN}", "python3", "-I", "-c", py, eingabe=pw)
    sy.schreiben("profil-offen", "1")
    sy.schreiben("eingerichtet", time.strftime("%Y-%m-%d %H:%M:%S"))
    shadow_sichern(sy)


# ---------- Passwort-Datei, Hostname, WLAN, Uhr ----------
def shadow_eintrag(name):
    for z in open(SHADOW):
        if z.split(":", 1)[0] == name:
            return z.split(":")[1]
    return ""


def shadow_sichern(sy):
    sy.schreiben("shadow", open(SHADOW).read(), 0o600)


def shadow_einspielen(sy):
    """Gesicherte Passwörter in /etc/shadow (liegt im RAM) übernehmen – nur Benutzer, die es im System gibt."""
    alt = {z.split(":", 1)[0]: z for z in (sy.lesen("shadow") or "").splitlines() if ":" in z}
    if not alt:
        return
    zeilen = [alt.get(z.split(":", 1)[0], z) for z in open(SHADOW).read().splitlines()]
    tmp = SHADOW + ".sc"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o640)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(zeilen) + "\n")
    st = os.stat(SHADOW)
    os.chown(tmp, st.st_uid, st.st_gid)
    os.replace(tmp, SHADOW)


def hostname_setzen(name):
    lauf("hostname", name)
    with open("/etc/hostname", "w") as f:
        f.write(name + "\n")
    hosts = [z for z in open("/etc/hosts").read().splitlines() if not z.startswith("127.0.1.1")]
    with open("/etc/hosts", "w") as f:
        f.write("\n".join(hosts + [f"127.0.1.1\t{name}"]) + "\n")


def nm_einbinden(sy):
    """WLAN-Zugänge von NetworkManager auf der Datenpartition (über das Handle eingebunden, folgt keinem Link)."""
    fd = sy.ordner("nm")
    try:
        ziel = "/etc/NetworkManager/system-connections"
        os.makedirs(ziel, exist_ok=True)
        if not os.path.ismount(ziel):
            subprocess.run(["mount", "--bind", f"/proc/self/fd/{fd}", ziel], pass_fds=(fd,), check=True)
    finally:
        os.close(fd)


def uhr_vorstellen(sy):
    """Ohne Echtzeituhr: die Uhr mindestens auf den zuletzt gespeicherten Stand stellen (wie fake-hwclock)."""
    try:
        t = int(sy.lesen("uhr") or 0)
    except ValueError:
        t = 0
    if t > time.time():
        time.clock_settime(time.CLOCK_REALTIME, t)
        log("Uhr auf den zuletzt gespeicherten Stand gestellt:", time.strftime("%Y-%m-%d %H:%M", time.localtime(t)))


def uhr_neu(sy):
    """Uhr des Inselbetriebs; früher als das Image gebaut wurde, kann es nicht sein."""
    return I.Uhr(sy, LAUF, int(os.stat(MARKE).st_mtime))


# ---------- start ----------
def start():
    os.makedirs(LAUF, exist_ok=True)
    grund = zu_klein()
    if grund:
        open(ZU_KLEIN, "w").write(grund)
        meldung_zu_klein(grund)
        log("zu klein:", grund)
        return
    platte, nr, kennung = karte()
    datenpartition(platte)
    sy = System()
    uhr_vorstellen(sy)
    os.close(root_ordner(STAENDE))                 # wie bei Docker: nur root, kein Link (stand.py prüft es auch)
    lauf(sys.executable, "-I", STAND, "reparieren", STAENDE, pruefen=False)
    name = (sy.lesen("hostname") or "signagecast").strip()
    hostname_setzen(name if HOSTNAME.fullmatch(name) else "signagecast")
    shadow_einspielen(sy)
    nm_einbinden(sy)
    netz = I.netz_lesen(sy)
    I.oeffentlich(LAUF, netz, os.path.isdir("/sys/class/net/wlan0"))   # vor dem Datendienst: er fragt nach Modus und Uhr
    if netz["modus"] == "insel":
        uhr_neu(sy).pruefen()
        if I.start_zaehlen(sy):
            log("dreimal kurz vom Strom getrennt – Zugangsdaten für 10 Minuten am HDMI")
            open(ZUGANG, "w").close()
    ab_auswerten(sy, platte, nr, kennung)
    startpasswort(sy)


def ab_auswerten(sy, platte, nr, kennung=""):
    ab = sy.json("ab.json")
    phase = ab.get("phase")
    if phase in ("probe", "zurueck_angefordert") and nr == ab.get("von"):
        # neue Seite lief nicht (oder nicht gesund) bzw. Wiederherstellen angefordert: Daten zurück, bevor der Dienst startet
        try:
            v = lauf(sys.executable, "-I", STAND, "wiederherstellen", STAENDE, ab.get("stand", ""), "--daten", DATEN,
                     "--etc", CONFIG, "--liste-nach", os.path.join(DATEN, "staende.json")).stdout.strip()
            ab.update(phase="zurueck", zeit=int(time.time()))
            sy.schreiben("ab.json", json.dumps(ab))
            if phase == "probe":
                # Ohne Probe-Start (die neue Seite hat sich nie gemeldet) kann der Bootloader tryboot nicht (Pi 4 mit altem
                # EEPROM) – sagen, statt nur „fehlgeschlagen“
                hinweis = "" if ab.get("probe_gestartet") else (" – die neue Systempartition wurde nie gestartet: Bootloader "
                                                                 "(EEPROM) des Pi aktualisieren (rpi-eeprom-update)")
                status("signagecast", "signagecast", "zurueck", f"Update auf {ab.get('version_nach')} fehlgeschlagen – "
                       f"Stand vor dem Update wiederhergestellt (Version {v}, Seite {seite(nr)}){hinweis}")
            else:
                status("zurueck", "zurueck", "zurueck", f"Stand vor dem Update wiederhergestellt (Version {v}, Seite {seite(nr)})")
            if kennung:
                p1_passend(platte, kennung, nr)            # p1 (Pi 3, alte Bootloader) wieder auf diese Seite
        except Exception as f:
            ab.update(phase="fehler", fehler=str(f)[:300])
            sy.schreiben("ab.json", json.dumps(ab))
            if phase == "zurueck_angefordert":
                # Wiederherstellen gewollt, aber die Daten ließen sich nicht zurückholen: die alte Version liefe auf den
                # Daten der neuen – also wieder die Seite fest eintragen, von der wir kamen, und dorthin neu starten
                status("zurueck", "zurueck", "fehler", f"Stand vor dem Update nicht (vollständig) wiederhergestellt ({f}) – "
                       f"zurück zu Version {ab.get('version_nach')}")
                autoboot_setzen(platte, ab.get("nach"), nr)
                os.sync()
                neustart()
            else:
                status("zurueck", "zurueck", "fehler", f"Stand vor dem Update nicht wiederhergestellt: {f}")
        return
    if phase in ("probe",) and nr == ab.get("nach"):
        ab["probe_gestartet"] = int(time.time())
        sy.schreiben("ab.json", json.dumps(ab))
        log("neue Seite", seite(nr), "läuft zur Probe – bestätigt wird nach der Gesundheitsprüfung")
        return
    # autoboot.txt passt zum Zustand? (FAT ist nicht stromausfallsicher: fehlt sie oder zeigt woandershin, neu schreiben)
    fest = {"ok": ab.get("nach"), "zurueck": nr, "fehler": nr}.get(phase)
    if fest in WURZEL.values():
        try:
            if autoboot(platte).get("all") != BOOT[fest]:
                log("autoboot.txt passte nicht zum Zustand – neu geschrieben")
                autoboot_setzen(platte, fest, andere(fest))
                if fest != nr:                      # die bestätigte Seite ist eine andere: dorthin neu starten
                    os.sync()
                    neustart()
                    return
        except Exception as f:
            log("autoboot.txt nicht geprüft:", f)
        if fest == nr and kennung:
            p1_passend(platte, kennung, fest)
    # unterbrochenes Update (Stromausfall beim Klonen/Installieren): die alte Seite läuft unverändert
    st = datei_im_datenordner("aktualisierung.json")
    if st.get("phase") == "laeuft":
        status(st.get("aktion") or "signagecast", st.get("aktion") or "signagecast", "fehler",
               "Update unterbrochen (Stromausfall oder Neustart) – es hat sich nichts geändert")


def datei_im_datenordner(name):
    """JSON-Datei des Dienstes als root lesen: über das Handle, kein Link, nur eine echte Datei, höchstens 64 KB, nie
    blockierend (eine untergeschobene Pipe oder /dev/zero hielte sonst den Start auf)."""
    import stat as st_
    try:
        dfd = os.open(DATEN, NUR_ROOT)
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
        finally:
            os.close(dfd)
        with os.fdopen(fd, "rb") as f:
            if not st_.S_ISREG(os.fstat(f.fileno()).st_mode):
                return {}
            d = json.loads(f.read(65536) or b"{}")
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def bestaetigen():
    """Nach dem Start der neuen Seite (tryboot): bis zu 15 min warten, bis Datendienst (und HDMI) gesund laufen; dann die
    Seite fest eintragen. Sonst neu starten – der Bootloader nimmt dann wieder die alte Seite, die Daten kommen zurück."""
    if os.path.exists(ZU_KLEIN):
        return
    sy = System()
    ab = sy.json("ab.json")
    platte, nr, kennung = karte()
    if ab.get("phase") != "probe" or nr != ab.get("nach"):
        return
    bis = time.time() + 900
    while time.time() < bis:
        if gesund(ab.get("version_nach")):
            autoboot_setzen(platte, nr, andere(nr))
            try:                                    # erst p1 (Pi 3, alte Bootloader), dann „ok“ – siehe ab_auswerten
                p1_auffrischen(platte, kennung, nr)
            except Exception as f:
                log("p1 nicht aufgefrischt:", f)
            ab.update(phase="ok", zeit=int(time.time()))
            sy.schreiben("ab.json", json.dumps(ab))
            status(ab.get("aktion", "signagecast"), ab.get("aktion", "signagecast"), "ok",
                   ab.get("meldung_ok") or f"aktualisiert von {ab.get('version_von')} auf {ab.get('version_nach')} (Seite {seite(nr)})")
            log("Seite", seite(nr), "fest eingetragen")
            return
        time.sleep(10)
    log("neue Seite nicht gesund – zurück zur alten")
    ab.update(phase="probe", ungesund=True)
    sy.schreiben("ab.json", json.dumps(ab))
    os.sync()
    neustart()


def gesund(version):
    import urllib.request
    try:
        if lauf("systemctl", "is-active", "-q", "signagecast", pruefen=False).returncode != 0:
            return False
        if version and open(os.path.join(PROGRAMM, "VERSION")).read().strip() != version:
            return False
        urllib.request.urlopen("http://127.0.0.1:8080/daten.json", timeout=5).read(1)
        if os.path.exists("/etc/signagecast/hdmi") and \
                lauf("systemctl", "is-active", "-q", "signagecast-hdmi", pruefen=False).returncode != 0:
            return False
        return True
    except Exception:
        return False


# ---------- Update in die freie Seite ----------
def _einhaengen(*a):
    lauf("mount", *a)


def seite_bauen(platte, nr, kennung, aufbau, log_datei):
    """Freie Seite neu aufbauen: Dateisystem anlegen, laufendes System (unverändert, ohne RAM-Änderungen) und Boot-Dateien
    klonen, dann aufbau(neu) im chroot. Gibt die Version der neuen Seite zurück."""
    frei = andere(nr)
    neu = os.path.join(LAUF, "neu")
    os.makedirs(neu, exist_ok=True)
    rp, bp = teil(platte, frei), teil(platte, BOOT[frei])
    if not os.path.exists(rp):
        raise RuntimeError(f"Systempartition {seite(frei)} fehlt")
    haenge = []
    try:
        lauf("mkfs.ext4", "-q", "-F", "-L", f"SC-SYSTEM-{seite(frei)}", rp)
        _einhaengen(rp, neu); haenge.append(neu)
        quelle = "/media/root-ro" if os.path.ismount("/media/root-ro") else "/"
        lauf("cp", "-a", "--one-file-system", quelle + "/.", neu + "/", zeit=3600)
        lauf("mkfs.vfat", "-F", "32", "-n", f"SCBOOT-{seite(frei)}", bp)
        bz = os.path.join(neu, "boot", "firmware")
        os.makedirs(bz, exist_ok=True)
        _einhaengen(bp, bz); haenge.append(bz)
        lauf("cp", "-r", "/boot/firmware/.", bz + "/")
        ersetzen_in(os.path.join(bz, "cmdline.txt"), r"root=PARTUUID=[0-9a-f]{8}-0\d", f"root=PARTUUID={kennung}-0{frei}")
        ersetzen_in(os.path.join(neu, "etc", "fstab"), r"PARTUUID=[0-9a-f]{8}-0\d(\s+/boot/firmware)",
                    f"PARTUUID={kennung}-0{BOOT[frei]}\\1")
        for d in ("dev", "dev/pts", "proc", "sys"):
            _einhaengen("--bind", "/" + d, os.path.join(neu, d)); haenge.append(os.path.join(neu, d))
        dz = os.path.join(neu, DATEN.lstrip("/"))
        _einhaengen("--bind", DATEN, dz); haenge.append(dz)
        r = os.path.join(neu, "etc", "resolv.conf")
        if os.path.lexists(r):
            os.rename(r, r + ".sc")
        shutil.copy("/etc/resolv.conf", r)
        try:
            aufbau(neu, log_datei)
        finally:
            os.unlink(r)
            if os.path.lexists(r + ".sc"):
                os.rename(r + ".sc", r)
        version = open(os.path.join(neu, "opt", "signagecast", "VERSION")).read().strip()
        if not os.path.exists(os.path.join(neu, "opt", "signagecast", "kompakt", "kompakt.py")):
            raise RuntimeError("neue Seite unvollständig (kompakt.py fehlt)")
        return version
    finally:
        os.sync()
        for h in reversed(haenge):
            lauf("umount", "-l", h, pruefen=False)


def ersetzen_in(pfad, muster, ersatz):
    """Genau eine Stelle in einer Datei ersetzen: erst lesen, dann schreiben. (Vor dem Release 0.86 wurde die Datei zum
    Schreiben geöffnet und damit geleert, bevor sie gelesen wurde – die neue Seite hatte eine leere cmdline.txt und
    startete nicht.) Kein Treffer: Abbruch statt einer Seite, die nicht startet."""
    with open(pfad) as f:
        alt = f.read()
    neu, n = re.subn(muster, ersatz, alt)
    if n != 1:
        raise RuntimeError(f"{pfad}: {n} Treffer statt 1 – neue Seite nicht startbar")
    with open(pfad + ".neu", "w") as f:
        f.write(neu)
        f.flush()
        os.fsync(f.fileno())
    os.replace(pfad + ".neu", pfad)


def chroot(neu, befehl, log_datei, umgebung=None):
    with open(log_datei, "a") as f:
        r = subprocess.run(["chroot", neu, "/bin/sh", "-c", befehl], stdout=f, stderr=subprocess.STDOUT, timeout=7200,
                           env=dict(os.environ, DEBIAN_FRONTEND="noninteractive", LC_ALL="C.UTF-8", **(umgebung or {})))
    if r.returncode != 0:
        raise RuntimeError(f"im neuen System fehlgeschlagen ({befehl.split()[0]} …, Code {r.returncode})")


def ab_update(aktion, aufbau, meldung_ok=None):
    sy = System()
    platte, nr, kennung = karte()
    log_datei = "/var/lib/signagecast-aktualisierung/letztes.log"
    os.makedirs(os.path.dirname(log_datei), mode=0o700, exist_ok=True)
    open(log_datei, "w").close()
    jetzt = open(os.path.join(PROGRAMM, "VERSION")).read().strip()
    status(aktion, aktion, "laeuft", f"Seite {seite(andere(nr))} wird vorbereitet (Anzeige läuft weiter)")
    try:
        neu_v = seite_bauen(platte, nr, kennung, aufbau, log_datei)
    except Exception as f:
        status(aktion, aktion, "fehler", f"Update fehlgeschlagen, nichts geändert: {f}")
        return 1
    status(aktion, aktion, "laeuft", "Stand vor dem Update wird gesichert")
    lauf("systemctl", "stop", "signagecast", pruefen=False)
    try:
        name = lauf(sys.executable, "-I", STAND, "anlegen", STAENDE, jetzt, "--daten", DATEN, "--etc", CONFIG,
                    "--liste-nach", os.path.join(DATEN, "staende.json"), zeit=3600).stdout.strip()
    except Exception as f:
        lauf("systemctl", "start", "signagecast", pruefen=False)
        status(aktion, aktion, "fehler", f"Stand vor dem Update ließ sich nicht sichern – Update abgebrochen: {f}")
        return 1
    ab = {"phase": "probe", "aktion": aktion, "von": nr, "nach": andere(nr), "version_von": jetzt, "version_nach": neu_v,
          "stand": name, "zeit": int(time.time()), "meldung_ok": meldung_ok}
    sy.schreiben("ab.json", json.dumps(ab))
    autoboot_setzen(platte, nr, andere(nr))
    status(aktion, aktion, "laeuft", f"Neustart in Version {neu_v} (Seite {seite(andere(nr))}) – zur Probe")
    os.sync()
    neustart("0 tryboot")
    return 0


def ab_signagecast(quelle):
    if not os.path.exists(os.path.join(quelle, "installieren.sh")):
        raise SystemExit("Paket ohne installieren.sh")

    def aufbau(neu, log_datei):
        ziel = os.path.join(neu, "tmp", "signagecast-paket")
        shutil.rmtree(ziel, ignore_errors=True)
        shutil.copytree(quelle, ziel, symlinks=True)
        chroot(neu, "cd /tmp/signagecast-paket && sh installieren.sh && rm -rf /tmp/signagecast-paket", log_datei,
               {"SC_CHROOT": "1", "SC_HDMI": "1"})
    return ab_update("signagecast", aufbau)


def ab_system(art):
    def aufbau(neu, log_datei):
        if art == "sicherheit":
            chroot(neu, "apt-get update -qq && P=$(apt-get -s -o Debug::NoLocking=1 upgrade | awk '/^Inst / && /-security/ {print $2}')"
                        " && { [ -z \"$P\" ] || apt-get install -y -qq --only-upgrade -o Dpkg::Options::=--force-confold $P; } && apt-get clean",
                   log_datei)
        else:
            chroot(neu, "apt-get update -qq && apt-get upgrade -y -qq -o Dpkg::Options::=--force-confold && apt-get clean", log_datei)
        chroot(neu, "rm -rf /var/lib/apt/lists/*", log_datei)
    return ab_update(art if art == "sicherheit" else "system", aufbau, "System-Updates installiert (Neustart in die aktualisierte Seite)")


def ab_zurueck():
    """„Stand vor dem Update wiederherstellen“: die andere Seite starten (sie enthält die Version vor dem letzten Update)
    und beim Start die Daten des neuesten Stands zurückholen."""
    sy = System()
    platte, nr, _ = karte()
    try:
        liste = json.loads(lauf(sys.executable, "-I", STAND, "liste", STAENDE).stdout or "[]")
    except Exception:
        liste = []
    if not liste:
        status("zurueck", "zurueck", "fehler", "kein Stand vor dem Update vorhanden")
        return 1
    neuester = liste[0]
    frei = andere(nr)
    probe = os.path.join(LAUF, "andere")
    os.makedirs(probe, exist_ok=True)
    try:
        lauf("mount", "-o", "ro", teil(platte, frei), probe)
        try:
            v_andere = open(os.path.join(probe, "opt", "signagecast", "VERSION")).read().strip()
        finally:
            lauf("umount", probe, pruefen=False)
    except Exception:
        v_andere = ""
    if v_andere != neuester["version"]:
        status("zurueck", "zurueck", "fehler", f"Seite {seite(frei)} enthält {v_andere or 'nichts'}, der Stand ist von "
               f"{neuester['version']} – Wiederherstellen nicht möglich")
        return 1
    ab = {"phase": "zurueck_angefordert", "aktion": "zurueck", "von": frei, "nach": nr, "stand": neuester["name"],
          "version_von": neuester["version"], "version_nach": open(os.path.join(PROGRAMM, "VERSION")).read().strip(),
          "zeit": int(time.time())}
    sy.schreiben("ab.json", json.dumps(ab))
    status("zurueck", "zurueck", "laeuft", f"Neustart in Version {neuester['version']} (Seite {seite(frei)})")
    lauf("systemctl", "stop", "signagecast", pruefen=False)
    autoboot_setzen(platte, frei, nr)
    os.sync()
    neustart()
    return 0


def ab_kompakt():
    """Aktion „kompakt“ der Verwaltung: gewünschten Hostname übernehmen (Datei hostname-wunsch im Datenordner, nur gültige
    Namen) und MediaMTX passend zum Streammodus starten oder anhalten (Marke stream-an)."""
    sy = System()
    meldungen, fehler = [], False
    dfd = os.open(DATEN, NUR_ROOT)
    try:
        try:
            fd = os.open("hostname-wunsch", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
            with os.fdopen(fd) as f:
                name = f.read(70).strip()
            os.unlink("hostname-wunsch", dir_fd=dfd)
        except FileNotFoundError:
            name = None
        except OSError:
            name = ""
        try:
            st = os.stat("stream-an", dir_fd=dfd, follow_symlinks=False)
            an = (st.st_mode & 0o170000) == 0o100000
        except FileNotFoundError:
            an = False
    finally:
        os.close(dfd)
    if name is not None:
        if HOSTNAME.fullmatch(name or "") and len(name) <= 63:
            hostname_setzen(name)
            sy.schreiben("hostname", name + "\n", 0o644)
            lauf("systemctl", "try-restart", "avahi-daemon", pruefen=False)
            meldungen.append(f"Hostname {name}")
        else:
            fehler = True
            meldungen.append("ungültiger Hostname")
    lauf("systemctl", "start" if an else "stop", "signagecast-mediamtx", pruefen=False)
    meldungen.append("Streammodus an" if an else "Streammodus aus")
    status("kompakt", "kompakt", "fehler" if fehler else "ok", ", ".join(meldungen), {"hostname": socket.gethostname(), "stream": an})
    return 1 if fehler else 0


# ---------- Wächter: HDMI-Startbildschirm, Hotspot, Sicherung der Passwort-Datei, Uhr ----------
def adressen():
    r = lauf("ip", "-4", "-o", "addr", "show", "scope", "global", pruefen=False).stdout
    return [m.group(1) for m in re.finditer(r"inet (\d+\.\d+\.\d+\.\d+)/", r) if not m.group(1).startswith("10.42.0.")]


class Hotspot:
    """Ohne Netzwerk: WLAN-Hotspot mit Einrichtungsseite (http://10.42.0.1) – nur, solange er läuft. Nach der Einrichtung
    schaltet er sich ab. Seit 0.98 mit insel=True das dauerhafte eigene WLAN (Inselbetrieb). (Ungetestet ohne echten Pi.)"""
    IP = I.IP
    insel = False
    waehlen = None                          # Funktion: „Ohne Router betreiben“ auf der Einrichtungsseite gewählt

    def __init__(self):
        self.an, self.server, self.pw, self.netze, self.fehler = False, None, "", [], ""
        self.ssid = "SignageCast-" + (open("/etc/machine-id").read().strip()[:4] if os.path.exists("/etc/machine-id") else "pi")

    def wlan_da(self):
        return os.path.isdir("/sys/class/net/wlan0")

    def starten(self):
        if self.an or not self.wlan_da():
            return
        lauf("rfkill", "unblock", "wifi", pruefen=False)
        lauf("nmcli", "radio", "wifi", "on", pruefen=False)
        if not self.insel:
            r = lauf("nmcli", "-t", "-f", "SSID", "device", "wifi", "list", "--rescan", "yes", zeit=40, pruefen=False).stdout
            self.netze = sorted({z.replace("\\:", ":") for z in r.splitlines() if z})[:30]
        self.pw = self.pw or I.passwort(PW_ZEICHEN)   # bleibt bis zum Neustart (WLAN-Versuche, B3), im Inselbetrieb dauerhaft
        self.vorbereiten()
        lauf("nmcli", "connection", "delete", "sc-hotspot", pruefen=False)
        r = lauf("nmcli", "connection", "add", "save", "no", "type", "wifi", "ifname", "wlan0", "con-name", "sc-hotspot",
                 "autoconnect", "no", "ssid", self.ssid, "802-11-wireless.mode", "ap", "802-11-wireless.band", "bg",
                 "ipv4.method", "shared", "ipv4.addresses", self.IP + "/24", "wifi-sec.key-mgmt", "wpa-psk",
                 "wifi-sec.proto", "rsn", "wifi-sec.pairwise", "ccmp", "wifi-sec.group", "ccmp",     # seit 0.98 nur WPA2
                 "wifi-sec.psk", self.pw, pruefen=False)
        if self.insel:                       # schon vor dem ersten Gast; abschotten() prüft danach, ob es gilt
            lauf("nft", "-f", "-", eingabe=I.NFT, pruefen=False)
        if r.returncode == 0:
            r = lauf("nmcli", "connection", "up", "sc-hotspot", zeit=60, pruefen=False)
        if r.returncode != 0:
            log("Hotspot startet nicht:", (r.stderr or r.stdout)[-200:])
            return
        self.an = True
        log("Hotspot an:", self.ssid, "(Inselbetrieb)" if self.insel else "")
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import html, urllib.parse
        hs, start = self, I.Startseite()

        class B(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def senden(self, text, status=200, kopf=None):
                roh = text.encode() if isinstance(text, str) else text
                self.send_response(status)
                for k, v in (kopf or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(roh)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(roh)

            def seite(self, fertig=False):
                opt = "".join(f"<option>{html.escape(s)}</option>" for s in hs.netze)
                inhalt = ("<p>Verbinde … / Connecting …</p>" if fertig else
                          "<h2>Mit meinem WLAN verbinden / Use my Wi-Fi</h2>"
                          f"<form method=post><label>WLAN<select name=ssid>{opt}<option value=''>…</option></select></label>"
                          "<label>SSID (anderes / other)<input name=ssid_frei autocapitalize=off></label>"
                          "<label>Passwort / password<input name=passwort type=password minlength=8 maxlength=63 required></label>"
                          "<button>Speichern / Save</button></form>" + (f"<p class=f>{html.escape(hs.fehler)}</p>" if hs.fehler else "") +
                          "<hr><h2>Ohne Router betreiben / Run without a router</h2>"
                          "<p>Kein Router, kein Internet: SignageCast behält dieses eigene WLAN dauerhaft.</p>"
                          "<p class=l>No router, no internet: SignageCast keeps this Wi-Fi of its own permanently.</p>"
                          "<form method=post><input type=hidden name=insel value=1><button>Ohne Router betreiben / Run without a router</button></form>")
                return I.seite("SignageCast – WLAN", inhalt)

            def do_GET(self):
                if hs.insel:
                    status, kopf, inhalt = start.antwort(self.path, self.client_address[0])
                    return self.senden(inhalt, status, kopf)
                self.senden(self.seite())

            def do_POST(self):
                n = max(0, min(int(self.headers.get("Content-Length") or 0), 4096))   # -1 hieße read(-1) (Audit S3)
                f = urllib.parse.parse_qs(self.rfile.read(n).decode(errors="replace"))
                if hs.insel:                         # im Inselbetrieb gibt es hier nichts einzurichten
                    return self.senden(I.startseite())
                if f.get("insel") == ["1"]:
                    hs.waehlen()
                    return self.senden(I.einrichtung_fertig(hs.ssid, hs.pw))
                ssid = (f.get("ssid_frei") or [""])[0].strip() or (f.get("ssid") or [""])[0].strip()
                pw = (f.get("passwort") or [""])[0]
                if not ssid or len(ssid) > 32 or not 8 <= len(pw) <= 63:
                    hs.fehler = "SSID / Passwort (8–63)"
                    return self.senden(self.seite())
                self.senden(self.seite(fertig=True))
                threading.Thread(target=hs.verbinden, args=(ssid, pw), daemon=True).start()
        try:
            self.server = ThreadingHTTPServer((self.IP, 80), B)
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        except OSError as f:
            log("Einrichtungsseite:", f)

    def vorbereiten(self):
        """Namen im eigenen WLAN zeigen alle auf den Pi (so öffnet das Handy die Seite von selbst) – NetworkManager liest den
        Ordner beim Start seines dnsmasq. /etc liegt im RAM."""
        try:
            os.makedirs("/etc/NetworkManager/dnsmasq-shared.d", exist_ok=True)
            with open("/etc/NetworkManager/dnsmasq-shared.d/signagecast.conf", "w") as f:
                f.write(f"address=/#/{self.IP}\n")
        except OSError as f:
            log("dnsmasq:", f)

    def abschotten(self):
        """Inselbetrieb: aus dem eigenen WLAN führt kein Weg ins Kabelnetz (NetworkManager „shared“ leitete sonst weiter).
        Doppelt: Filter im Kernel und Weiterleitung für wlan0 aus. Klappt beides nicht, geht das WLAN wieder aus."""
        ok = lauf("nft", "-f", "-", eingabe=I.NFT, pruefen=False).returncode == 0
        try:
            with open("/proc/sys/net/ipv4/conf/wlan0/forwarding", "w") as f:
                f.write("0")
            ok = True
        except OSError as f:
            log("Weiterleitung:", f)
        if not ok:
            log("Durchgang ins Kabelnetz nicht zu sperren – eigenes WLAN aus")
            self.stoppen()

    def laeuft(self):
        r = lauf("nmcli", "-t", "-f", "NAME", "connection", "show", "--active", pruefen=False).stdout
        return "sc-hotspot" in r.splitlines()

    def verbinden(self, ssid, pw):
        time.sleep(2)
        self.stoppen()
        r = lauf("nmcli", "device", "wifi", "connect", ssid, "password", pw, "ifname", "wlan0", zeit=90, pruefen=False)
        if r.returncode != 0:
            self.fehler = "Verbindung fehlgeschlagen / connection failed"
            log("WLAN:", (r.stderr or r.stdout)[-200:])
        else:
            self.fehler = ""
            log("WLAN eingerichtet:", ssid)

    def gaeste(self):
        return bool(lauf("iw", "dev", "wlan0", "station", "dump", pruefen=False).stdout.strip())

    def stoppen(self):
        if not self.an:
            return
        lauf("nmcli", "connection", "down", "sc-hotspot", zeit=30, pruefen=False)
        lauf("nmcli", "connection", "delete", "sc-hotspot", pruefen=False)
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        self.an = False
        log("Hotspot aus")


def wlan_bekannt():
    """Ein gespeichertes WLAN (außer dem eigenen Hotspot)?"""
    r = lauf("nmcli", "-t", "-f", "TYPE,NAME", "connection", "show", pruefen=False).stdout
    return any(z.startswith("802-11-wireless:") and z != "802-11-wireless:sc-hotspot" for z in r.splitlines())


def netz_pruefen(hs, z, jetzt):
    """Netz weg: nach 120 s Hotspot – auch später (Router-Neustart), nicht sofort; im Hotspot alle 300 s ohne Gäste das
    bekannte WLAN versuchen, sonst Hotspot wieder an (Audit B3, wie beim Player). z: offline_seit, hotspot_seit.
    shortcut: nur die Entscheidung ist getestet, nicht mit echtem WLAN (Emulator ohne WLAN) – auf einem echten Pi prüfen."""
    if adressen():
        z["offline_seit"] = jetzt
        if hs.an and not hs.gaeste():
            hs.stoppen()
        return
    if not hs.an:
        if jetzt - z["offline_seit"] > 120:
            hs.starten()
            z["hotspot_seit"] = jetzt
        return
    if jetzt - z["hotspot_seit"] > 300 and not hs.gaeste() and wlan_bekannt():
        hs.stoppen()
        lauf("nmcli", "device", "connect", "wlan0", zeit=60, pruefen=False)   # auch nach aufgegebenem Autoconnect
        for _ in range(30):
            if adressen():
                return
            time.sleep(2)
        hs.starten()
        z["hotspot_seit"] = jetzt


def startbildschirm(sy, hs):
    name = socket.gethostname()
    ips = adressen()
    pw = sy.lesen("startpasswort")
    z = ["", "   SignageCast", ""]
    if ips:
        z += [f"   Verwaltung / admin:   https://{ips[0]}:19090", f"                         https://{name}.local:19090"]
    elif hs.an:
        z += ["   Kein Netzwerk – WLAN einrichten / no network – set up Wi-Fi:",
              f"   WLAN „{hs.ssid}“, Passwort / password: {hs.pw}", f"   dann / then:  http://{Hotspot.IP}"]
    else:
        z += ["   Warte auf Netzwerk (Kabel oder WLAN) … / waiting for network …"]
    z += ["", f"   Hostname: {name}", "   Benutzer / user: tvadmin"]
    z += [f"   Startpasswort / start password: {pw}"] if pw else ["   (Passwort geändert / password changed)"]
    if hs.fehler:
        z += ["", "   " + hs.fehler]
    return "\n".join(z) + "\n"


def eingerichtet():
    """Einrichtungsassistent abgeschlossen? (gleiche Quelle wie render/hdmi.py)"""
    dfd = os.open(CONFIG, NUR_ROOT)
    try:
        fd = os.open("einstellungen.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
    except OSError:
        return False
    finally:
        os.close(dfd)
    try:
        with os.fdopen(fd, "rb") as f:
            d = json.loads(f.read(32 << 20) or b"{}")
        return isinstance(d, dict) and bool(d.get("assistent_fertig"))
    except (OSError, ValueError):
        return False


def inselbildschirm(sy, hs, zeigen):
    """Inselbetrieb: Zugangsdaten und QR-Codes nur bei der Einrichtung und im Fenster der Wiederherstellung (zeigen) –
    sonst steht hier nichts Geheimes, auch nicht, wenn gerade kein Kanal am HDMI läuft."""
    if not zeigen:
        return "\n   SignageCast\n"
    pw = sy.lesen("startpasswort")
    zeilen = ["", "   Benutzer / user: tvadmin" + (f"   Startpasswort / start password: {pw}" if pw else "")]
    if not hs.an:
        zeilen += ["", "   WLAN startet nicht / Wi-Fi does not start"]
    halb = halbschrift()                     # lädt die große Schrift: erst danach die Größe fragen
    return I.zugangsbild(hs.ssid, hs.pw, tuple(zeilen), I.konsolengroesse(), tuple(adressen()), halb)


# ---------- Netzwerk-Modus wechseln (seit 0.98) ----------
def wlan_verbinden(ssid, pw):
    """Mit dem Heim-WLAN verbinden (nach dem eigenen WLAN muss der Funkchip erst suchen: bis zu drei Versuche)."""
    for _ in range(3):
        lauf("nmcli", "device", "wifi", "rescan", "ifname", "wlan0", zeit=30, pruefen=False)
        time.sleep(4)
        r = lauf("nmcli", "device", "wifi", "connect", ssid, *(["password", pw] if pw else []), "ifname", "wlan0", zeit=90, pruefen=False)
        if r.returncode == 0:
            return True
        log("WLAN:", (r.stderr or r.stdout)[-200:])
    return False


def insel_an(hs, netz):
    """Eigenes WLAN mit Name und Passwort aus netz einschalten. True, wenn es läuft."""
    hs.stoppen()
    hs.insel, hs.ssid, hs.pw, hs.fehler = True, netz["ssid"], netz["pw"], ""
    lauf("nmcli", "device", "set", "wlan0", "autoconnect", "no", pruefen=False)     # sonst holt sich ein bekanntes WLAN den Funkchip
    hs.starten()
    if hs.an:
        hs.abschotten()
    return hs.an


def heimnetz_an(hs):
    hs.stoppen()
    hs.insel = False
    lauf("nmcli", "device", "set", "wlan0", "autoconnect", "yes", pruefen=False)


def netz_wechseln(sy, hs, alt, w):
    """Modus wechseln, ohne jemanden auszusperren: Klappt der neue Weg nicht, gilt wieder der alte. Gespeichert wird das
    Heimnetz erst, wenn der Pi dort eine Adresse hat. Ergebnis: (gültiger Modus, Fehlercode oder "")."""
    if w["modus"] == "insel":
        neu = {"modus": "insel", "ssid": w["ssid"], "pw": w["pw"]}
        if insel_an(hs, neu):
            I.netz_schreiben(sy, neu)
            return neu, ""
        if alt["modus"] == "insel":
            insel_an(hs, alt)
        else:
            heimnetz_an(hs)
            lauf("nmcli", "device", "connect", "wlan0", zeit=60, pruefen=False)
        return alt, "insel_start"
    heimnetz_an(hs)
    if w.get("wlan"):
        ok = wlan_verbinden(w["wlan"], w.get("wlan_pw") or "")
    else:
        if wlan_bekannt():
            lauf("nmcli", "device", "connect", "wlan0", zeit=60, pruefen=False)
        ok = True
    if ok:
        for _ in range(30):
            if adressen():
                neu = {"modus": "heimnetz", "ssid": "", "pw": ""}
                I.netz_schreiben(sy, neu)
                hs.pw = ""                              # ein späterer Einrichtungs-Hotspot bekommt ein neues Passwort
                return neu, ""
            time.sleep(2)
    insel_an(hs, alt)
    return alt, "heimnetz_weg"


def anfrage(d, z, uhr, wuensche):
    """Anfrage des Datendienstes (Bote). z: der gerade gültige Netzwerk-Modus."""
    if d.get("art") == "uhr":
        return {"ok": True, "gestellt": z["modus"] == "insel" and uhr.stellen(d.get("ts"), d.get("knopf") is True)}
    if d.get("art") != "netz":
        return {"ok": False}
    if not wuensche.empty():
        return {"ok": False, "code": "laeuft"}
    if d.get("modus") == "insel":
        if not os.path.isdir("/sys/class/net/wlan0"):
            return {"ok": False, "code": "kein_wlan"}
        w = {"modus": "insel", "ssid": d.get("ssid"), "pw": d.get("pw") or z["pw"]}
        if not I.ssid_ok(w["ssid"]) or not I.pw_ok(w["pw"]):
            return {"ok": False, "code": "eingabe"}
    elif d.get("modus") == "heimnetz" and z["modus"] == "insel":
        w = {"modus": "heimnetz", "wlan": d.get("wlan") or "", "wlan_pw": d.get("wlan_pw") or ""}
        if w["wlan"] and (not I.ssid_ok(w["wlan"]) or not isinstance(w["wlan_pw"], str) or not (w["wlan_pw"] == "" or 8 <= len(w["wlan_pw"]) <= 63)):
            return {"ok": False, "code": "eingabe"}
        if not w["wlan"] and not wlan_bekannt() and not adressen():
            return {"ok": False, "code": "kein_weg"}
    else:
        return {"ok": False, "code": "eingabe"}
    wuensche.put(dict(w, ab=time.monotonic() + 3))       # erst die Antwort zum Browser, dann das Netz wechseln
    return {"ok": True}


def zugang_fenster(z, jetzt, neu=False):
    """Fenster „Zugangsdaten am Fernseher“: 10 min ab jetzt (neu) bzw. ab dem Start mit gesetzter Marke, dann wieder zu."""
    if neu:
        open(ZUGANG, "w").close()
        z["bis"] = jetzt + I.FENSTER_S
    elif z["bis"] and jetzt >= z["bis"]:
        z["bis"] = 0.0
        try:
            os.unlink(ZUGANG)
        except FileNotFoundError:
            pass
    return bool(z["bis"])


def waechter():
    if os.path.exists(ZU_KLEIN):
        while True:
            time.sleep(3600)
    sy = System()
    hs = Hotspot()
    # alle Fristen über time.monotonic(): im Inselbetrieb stellt der Browser die Uhr (seit 0.98)
    zuletzt_bild, shadow_t, uhr_t, profil_t, insel_t = "", 0.0, -1e9, -1e9, -1e9
    netz = {"offline_seit": time.monotonic(), "hotspot_seit": 0.0}
    modus, fehler, uhr, wuensche = I.netz_lesen(sy), "", uhr_neu(sy), queue.Queue()
    fenster = {"bis": time.monotonic() + I.FENSTER_S if os.path.exists(ZUGANG) else 0.0}
    kurz = modus["modus"] == "insel"                      # zählt dieser Start noch als „kurz“?

    def ende(*_):
        if kurz:                                          # sauber heruntergefahren, nicht vom Strom getrennt
            I.zaehler_zurueck(sy)
        os._exit(0)
    signal.signal(signal.SIGTERM, ende)
    hs.waehlen = lambda: wuensche.put({"modus": "insel", "ssid": hs.ssid, "pw": hs.pw, "gleich": True, "ab": 0.0})
    try:
        I.Bote(os.path.join(LAUF, "bote"), pwd.getpwnam("signagecast").pw_uid, lambda d: anfrage(d, modus, uhr, wuensche))
    except (OSError, KeyError) as f:
        log("Bote:", f)
    while True:
        try:
            jetzt = time.monotonic()
            # Passwort-Datei liegt im RAM: jede Änderung (passwd, Cockpit) auf die Datenpartition sichern
            t = os.stat(SHADOW).st_mtime
            if t != shadow_t:
                if shadow_t:
                    shadow_sichern(sy)
                    if sy.lesen("startpasswort") and shadow_eintrag("tvadmin") != (sy.lesen("startpasswort.abdruck") or ""):
                        sy.weg("startpasswort")
                        sy.weg("startpasswort.abdruck")
                        log("Startpasswort geändert – nicht mehr am HDMI")
                shadow_t = t
            if jetzt - uhr_t > 600:
                sy.schreiben("uhr", str(int(time.time())))
                uhr_t = jetzt
            if sy.lesen("profil-offen") and jetzt - profil_t > 30:
                profil_t = jetzt
                profil_einspielen(sy)
            if kurz and jetzt >= I.KURZ_S:                # Laufzeit seit dem Einschalten
                kurz = False
                I.zaehler_zurueck(sy)
            if not wuensche.empty() and wuensche.queue[0]["ab"] <= jetzt:
                w = wuensche.queue[0]                     # bleibt in der Schlange, bis der Wechsel fertig ist
                try:
                    if w.get("gleich"):                   # aus dem Einrichtungs-Hotspot: Name, Passwort und WLAN bleiben
                        hs.insel, modus, fehler = True, {"modus": "insel", "ssid": w["ssid"], "pw": w["pw"]}, ""
                        I.netz_schreiben(sy, modus)
                        lauf("nmcli", "device", "set", "wlan0", "autoconnect", "no", pruefen=False)
                        hs.abschotten()
                    else:
                        modus, fehler = netz_wechseln(sy, hs, modus, w)
                        zugang_fenster(fenster, time.monotonic(), neu=True)
                    log("Netzwerk:", modus["modus"], fehler)
                    netz["offline_seit"] = insel_t = time.monotonic()
                    I.oeffentlich(LAUF, modus, hs.wlan_da(), fehler)
                finally:
                    wuensche.get()
            if modus["modus"] == "insel":
                uhr.pruefen()
                if jetzt - insel_t > 60:                  # läuft das eigene WLAN (noch)? sonst einschalten
                    if not hs.an or not hs.laeuft():
                        insel_an(hs, modus)
                    else:
                        hs.abschotten()                   # NetworkManager stellt die Weiterleitung bei Netzwechseln neu
                    insel_t = jetzt
            else:
                netz_pruefen(hs, netz, jetzt)
            offen = zugang_fenster(fenster, time.monotonic())
            if modus["modus"] == "insel":
                bild = inselbildschirm(sy, hs, offen or not eingerichtet())
            else:
                bild = startbildschirm(sy, hs)    # läuft am HDMI schon der Kanal (cage), ist die Konsole verdeckt
            if bild != zuletzt_bild:
                konsole(bild)
                zuletzt_bild = bild
        except Exception as f:
            log("Wächter:", repr(f))
        time.sleep(5)


def profil_einspielen(sy):
    """Startliste (profile/start.json) einmal über die API einspielen – wie installieren.sh bei einer Neuinstallation."""
    import urllib.request
    try:
        urllib.request.urlopen("http://127.0.0.1:8080/daten.json", timeout=5).read(1)
        roh = open("/usr/lib/signagecast-kompakt/start.json", "rb").read()
        anf = urllib.request.Request("http://127.0.0.1:8080/api/sicherung", data=roh,
                                     headers={"X-SignageCast": "1", "Content-Type": "application/json"})
        urllib.request.urlopen(anf, timeout=120).read()
        sy.weg("profil-offen")
        log("Startliste eingespielt")
    except Exception as f:
        log("Startliste noch nicht eingespielt:", f)


def main(a):
    if not os.path.exists(MARKE):
        raise SystemExit("kein Kompakt-Image")
    if a[:1] == ["start"]:
        return start()
    if a[:1] == ["waechter"]:
        return waechter()
    if a[:1] == ["bestaetigen"]:
        return bestaetigen()
    if a[:1] == ["status"] and len(a) == 3:
        return status_aus_shell(a[1], a[2])
    if a[:1] == ["ab"] and len(a) >= 2:
        if a[1] == "signagecast" and len(a) == 3:
            return ab_signagecast(a[2])
        if a[1] == "system" and len(a) == 3 and a[2] in ("alle", "sicherheit"):
            return ab_system(a[2])
        if a[1] == "zurueck":
            return ab_zurueck()
        if a[1] == "kompakt":
            return ab_kompakt()
    raise SystemExit(__doc__ or "kompakt.py start|waechter|bestaetigen|ab …")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) or 0)
