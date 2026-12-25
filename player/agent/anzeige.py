# SignageCast Player – Bild und Ton: mpv (Stream, Hinweise) und Chromium im Direktmodus, Tonausgabe.
import json, os, re, shutil, signal, socket, subprocess, threading, time
from .basis import LAUF, PC, SOCK, STANDARD_ANZEIGE, glob_liste, lauf, lesen, log


# ---------- Bootbild (seit 2.9) ----------
BOOTBILD = "/usr/share/signagecast-player/bootbild"     # Logo-Videos (Images ab 0.94), sonst wie bisher Schwarz


def bootbild_laeuft():
    return lauf("plymouth", "--ping", zeit=5)[0] == 0


def bootbild_frei():
    """Das Bootbild (Plymouth) gibt den Bildschirm frei, bevor mpv oder cage ihn nimmt. --retain-splash: das letzte Bild
    bleibt stehen, bis das nächste Programm zeichnet – kein Schwarz dazwischen. Die Marke beendet die Frist
    (bootfrist.sh: Fehlerseite nach 3 min). Ohne Plymouth (Images bis 0.93) ändert sich nichts."""
    try:
        open(LAUF + "/bootbild-frei", "a").close()
    except OSError:
        pass
    if bootbild_laeuft():
        lauf("plymouth", "quit", "--retain-splash", zeit=10)


# ---------- Anzeige: mpv über JSON-IPC ----------
class Anzeige:
    def __init__(self):
        self.proc, self.sock, self.puffer, self.antworten, self.nr, self.gestartet = None, None, b"", {}, 0, 0
        self.sperre = threading.Lock()
        self.url, self.text, self.qr, self.art = None, None, None, "status"
        self.optionen = dict(STANDARD_ANZEIGE)
        self.ende_grund, self.zuletzt_pos, self.pos_zeit = "", None, time.time()

    def starten(self, optionen):
        self.beenden()
        self.gestartet = time.time()
        self.optionen = dict(optionen)
        os.makedirs(LAUF, exist_ok=True)
        try:
            os.chown(LAUF, *benutzer_ids())
        except (OSError, KeyError):
            pass
        if os.path.exists(SOCK):
            os.unlink(SOCK)
        o = self.optionen
        args = ["mpv", "--idle=yes", "--force-window=yes", "--fullscreen", "--no-terminal", "--config=no",
                f"--input-ipc-server={SOCK}", "--vo=gpu", "--gpu-context=drm", "--drm-mode=" + o.get("modus", "preferred"),
                "--hwdec=" + ("no" if o.get("hwdec") == "aus" else "vaapi,auto-safe" if PC else "drm-copy,v4l2m2m-copy,auto-copy-safe"),
                "--cache=yes", "--demuxer-max-bytes=64MiB", "--network-timeout=15", "--keep-open=no",
                "--image-display-duration=inf", "--osd-bar=no", "--osd-level=1", "--cursor-autohide=always",
                "--osc=no",                     # ohne Bedienleiste – und ohne das Leerlauf-Logo von mpv ab 0.38 (Debian 13)
                "--background-color=#000000", "--screenshot-format=jpg", "--screenshot-jpeg-quality=70",
                f"--volume={o.get('lautstaerke', 100)}", f"--video-rotate={o.get('drehung', 0)}",
                "--ao=alsa", "--audio-device=" + hdmi_ton(), "--audio-fallback-to-null=yes",
                "--hls-bitrate=max", "--profile=fast"]
        uid, gid = benutzer_ids()
        env = dict(os.environ, HOME=LAUF, XDG_RUNTIME_DIR=LAUF)
        bootbild_frei()
        try:
            self.proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                         user=uid, group=gid, extra_groups=gruppen(), env=env)
        except (OSError, KeyError) as f:
            log("mpv startet nicht:", f)
            return False
        threading.Thread(target=self._fehlerausgabe, args=(self.proc,), daemon=True).start()
        for _ in range(50):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SOCK)
                self.sock = s
                break
            except OSError:
                time.sleep(0.2)
        if not self.sock:
            log("mpv: keine Steuerverbindung")
            return False
        threading.Thread(target=self._lesen, daemon=True).start()
        url, text, qr, art = self.url, self.text, self.qr, self.art
        self.url, self.text = None, None
        if url:
            self.spielen(url)
        if text:
            self.zeigen(text, qr, art)
        return True

    def _fehlerausgabe(self, proc):
        for z in proc.stderr:
            z = z.decode(errors="replace").strip()
            if z and not z.startswith("[ffmpeg/") and "Opening " not in z:
                log("mpv:", z[:300])

    def laeuft(self):
        return self.proc is not None and self.proc.poll() is None and self.sock is not None

    def beenden(self):
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def _lesen(self):
        s = self.sock
        while s is self.sock:
            try:
                teil = s.recv(65536)
            except OSError:
                break
            if not teil:
                break
            self.puffer += teil
            while b"\n" in self.puffer:
                zeile, self.puffer = self.puffer.split(b"\n", 1)
                try:
                    m = json.loads(zeile)
                except ValueError:
                    continue
                if m.get("request_id"):                 # 0: Befehl ohne Warten – niemand holt die Antwort (Audit B13)
                    self.antworten[m["request_id"]] = m
                elif m.get("event") == "end-file" and m.get("reason") == "error":
                    self.ende_grund = str(m.get("file_error", "Fehler"))

    def befehl(self, *args, warten=True):
        if not self.sock:
            return None
        with self.sperre:
            self.nr += 1
            nr = self.nr
            try:                                    # ohne Warten keine request_id – die Antwort sammelte sich sonst (B13)
                self.sock.sendall(json.dumps(dict({"command": list(args)}, **({"request_id": nr} if warten else {}))).encode() + b"\n")
            except OSError:
                return None
        if not warten:
            return None
        for _ in range(50):
            if nr in self.antworten:
                return self.antworten.pop(nr)
            time.sleep(0.05)
        return None

    def eigenschaft(self, name):
        a = self.befehl("get_property", name)
        return a.get("data") if a and a.get("error") == "success" else None

    def spielen(self, url):
        self.text, self.qr = None, None
        self.befehl("osd-overlay", 1, "none", "", warten=False)
        if url != self.url or self.eigenschaft("idle-active"):
            self.url, self.ende_grund, self.zuletzt_pos, self.pos_zeit = url, "", None, time.time()
            self.befehl("set_property", "loop-file", "no", warten=False)
            self.befehl("loadfile", url, "replace")

    def zeigen(self, zeilen, qr=None, art="status"):
        """Text (Liste von Zeilen) wahlweise mit QR-Code links daneben. Seit 2.9 vor dem Logo (Bootbild) statt Schwarz:
        art="status" – Logo wie beim Start, darunter klein und ruhig die Zeilen; art="einrichtung" – kleines Logo oben,
        Text (Kopplungscode, „nicht eingerichtet“ …) unverändert in Größe und Lage. QR-Bildschirme (Hotspot, Freigabe)
        und „Bildschirm aus“ ([""]) bleiben wie bisher; ohne Logo-Videos (Images bis 0.93) Schwarz wie bisher."""
        if self.text == zeilen and self.qr == qr and self.art == art and self.url is None:
            return
        self.url, self.text, self.qr, self.art = None, zeilen, qr, art
        video = f"{BOOTBILD}/{'einrichtung' if art == 'einrichtung' else 'status'}.mp4"
        logo = not qr and zeilen != [""] and os.path.exists(video)
        if qr:
            bild = LAUF + "/qr.png"
            if lauf("qrencode", "-o", bild, "-s", "14", "-m", "2", qr)[0] == 0:
                os.chmod(bild, 0o644)
                self.befehl("set_property", "loop-file", "no", warten=False)
                self.befehl("loadfile", bild, "replace")
        elif logo:
            self.befehl("set_property", "loop-file", "inf", warten=False)
            self.befehl("loadfile", video, "replace")
        else:
            self.befehl("stop")
        esc = lambda t: t.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
        if logo and art == "status":            # unter dem Logo (Mitte bei 45 % der Höhe): Zustand hell, Rest leiser
            teile = [f"{{\\an5\\pos(960,{660 + 52 * i})\\fs{38 if i == 0 else 30}\\bord0\\shad0\\1c&H{'E6E4E2' if i == 0 else '9C9A98'}&}}{esc(z)}"
                     for i, z in enumerate(zeilen) if z]
        else:
            x = 1200 if qr else 960
            teile = [f"{{\\an{4 if qr else 5}\\pos({x if not qr else 1080},540)\\fs64\\bord0\\shad0\\b1}}{esc(zeilen[0])}"]
            for i, z in enumerate(zeilen[1:]):
                teile.append(f"{{\\an{4 if qr else 5}\\pos({x if not qr else 1080},{640 + 60 * i})\\fs38\\bord0\\shad0}}{esc(z)}")
        self.befehl("osd-overlay", 1, "ass-events", "\n".join(teile), 1920, 1080, warten=False)
        if qr:      # QR-Code links: Bild verkleinern und verschieben
            self.befehl("set_property", "video-zoom", -0.6, warten=False)
            self.befehl("set_property", "video-align-x", -0.85, warten=False)
        else:
            self.befehl("set_property", "video-zoom", 0, warten=False)
            self.befehl("set_property", "video-align-x", 0, warten=False)

    def gesund(self):
        """Läuft der Stream? (ok, Grund). Steht die Position 20 s still, gilt er als hängend."""
        if not self.url:
            return True, ""
        if self.eigenschaft("idle-active"):
            return False, self.ende_grund or "beendet"
        pos = self.eigenschaft("time-pos")
        if pos is not None and pos != self.zuletzt_pos:
            self.zuletzt_pos, self.pos_zeit = pos, time.time()
        if time.time() - self.pos_zeit > 30:
            return False, "hängt"
        return True, ""

    def neu_laden(self):
        url, self.url = self.url, None
        if url:
            self.spielen(url)

    def bildschirmfoto(self):
        pfad = LAUF + "/bild.jpg"
        for art in ("window", "video"):
            a = self.befehl("screenshot-to-file", pfad, art)
            if a and a.get("error") == "success" and os.path.exists(pfad):
                roh = open(pfad, "rb").read()
                os.unlink(pfad)
                return roh
        return None

    def video_info(self):
        return {"codec": self.eigenschaft("video-codec"), "breite": self.eigenschaft("width"), "hoehe": self.eigenschaft("height"),
                "hwdec": self.eigenschaft("hwdec-current"), "verworfen": self.eigenschaft("frame-drop-count")}


# ---------- Direktmodus: Chromium im Kiosk-Rahmen cage (Wayland, ohne Desktop) ----------
BROWSER_HOME = "/var/lib/signage"
BROWSER_AUFLOESUNG = {"preferred": "1920x1080", "1920x1080": "1920x1080", "1280x720": "1280x720", "3840x2160": "3840x2160"}


def chromium_pfad():
    return shutil.which("chromium") or shutil.which("chromium-browser")


class Browser:
    """Zeigt die TV-Seite des Servers. Ton über ALSA (eigener Lautstärkeregler „SignageCast“ vor dem HDMI-Ausgang)."""
    def __init__(self):
        self.proc, self.gestartet, self.url, self.optionen, self.lautstaerke = None, 0, None, {}, None

    @staticmethod
    def verfuegbar():
        return bool(shutil.which("cage") and chromium_pfad())

    def laeuft(self):
        return self.proc is not None and self.proc.poll() is None

    def _umgebung(self):
        return dict(os.environ, HOME=BROWSER_HOME, XDG_RUNTIME_DIR=LAUF, WAYLAND_DISPLAY="wayland-0", LIBSEAT_BACKEND="seatd")

    def _als_signage(self, *befehl, zeit=15):
        uid, gid = benutzer_ids()
        try:
            r = subprocess.run(befehl, capture_output=True, timeout=zeit, user=uid, group=gid, extra_groups=gruppen(), env=self._umgebung())
            return r.returncode, r.stdout
        except (OSError, subprocess.TimeoutExpired):
            return 1, b""

    def _ton(self):
        """ALSA: Kette „signagecast“ = Lautstärkeregler (softvol) vor dem HDMI-Gerät; Chromium spielt dorthin."""
        t = ton_geraet()
        if not t:
            return None
        art, karte, dev = t
        art = "hw" if art == "plughw" else art          # vor softvol kein zweites plug (die Kette hat schon eins)
        try:
            with open(BROWSER_HOME + "/.asoundrc", "w") as f:
                f.write(f'''pcm.signagecast {{ type plug; slave.pcm "sc_lautstaerke" }}
pcm.sc_lautstaerke {{ type softvol; slave.pcm "{art}:CARD={karte},DEV={dev}"; control {{ name "SignageCast"; card {karte} }} }}
''')
            os.chown(BROWSER_HOME + "/.asoundrc", *benutzer_ids())
        except (OSError, KeyError):
            return None
        return karte

    @staticmethod
    def seatd_sicherstellen():
        """seatd muss laufen (vergibt den Bildschirm an cage). Images bis 0.35 haben einen Drop-in mit /usr/bin/seatd – Debian
        liefert /usr/sbin/seatd, der Dienst startet dann nie. Reparatur zur Laufzeit unter /run (auch mit Schreibschutz)."""
        if os.path.exists("/run/seatd.sock") or not shutil.which("seatd"):
            return
        d = "/run/systemd/system/seatd.service.d"
        try:
            os.makedirs(d, exist_ok=True)
            with open(d + "/zz-signagecast.conf", "w") as f:
                f.write(f"[Service]\nExecStart=\nExecStart={shutil.which('seatd')} -g video\n")
        except OSError:
            return
        lauf("systemctl", "daemon-reload")
        lauf("systemctl", "reset-failed", "seatd.service")
        lauf("systemctl", "restart", "seatd.service")
        for _ in range(20):
            if os.path.exists("/run/seatd.sock"):
                log("seatd repariert und gestartet")
                return
            time.sleep(0.1)
        log("seatd startet nicht")

    def starten(self, url, optionen, sprache):
        self.beenden()
        self.seatd_sicherstellen()
        self.gestartet, self.url, self.optionen, self.lautstaerke = time.time(), url, dict(optionen), None
        os.makedirs(LAUF, exist_ok=True)
        try:
            os.makedirs(BROWSER_HOME, exist_ok=True)
            os.chown(LAUF, *benutzer_ids())
            os.chmod(LAUF, 0o700)
        except (OSError, KeyError):
            pass
        karte = self._ton()
        args = ["cage", "-d", "--", chromium_pfad(), "--kiosk", "--ozone-platform=wayland", "--noerrdialogs", "--disable-infobars",
                "--no-first-run", "--disable-session-crashed-bubble", "--disable-features=Translate,TranslateUI,MediaRouter",
                "--check-for-update-interval=31536000", "--autoplay-policy=no-user-gesture-required", "--password-store=basic",
                "--overscroll-history-navigation=0", "--disable-pinch", "--force-device-scale-factor=1", "--disk-cache-size=67108864",
                f"--user-data-dir={BROWSER_HOME}/chromium", f"--lang={'en-GB' if sprache == 'en' else 'de-DE'}"]
        if karte:
            args.append("--alsa-output-device=signagecast")
        if optionen.get("hwdec") == "aus":
            args.append("--disable-accelerated-video-decode")
        elif PC:                                    # VAAPI (Intel/AMD) unter Wayland – ohne passende Grafik nimmt Chromium die CPU
            args.append("--enable-features=AcceleratedVideoDecodeLinuxGL,AcceleratedVideoDecodeLinuxZeroCopyGL,VaapiVideoDecoder")
        args.append(url)
        uid, gid = benutzer_ids()
        bootbild_frei()                         # seit 2.9: Plymouth gibt frei, sein Bild bleibt bis cage zeichnet
        try:
            # cage selbst ohne WAYLAND_DISPLAY: sonst sucht wlroots eine vorhandene Wayland-Sitzung, statt den Bildschirm
            # zu nehmen („Could not connect to remote display“). Nur der Bildschirm, keine Eingabegeräte (seit 1.6): eine
            # angesteckte Maus (oder die einer VM) zeigt sonst cages Zeiger mitten im Bild, bis sie bewegt wird – der Kiosk
            # braucht weder Maus noch Tastatur
            umg = {k: v for k, v in self._umgebung().items() if k != "WAYLAND_DISPLAY"}
            umg.update(WLR_BACKENDS="drm")
            self.proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                         user=uid, group=gid, extra_groups=gruppen(), env=umg, start_new_session=True)
        except (OSError, KeyError, TypeError) as f:
            log("Browser startet nicht:", f)
            self.proc = None
            return False
        threading.Thread(target=self._fehlerausgabe, args=(self.proc,), daemon=True).start()
        threading.Thread(target=self._ausgabe_einstellen, args=(self.proc, karte), daemon=True).start()
        log("Direktmodus:", url.rsplit("/", 1)[0] + "/…")
        return True

    def _fehlerausgabe(self, proc):
        for z in proc.stderr:
            z = z.decode(errors="replace").strip()
            if "dbus/" in z or "WebGL1 blocklisted" in z:      # ohne Sitzungsbus/GPU unvermeidlich, nur Lärm im Protokoll
                continue
            if z and ("ERROR" in z or "FATAL" in z or z.startswith("[cage]") or "seat" in z.lower()):
                # Anzeigeschlüssel nie ins Protokoll (seit 0.96): Fehlerzeilen können die Startadresse /anzeige/<Schlüssel> enthalten
                log("Browser:", re.sub(r"(/anzeige/)[A-Za-z0-9_-]+", r"\1…", z)[:300])

    def _ausgabe_einstellen(self, proc, karte):
        """Nach dem Start: Auflösung und Drehung (wlr-randr), Lautstärke."""
        for _ in range(20):
            time.sleep(1)
            if proc.poll() is not None:
                return
            code, aus = self._als_signage("wlr-randr")
            namen = re.findall(rb"^(\S+)", aus, re.M)
            if code == 0 and namen:
                break
        else:
            return
        o = self.optionen
        dreh = {0: "normal", 90: "90", 180: "180", 270: "270"}.get(o.get("drehung", 0), "normal")
        for n in namen:
            self._als_signage("wlr-randr", "--output", n.decode(), "--mode", BROWSER_AUFLOESUNG.get(o.get("modus"), "1920x1080"), "--transform", dreh)
        self.lautstaerke_setzen(o.get("lautstaerke", 100), karte)

    def lautstaerke_setzen(self, wert, karte=None):
        t = ton_geraet()
        karte = karte or (t[1] if t else None)
        if karte and wert != self.lautstaerke and lauf("amixer", "-q", "-c", karte, "sset", "SignageCast", f"{min(100, int(wert))}%")[0] == 0:
            self.lautstaerke = wert                 # der Regler entsteht erst, wenn Chromium das erste Mal Ton abspielt

    def beenden(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(8)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except OSError:
                    pass
        self.proc, self.gestartet = None, 0

    def bildschirmfoto(self):
        """JPEG – Debians grim kann aber kein JPEG („jpeg support disabled“), dann PNG (seit 1.5; Server ab 0.36)."""
        code, roh = self._als_signage("grim", "-t", "jpeg", "-q", "70", "-", zeit=20)
        if code == 0 and roh[:2] == b"\xff\xd8":
            return roh
        code, roh = self._als_signage("grim", "-t", "png", "-l", "3", "-", zeit=20)
        return roh if code == 0 and roh[:8] == b"\x89PNG\r\n\x1a\n" else None


def benutzer_ids():
    import pwd
    p = pwd.getpwnam("signage")
    return p.pw_uid, p.pw_gid


def gruppen():
    import grp
    return [g.gr_gid for g in grp.getgrall() if g.gr_name in ("video", "render", "audio")]


def hdmi_ton():
    """ALSA-Gerät des HDMI-Tons (Pi 4/5: vc4hdmi0, Pi 3: vc4hdmi; PC: der HDMI/DP-Ausgang mit Bildschirm)."""
    if PC:
        return pc_ton()
    for z in lesen("/proc/asound/cards").splitlines():
        m = re.match(r"\s*\d+\s+\[(\w+)\s*\]", z)
        if m and "hdmi" in m.group(1).lower():
            return f"alsa/hdmi:CARD={m.group(1)},DEV=0"
    return "auto"


def pc_ton():
    """PC: HDMI-/DisplayPort-Ausgänge der Soundkarten; der mit angeschlossenem Bildschirm (ELD gefüllt) zuerst."""
    kandidaten = []
    for z in lesen("/proc/asound/cards").splitlines():
        m = re.match(r"\s*(\d+)\s+\[(\w+)\s*\]", z)
        if not m:
            continue
        nr, karte = m.groups()
        for pcm in sorted(glob_liste(f"/proc/asound/card{nr}/pcm*p")):
            if not re.search(r"HDMI|DP|DisplayPort", lesen(pcm + "/info")):
                continue
            dev = re.search(r"pcm(\d+)p$", pcm).group(1)
            eld = lauf("amixer", "-c", nr, "cget", f"iface=PCM,name=ELD,device={dev}")[1]
            m2 = re.search(r"values=(\d+)", eld)
            kandidaten.append((not (m2 and int(m2.group(1)) > 0), f"alsa/plughw:CARD={karte},DEV={dev}"))
    return sorted(kandidaten)[0][1] if kandidaten else "auto"


def ton_geraet():
    """(Art, Karte, Gerät) aus hdmi_ton(), z. B. ("hdmi", "vc4hdmi0", "0") – oder None (kein HDMI-Ton gefunden)."""
    m = re.match(r"alsa/(hdmi|plughw):CARD=(\w+),DEV=(\d+)$", hdmi_ton())
    return m.groups() if m else None
