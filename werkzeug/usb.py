# SignageCast – USB-Datenträger einbinden (seit 0.87, läuft als root: signagecast-usb.service).
# Nur auf einer Installation direkt auf einem Rechner (Installations-ISO, Kompakt-Image für den Pi, Debian ohne Container).
# In LXC und Docker bindet der Host den Datenträger ein und reicht ihn als „Ordner auf dem Server“ durch.
#
# Ablauf (fest, ohne Befehle von außen):
#   1. Wunschliste lesen: /var/lib/signagecast/usb-auftrag.json schreibt der Datendienst (Benutzer signagecast) beim
#      Speichern der Speicherorte – nur UUIDs und „schreiben ja/nein“. Root liest sie wie testquelle.py: kein Link, echte
#      Datei, höchstens 16 KB, jede UUID nach festem Muster.
#   2. Angeschlossene USB-Datenträger suchen (lsblk): nur Platten am USB, nie eine, von der etwas außerhalb von
#      /media/signagecast eingebunden ist (Start von USB-SSD: die Systemplatte), nur vfat, exfat, ntfs, ext4.
#   3. Gewünschte einbinden unter /media/signagecast/<UUID> mit nosuid,nodev,noexec,nosymfollow; ohne „schreiben“ nur
#      lesend (ro). FAT/exFAT/NTFS gehören dann dem Dienst-Benutzer (umask 077); bei ext4 legt der Helfer mit „schreiben“
#      einen Ordner „SignageCast“ für ihn an (nur, wenn es ihn noch nicht gibt – nichts Vorhandenes wird umgestellt).
#   4. Nicht mehr gewünschte oder abgezogene aushängen (lazy: ein abgezogener Datenträger antwortet nicht mehr).
#   5. Zustand für die Verwaltung: /run/signagecast-usb/zustand.json (root, lesbar für alle, ohne Geheimnisse).
# Ausgelöst durch: Start des Rechners, die Path-Unit (Wunschliste geändert), udev (Datenträger an/ab) und einen Timer
# (alle 5 Minuten, falls ein Ereignis in einen laufenden Durchgang fiel).
import fcntl, json, os, pwd, re, stat, subprocess, sys, time

AUFTRAG = os.environ.get("SC_USB_AUFTRAG", "/var/lib/signagecast/usb-auftrag.json")
WURZEL = os.environ.get("SC_USB_WURZEL", "/media/signagecast")
ZUSTAND_ORDNER = os.environ.get("SC_USB_ZUSTAND_ORDNER", "/run/signagecast-usb")
UUID = re.compile(r"[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9A-Fa-f]{16}")
ARTEN = {"vfat": "vfat", "exfat": "exfat", "ntfs": "ntfs3", "ext4": "ext4"}     # Dateisystem -> Typ für mount
GEMEINSAM = "nosuid,nodev,noexec,nosymfollow,noatime"
MAX_AUFTRAG = 16384
MAX_ORTE = 20
EXT4_ORDNER = "SignageCast"
SYS_BLOCK = os.environ.get("SC_USB_SYS_BLOCK", "/sys/block")


def sauber(s, n=64):
    """Text vom Datenträger (Name, Modell) – kommt vom Gerät, also kürzen und ohne Steuerzeichen."""
    return re.sub(r"[\x00-\x1f\x7f]", "", str(s or "")).strip()[:n]


def dienst_kennung():
    try:
        p = pwd.getpwnam("signagecast")
        return p.pw_uid, p.pw_gid
    except KeyError:
        return None


def wunschliste(pfad=AUFTRAG, besitzer=None, mit_nummer=False):
    """{uuid: schreiben} aus der Datei des Datendienstes – leer bei allem, was nicht genau passt. mit_nummer=True:
    (wunsch, n) – n ist die Nummer der Anfrage, der Zustand nennt sie (die Verwaltung wartet genau auf diese)."""
    w = _wunschliste(pfad, besitzer)
    return w if mit_nummer else w[0]


def _wunschliste(pfad, besitzer):
    try:
        dfd = os.open(os.path.dirname(pfad), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return {}, 0
    try:
        try:
            fd = os.open(os.path.basename(pfad), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
        except OSError:
            return {}, 0
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            erlaubt = {0, os.geteuid()} | ({besitzer} if besitzer is not None else set())
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid not in erlaubt or st.st_size > MAX_AUFTRAG:
                return {}, 0
            roh = f.read(MAX_AUFTRAG + 1)
    finally:
        os.close(dfd)
    try:
        d = json.loads(roh)
    except ValueError:
        return {}, 0
    aus = {}
    for o in (d.get("orte") if isinstance(d, dict) else None) or []:
        if isinstance(o, dict) and isinstance(o.get("uuid"), str) and UUID.fullmatch(o["uuid"]) and len(aus) < MAX_ORTE:
            aus[o["uuid"]] = aus.get(o["uuid"], False) or o.get("schreiben") is True
    n = d.get("n") if isinstance(d, dict) else 0
    return aus, n if isinstance(n, int) and not isinstance(n, bool) and 0 <= n < 2 ** 63 else 0


def _einhaengepunkte(x):
    return [m for m in (x.get("mountpoints") or [x.get("mountpoint")]) if m]


def _alle(x):
    yield x
    for k in x.get("children") or []:
        yield from _alle(k)


def suchen(lsblk_json):
    """lsblk -J … -> {uuid: {...}} der nutzbaren Dateisysteme auf USB-Platten. Doppelte UUIDs (geklonte Sticks)
    werden markiert und nie eingebunden – sonst wäre nicht klar, welcher gemeint ist."""
    aus, doppelt = {}, set()
    for platte in (lsblk_json or {}).get("blockdevices") or []:
        if platte.get("type") != "disk" or platte.get("tran") != "usb":
            continue
        teile = list(_alle(platte))
        if any(not m.startswith(WURZEL + "/") for t in teile for m in _einhaengepunkte(t)):
            continue                                   # Systemplatte (z. B. Start von USB-SSD) – nie anfassen
        for t in teile:
            uuid, fs = t.get("uuid") or "", t.get("fstype") or ""
            if fs not in ARTEN or not UUID.fullmatch(uuid) or not str(t.get("path") or "").startswith("/dev/"):
                continue
            if uuid in aus:
                doppelt.add(uuid)
                continue
            aus[uuid] = {"uuid": uuid, "geraet": t["path"], "fs": fs, "name": sauber(t.get("label")),
                         "modell": sauber(platte.get("model")), "groesse": int(t.get("size") or 0)}
    for u in doppelt:
        aus[u]["doppelt"] = True
    return aus


def eingehaengt(mountinfo="/proc/self/mountinfo"):
    """{uuid: {"ro": bool}} – was unter WURZEL eingebunden ist (Name des Ordners = UUID)."""
    aus = {}
    try:
        with open(mountinfo) as f:
            zeilen = f.read().splitlines()
    except OSError:
        return aus
    for z in zeilen:
        f = z.split(" ")
        if len(f) < 6:
            continue
        punkt = f[4].replace("\\040", " ")
        if os.path.dirname(punkt) == WURZEL and UUID.fullmatch(os.path.basename(punkt)):
            aus[os.path.basename(punkt)] = {"ro": "ro" in f[5].split(",")}
    return aus


def optionen(fs, schreiben, kennung):
    o = [GEMEINSAM, "rw" if schreiben else "ro"]
    if fs in ("vfat", "exfat", "ntfs") and kennung:
        o.append(f"uid={kennung[0]},gid={kennung[1]},umask=077")
    if fs == "vfat":
        o.append("utf8")
    if fs == "ext4" and not schreiben:
        o.append("noload")                       # nur lesend: auch kein offenes Journal einspielen (nichts schreiben)
    return ",".join(o)


def befehl(args, zeit=60):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=zeit)
    except (OSError, subprocess.TimeoutExpired) as f:
        return 1, sauber(f, 200)
    return r.returncode, sauber((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "", 200)


def punkt_anlegen(uuid):
    """/media/signagecast/<UUID> als echter Ordner von root – nie durch einen Link."""
    # der Punkt selbst 700: ausgehängt sieht der Dienst „keine Rechte“, nie einen leeren Ordner (eingebunden gelten die
    # Rechte des Datenträgers)
    for p, modus in ((os.path.dirname(WURZEL), 0o755), (WURZEL, 0o755), (os.path.join(WURZEL, uuid), 0o700)):
        try:
            os.mkdir(p, modus)
        except FileExistsError:
            pass
        st = os.lstat(p)
        if not stat.S_ISDIR(st.st_mode) or (st.st_uid != os.geteuid() and p != os.path.dirname(WURZEL)):
            raise OSError(f"{p}: kein eigener Ordner")
    return os.path.join(WURZEL, uuid)


def ext4_ordner(punkt, kennung):
    """ext4 mit „schreiben“: Ordner SignageCast für den Dienst-Benutzer (nur neu anlegen, nie Vorhandenes ändern)."""
    if not kennung:
        return
    dfd = os.open(punkt, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            os.mkdir(EXT4_ORDNER, 0o700, dir_fd=dfd)
        except FileExistsError:
            return
        fd = os.open(EXT4_ORDNER, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dfd)
        try:
            os.fchown(fd, *kennung)
        finally:
            os.close(fd)
    finally:
        os.close(dfd)


def durchgang(wunsch, gefunden, drin, kennung, ausfuehren=befehl):
    """Einbinden/Aushängen -> {uuid: fehler} (leer = alles in Ordnung)."""
    fehler, drin = {}, dict(drin)
    for uuid, z in list(drin.items()):
        weg = uuid not in wunsch or uuid not in gefunden or gefunden[uuid].get("doppelt")
        punkt = os.path.join(WURZEL, uuid)
        if weg:
            ausfuehren(["umount", "-l", punkt])        # lazy: ein abgezogener Datenträger antwortet nicht mehr
            try:
                os.rmdir(punkt)
            except OSError:
                pass
        elif z["ro"] == wunsch[uuid]:
            # Schreibrecht geändert: aushängen und neu einbinden (ext4 nur lesend ohne Journal lässt sich nicht
            # einfach auf rw umstellen); gelingt das Aushängen nicht (in Benutzung), bleibt es, wie es ist
            code, text = ausfuehren(["umount", punkt])
            if code:
                fehler[uuid] = text or "umount"
            else:
                drin.pop(uuid)
    for uuid, schreiben in wunsch.items():
        g = gefunden.get(uuid)
        if not g:
            continue                                   # nicht angeschlossen – die Verwaltung meldet das
        if g.get("doppelt"):
            fehler[uuid] = "doppelt"
            continue
        if uuid in drin:
            continue
        try:
            punkt = punkt_anlegen(uuid)
        except OSError as f:
            fehler[uuid] = sauber(f, 200)
            continue
        code, text = ausfuehren(["mount", "-t", ARTEN[g["fs"]], "-o", optionen(g["fs"], schreiben, kennung), g["geraet"], punkt])
        if not code:
            # gegenprüfen: Hat zwischen Suche und Einbinden ein anderer Datenträger diesen Gerätenamen bekommen?
            c2, echt = ausfuehren(["findmnt", "-n", "-o", "UUID", "--mountpoint", punkt])
            if c2 or echt.strip().lower() != uuid.lower():
                ausfuehren(["umount", "-l", punkt])
                code, text = 1, "anderer Datenträger"
        if code:
            fehler[uuid] = text or "mount"
            try:
                os.rmdir(punkt)
            except OSError:
                pass
            continue
        if g["fs"] == "ext4" and schreiben:
            try:
                ext4_ordner(punkt, kennung)
            except OSError as f:
                fehler[uuid] = sauber(f, 200)
    return fehler


def zustand_schreiben(gefunden, drin, fehler, wunsch, n=0):
    os.makedirs(ZUSTAND_ORDNER, mode=0o755, exist_ok=True)
    geraete = []
    for uuid, g in sorted(gefunden.items()):
        geraete.append({k: g[k] for k in ("uuid", "fs", "name", "modell", "groesse")} | {
            "eingebunden": uuid in drin, "schreiben": uuid in drin and not drin[uuid]["ro"],
            "fehler": fehler.get(uuid, "doppelt" if g.get("doppelt") else "")})
    for uuid in wunsch:
        if uuid not in gefunden and fehler.get(uuid):
            geraete.append({"uuid": uuid, "fs": "", "name": "", "modell": "", "groesse": 0, "eingebunden": False,
                            "schreiben": False, "fehler": fehler[uuid]})
    tmp = os.path.join(ZUSTAND_ORDNER, ".zustand.neu")
    with open(tmp, "w") as f:
        json.dump({"zeit": int(time.time()), "n": n, "bloecke": bloecke(), "geraete": geraete}, f)
    os.chmod(tmp, 0o644)
    os.replace(tmp, os.path.join(ZUSTAND_ORDNER, "zustand.json"))


def lsblk():
    try:
        r = subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,TYPE,TRAN,UUID,FSTYPE,LABEL,SIZE,MODEL,MOUNTPOINTS"],
                           capture_output=True, text=True, timeout=30)
        d = json.loads(r.stdout) if r.returncode == 0 else None
        return d if isinstance(d, dict) and isinstance(d.get("blockdevices"), list) else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None                              # Fehler ist nicht „nichts angeschlossen“: dann nichts aushängen


def bloecke():
    """Billiger Abdruck der Blockgeräte (/sys/block) – ändert sich, sobald ein Datenträger an- oder abgesteckt wird."""
    try:
        return sorted(os.listdir(SYS_BLOCK))
    except OSError:
        return None


def ruhig(wunsch, n):
    """Nichts zu tun (Timer ohne USB-Speicherort): keine Wunschliste, nichts eingebunden, keine neue Anfrage und dieselben
    Blockgeräte wie beim letzten Zustand – ein neu angesteckter Stick wird so immer gesucht (Verwaltung, MCP, API)."""
    try:
        with open(os.path.join(ZUSTAND_ORDNER, "zustand.json")) as f:
            alt = json.load(f)
    except (OSError, ValueError):
        return False
    b = bloecke()
    return (not wunsch and not eingehaengt() and isinstance(alt, dict) and alt.get("n") == n
            and b is not None and alt.get("bloecke") == b)


def main():
    os.makedirs(ZUSTAND_ORDNER, mode=0o755, exist_ok=True)
    with open(os.path.join(ZUSTAND_ORDNER, ".sperre"), "w") as sp:
        fcntl.flock(sp, fcntl.LOCK_EX)
        kennung = dienst_kennung()
        vorher = None
        for _ in range(3):                             # fiel ein Ereignis in den Durchgang: noch einmal
            wunsch, n = wunschliste(besitzer=kennung[0] if kennung else None, mit_nummer=True)
            if vorher is None and ruhig(wunsch, n):
                return 0
            subprocess.run(["udevadm", "settle", "-t", "10"], capture_output=True)
            roh = lsblk()
            if roh is None:
                print("USB: lsblk ohne Ergebnis – diesmal nichts geändert", flush=True)
                return 1
            gefunden = suchen(roh)
            stand = (wunsch, n, sorted(gefunden))         # auch eine neue Anfrage („Neu suchen“) bekommt ihren Zustand
            if stand == vorher:
                break
            vorher = stand
            fehler = durchgang(wunsch, gefunden, eingehaengt(), kennung)
            zustand_schreiben(gefunden, eingehaengt(), fehler, wunsch, n)
            for uuid, f in fehler.items():
                print(f"USB {uuid}: {f}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
