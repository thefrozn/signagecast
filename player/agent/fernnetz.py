# SignageCast Player – Anderer Standort (seit 1.7): Tailscale/Headscale.
import json, os, re, shutil, subprocess, threading, urllib.parse
from .basis import BOOT, LAUF, datei_hash, konfig_speichern, lauf, log, netz, schreiben_sicher

class Fernnetz:
    """Anderer Standort (seit 1.7 / SignageCast 0.41): Tailscale oder Headscale. Steht „fern“ in signagecast.json, startet
    der Agent tailscaled selbst (der Systemdienst ist im Image aus) und tritt beim ersten Mal mit dem Einmal-Schlüssel bei;
    danach wird der Schlüssel aus der Datei gelöscht. tailscaled hält seinen Zustand unter /run (Schreibschutz); der Agent
    kopiert ihn bei Änderungen auf die Boot-/Datenpartition und beim Start zurück – so übersteht die Anmeldung Neustarts.
    Keine Protokolle an Tailscale (--no-logs-no-support), kein DNS und keine Routen aus dem Tailnet."""
    ORDNER = LAUF + "/tailscale"
    SOCK = LAUF + "/tailscaled.sock"

    def __init__(self, player):
        self.p, self.proc, self.naechster, self.geprueft, self.gesichert = player, None, 0, 0, ""
        self.faden, self.lief = None, False
        self.anmeldung, self.ohne_tag, self.url, self.anmelde_fehler = None, False, "", ""      # Link-Modus (seit 1.8)
        self.abgemeldet = False
        self.info, self.fehler = {}, ""
        self.dauerhaft = BOOT + "/signagecast/tailscale.state"
        self.zustand = self.ORDNER + "/tailscaled.state"

    def gewuenscht(self):
        return isinstance(self.p.k.get("fern"), dict)

    def ts(self, *a, zeit=20):
        return lauf("tailscale", "--socket=" + self.SOCK, *a, zeit=zeit)

    def starten(self):
        if not shutil.which("tailscaled") or not shutil.which("tailscale"):
            self.fehler = "fehlt"                 # ohne tailscale (Image vor 0.41, selbst gebaut) – sonst Absturz in Popen
            return
        os.makedirs(self.ORDNER, mode=0o700, exist_ok=True)
        if not os.path.exists(self.zustand) and os.path.exists(self.dauerhaft):
            shutil.copyfile(self.dauerhaft, self.zustand)
            os.chmod(self.zustand, 0o600)
            self.gesichert = datei_hash(self.zustand)
        self.proc = subprocess.Popen(["tailscaled", "--state=" + self.zustand, "--statedir=" + self.ORDNER,
                                      "--socket=" + self.SOCK, "--port=0", "--no-logs-no-support"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, TS_NO_LOGS_NO_SUPPORT="true"))
        log("Fernnetz: tailscaled gestartet")

    def optionen(self, f):
        """Immer dieselben Optionen – tailscale up lehnt sonst ab („requires mentioning all non-default flags“)."""
        arg = ["--hostname=" + (self.p.k.get("hostname") or "sc-player"), "--accept-dns=false", "--accept-routes=false"]
        if f.get("art") == "link" and f.get("tag") and not self.ohne_tag:
            arg.append("--advertise-tags=" + f["tag"])
        return arg + (["--login-server=" + f["login"]] if f.get("login") else [])

    def link_anmelden(self, f):
        """Link-Modus: tailscale up wartet im Hintergrund auf die Anmeldung; den Link liest schritt() aus dem Status.
        Erlaubt das Tailnet den Tag nicht (keine Zugriffsregel), noch einmal ohne Tag – die Verwaltung warnt dann."""
        if self.anmeldung and self.anmeldung.poll() is None:
            return
        if self.anmeldung is not None:            # beendet: war es der Tag?
            fehler = (self.anmeldung.stderr.read() if self.anmeldung.stderr else "") or ""
            if re.search(r"tag", fehler, re.I) and not self.ohne_tag:
                self.ohne_tag = True
                log("Fernnetz: Tag nicht erlaubt – Anmeldung ohne Tag")
            elif fehler.strip():
                self.anmelde_fehler = fehler.strip()[-160:]
        self.anmeldung = subprocess.Popen(["tailscale", "--socket=" + self.SOCK, "up", "--timeout=1800s", *self.optionen(f)],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)

    def abmelden(self):
        """In der Verwaltung entfernt (seit 1.8): selbst aus dem Tailnet abmelden und die Anmeldung vergessen."""
        if not self.gewuenscht() or not self.proc or self.proc.poll() is not None or self.abgemeldet:
            return
        self.abgemeldet = True
        self.ts("logout", zeit=30)
        for d in (self.zustand, self.dauerhaft):
            try:
                os.unlink(d)
            except OSError:
                pass
        log("Fernnetz: abgemeldet (in der Verwaltung entfernt)")

    def beitreten(self, f):
        datei = self.ORDNER + "/schluessel"
        fd = os.open(datei, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as d:
            d.write(f["schluessel"])
        try:
            code, aus = self.ts("up", "--auth-key=file:" + datei, "--timeout=90s", *self.optionen(f), zeit=120)
        finally:
            os.unlink(datei)
        if code == 0:
            log("Fernnetz: beigetreten")
            f.pop("schluessel", None)             # verbraucht – nicht im Klartext liegen lassen
            konfig_speichern(self.p.k)
        else:
            self.fehler = "anmeldung: " + aus[-160:]
            log("Fernnetz: Beitritt fehlgeschlagen:", aus[-300:])

    def schritt(self, jetzt):
        if not self.gewuenscht() or self.fehler == "fehlt":
            return
        if self.proc is None or self.proc.poll() is not None:
            if jetzt >= self.naechster and netz()[0] in ("kabel", "wlan"):
                self.naechster = jetzt + 30
                self.starten()
            return
        if jetzt - self.geprueft < 20:
            return
        self.geprueft = jetzt
        code, aus = self.ts("status", "--json", zeit=10)
        try:
            st = json.loads(aus) if code in (0, 1) and aus.startswith("{") else {}
        except ValueError:
            st = {}
        lage = st.get("BackendState", "")
        f = self.p.k["fern"]
        if self.faden and self.faden.is_alive():
            return
        if lage == "NeedsLogin" and f.get("schluessel"):
            self.faden = threading.Thread(target=self.beitreten, args=(f,), daemon=True)     # bis 2 min – Anzeige läuft weiter
            self.faden.start()
            return
        link = f.get("art") == "link"
        if link:                                  # bis zur Anmeldung über das Heimnetz melden (Link an die Verwaltung)
            self.p.server.ersatz = None if lage == "Running" else (f.get("lan") or None)
            self.url = st.get("AuthURL", "") if lage == "NeedsLogin" and re.match(r"https?://", str(st.get("AuthURL", ""))) else ""
            if lage == "NeedsLogin" and self.p.zustand != "gesperrt":
                self.link_anmelden(f)
        if lage == "Stopped":
            self.ts("up", "--timeout=30s", *self.optionen(f), zeit=40)
            return
        if lage != "Running":
            self.fehler = "abgemeldet" if lage == "NeedsLogin" else (lage.lower() or "startet")
            self.info = {}
            if lage == "NeedsLogin" and self.lief and not link and self.p.zustand != "gesperrt":   # gelöscht
                self.p.zustand = "fern_weg"
            return
        self.fehler, self.lief = "", True
        eigen = (st.get("Self") or {}).get("TailscaleIPs") or []
        ziel = urllib.parse.urlparse(self.p.k.get("server", "")).hostname or ""
        weg = ""
        for peer in (st.get("Peer") or {}).values():
            if ziel in (peer.get("TailscaleIPs") or []):
                weg = "direkt" if peer.get("CurAddr") else ("relay:" + peer["Relay"] if peer.get("Relay") else "")
                break
        self.info = {"ip": next((a for a in eigen if "." in a), ""), "weg": weg}
        h = datei_hash(self.zustand)
        if h and h != self.gesichert:             # Anmeldung neu oder Schlüssel erneuert: dauerhaft sichern
            try:
                with open(self.zustand, "rb") as d:
                    schreiben_sicher(self.dauerhaft, d.read())
                self.gesichert = h
            except OSError as x:
                log("Fernnetz: Zustand nicht gesichert:", x)

    def bericht(self):
        if not self.gewuenscht():
            return None
        b = dict(self.info, art=self.p.k["fern"].get("art", ""), fehler=self.fehler)
        if self.p.k["fern"].get("art") == "link":
            b.update(url=self.url, ohne_tag=self.ohne_tag, anmelde_fehler=self.anmelde_fehler if not self.info else "")
        return b
