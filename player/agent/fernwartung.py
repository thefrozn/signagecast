# SignageCast Player – Fernwartung (seit 1.3): verschlüsseltes Terminal aus der Verwaltung.
import base64, fcntl, hashlib, hmac, json, os, pty, secrets, select, signal, struct, termios, threading, time
from .basis import log

FW_LEER_S, FW_MAX_S = 600, 3600              # Ende nach 10 min ohne Eingabe, spätestens nach 60 min


def fw_schluessel(k):
    return hmac.new(bytes.fromhex(k["schluessel"]), b"fernwartung", "sha256").digest()


def _fw_xor(s, nonce, roh):
    if not roh:
        return b""
    strom = hashlib.shake_256(s + nonce).digest(len(roh))
    return (int.from_bytes(roh, "big") ^ int.from_bytes(strom, "big")).to_bytes(len(roh), "big")


def fw_verschluesseln(s, roh):
    nonce = secrets.token_bytes(16)
    return base64.b64encode(nonce + _fw_xor(s, nonce, roh)).decode()


def fw_entschluesseln(s, text):
    roh = base64.b64decode(text or "", validate=True)
    return _fw_xor(s, roh[:16], roh[16:]) if len(roh) >= 16 else b""


class Terminal:
    """Eine Shell-Sitzung: bash als root in einem PTY. Zwei Fäden: Ausgabe lesen und senden, Eingaben abholen."""
    def __init__(self, server, k, sid, spalten, zeilen):
        self.server, self.sid, self.s = server, sid, fw_schluessel(k)
        self.offen, self.grund, self.start = True, "", time.time()
        self.eingabe_zeit, self.n_ein, self.n_aus, self.groesse_rev = self.start, 0, 0, 0
        self.sperre = threading.Lock()
        umgebung = {"TERM": "xterm-256color", "HOME": "/root", "USER": "root", "LOGNAME": "root", "SHELL": "/bin/bash",
                    "LANG": "C.UTF-8", "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "SIGNAGECAST_FERNWARTUNG": "1"}
        self.pid, self.fd = pty.fork()
        if self.pid == 0:                           # Kind: nur noch die Shell starten
            try:
                os.chdir("/root")
                os.execve("/bin/bash", ["bash", "-l"], umgebung)
            finally:
                os._exit(127)
        self.groesse(spalten, zeilen)
        log(f"Fernwartung: Sitzung beginnt (Shell {self.pid})")
        threading.Thread(target=self._lesen, daemon=True).start()
        threading.Thread(target=self._holen, daemon=True).start()

    def groesse(self, spalten, zeilen):
        try:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", int(zeilen), int(spalten), 0, 0))
        except (OSError, ValueError):
            pass

    def _senden(self, roh, ende=""):
        with self.sperre:
            self.n_aus += 1
            daten = {"sid": self.sid, "n": self.n_aus, "daten": fw_verschluesseln(self.s, roh)}
            if ende:
                daten["ende"] = ende
        try:
            code, inhalt = self.server.anfrage("/player/terminal/aus", daten, zeit=20)
            return code == 200 and bool(json.loads(inhalt).get("offen"))
        except (OSError, PermissionError, ValueError):
            return True                            # kurz kein Netz: weiter versuchen (Zeitgrenzen gelten trotzdem)

    def _lesen(self):
        while self.offen:
            jetzt = time.time()
            if jetzt - self.eingabe_zeit > FW_LEER_S:
                return self.schliessen("leerlauf")
            if jetzt - self.start > FW_MAX_S:
                return self.schliessen("zeitgrenze")
            try:
                bereit = select.select([self.fd], [], [], 0.5)[0]
                if not bereit:
                    continue
                roh = os.read(self.fd, 65536)
                ende = time.time() + 0.02             # kurz sammeln: weniger, größere Anfragen
                while len(roh) < 65536 and time.time() < ende and select.select([self.fd], [], [], max(0, ende - time.time()))[0]:
                    teil = os.read(self.fd, 65536 - len(roh))
                    if not teil:
                        break
                    roh += teil
            except OSError:                          # Shell beendet (EIO)
                roh = b""
            if not roh:
                return self.schliessen("beendet")
            if not self._senden(roh):
                return self.schliessen("server", melden=False)

    def _holen(self):
        fehler = 0
        while self.offen:
            with self.sperre:
                self.n_ein += 1
                anfrage = {"sid": self.sid, "n": self.n_ein, "groesse_rev": self.groesse_rev}
            try:
                code, inhalt = self.server.anfrage("/player/terminal/ein", anfrage, zeit=30)
                d = json.loads(inhalt) if code == 200 else None
            except (OSError, PermissionError, ValueError):
                d = None
            if d is None:
                fehler += 1
                if fehler > 40:                      # gut 1 min kein Server
                    return self.schliessen("kein_server", melden=False)
                time.sleep(1.5)
                continue
            fehler = 0
            if not d.get("offen"):
                return self.schliessen("server", melden=False)
            if d.get("groesse_rev") and d["groesse_rev"] != self.groesse_rev:
                self.groesse_rev = d["groesse_rev"]
                self.groesse(d.get("spalten", 80), d.get("zeilen", 24))
            try:
                roh = fw_entschluesseln(self.s, d.get("daten"))
            except ValueError:
                roh = b""
            if roh:
                self.eingabe_zeit = time.time()
                try:
                    while roh:
                        roh = roh[os.write(self.fd, roh):]
                except OSError:
                    return self.schliessen("beendet")

    def _aufsammeln(self):
        try:
            os.waitpid(self.pid, 0)                  # kein Zombie
        except OSError:
            pass

    def schliessen(self, grund, melden=True):
        with self.sperre:
            if not self.offen:
                return
            self.offen, self.grund = False, grund
        for sig in (signal.SIGHUP, signal.SIGKILL):
            try:
                os.killpg(os.getpgid(self.pid), sig)
            except OSError:
                pass
            time.sleep(0.2)
        threading.Thread(target=self._aufsammeln, daemon=True).start()
        try:
            os.close(self.fd)
        except OSError:
            pass
        log(f"Fernwartung: Sitzung beendet ({grund}) nach {int(time.time() - self.start)} s")
        if melden:
            self._senden(b"", ende=grund)
