# SignageCast Player – Der Player: Einrichtung, Meldung, Befehle, Einstellungen, Agent-Update, Hauptschleife, Kopplung, Direktmodus.
import hashlib, hmac, json, os, re, secrets, sys, time, urllib.parse
from .basis import AGENT_BOOT, DH_P, EIGENE_DATEI, LAUF, PC, STANDARD_ANZEIGE, START, TEXTE, VERSION, ausgaenge, cec, datei_hash, dh_ableiten, glob_liste, hdmi, kabel_steckt, konfig_speichern, lauf, lesen, log, modell, netz, psk, ram_mb, schreiben_sicher, schreibschutz_aktiv, schreibschutz_setzen, temperatur, wlan_verbinden, wlan_verbindungen
from .anzeige import Anzeige, Browser, bootbild_laeuft
from .verbindung import Server
from .fernwartung import Terminal
from .paket import pruefen
from .fernnetz import Fernnetz
from .hotspot import Hotspot
from .offline import OFFLINE_PORT, Offline


def version_ab(text, mindestens):
    """„0.90.1“ (auch „0.90.1-dev“) mindestens so neu wie (0, 90, 1)? Unlesbar oder leer: nein."""
    z = re.findall(r"\d+", str(text or ""))[:3]
    return len(z) == 3 and tuple(map(int, z)) >= mindestens


# ---------- Player ----------
class Player:
    def __init__(self, k):
        self.k = k
        self.t = TEXTE.get(k.get("sprache"), TEXTE["de"])
        self.server = Server(k)
        self.anzeige = Anzeige()
        self.browser = Browser()
        self.direkt_fehler, self.rueckfall_bis, self.rueckfall, self.modus_alt = [], 0, "", None
        self.hotspot = Hotspot(self)
        self.soll = {}                      # letzte Antwort des Servers
        self.ergebnisse = []                # erledigte Befehle für die nächste Meldung
        self.kontakt = 0                    # Zeit der letzten erfolgreichen Meldung
        self.zustand, self.zustand_text = "start", ""
        self.bildschirm = None              # zuletzt per CEC gesetzt
        self.wlan_rev = k.get("wlan_rev", 0)
        self.offline_seit = time.time()
        self.netz_zeit, self.netz_art_alt = 0, "keins"
        self.letzte_meldung, self.wlan_laeuft, self.versuche, self.erkennen_bis, self.hotspot_seit = 0, False, 0, 0, 0
        self.kopplung, self.koppel_pause = None, 0     # laufende Kopplung (Image für mehrere Pis)
        self.terminal, self.fw_hinweis_an = None, False    # Fernwartung (seit 1.3)
        self.fern = Fernnetz(self)                         # anderer Standort (seit 1.7)
        self.offline = Offline(self)                       # Offline-Kopie für den Direktmodus (seit 2.0)

    # --- Einrichtung beim Start ---
    def einrichten(self):
        k = self.k
        if k.get("hostname"):
            lauf("hostnamectl", "set-hostname", k["hostname"])
        if k.get("zeitzone"):
            lauf("timedatectl", "set-timezone", k["zeitzone"])
        wlan_verbindungen(k.get("wlan") or [], k.get("land") or "DE")
        if schreibschutz_aktiv():          # Updates landen im RAM und wären nach dem Neustart weg – Pflege übernimmt der Server
            lauf("systemctl", "stop", "apt-daily.timer", "apt-daily-upgrade.timer")
        if PC:
            k.pop("pflege", None)
        if k.get("pflege") == "update" and not schreibschutz_aktiv():
            self.systemupdate()
        if schreibschutz_setzen(bool(k.get("schreibschutz", True))):
            self.neustart()

    def systemupdate(self):
        self.anzeige.zeigen([self.t["update"]])
        for _ in range(40):                 # bis zu 2 min auf Netz warten
            if netz()[0] in ("kabel", "wlan"):
                break
            time.sleep(3)
        code1, a1 = lauf("apt-get", "update", zeit=900)
        code2, a2 = lauf("env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "-y", "-o", "Dpkg::Options::=--force-confold",
                         "full-upgrade", zeit=3600)
        self.k.pop("pflege", None)
        self.k["letztes_update"] = {"zeit": int(time.time()), "ok": code1 == 0 and code2 == 0,
                                     "meldung": "" if code1 == 0 and code2 == 0 else (a2 or a1)[-300:]}
        konfig_speichern(self.k)
        log("Systemupdate:", "ok" if code1 == code2 == 0 else "Fehler")

    def neustart(self):
        self.anzeige.zeigen([self.t["neustart"]])
        time.sleep(2)
        lauf("sync")
        lauf("systemctl", "reboot")
        time.sleep(60)

    # --- WLAN ---
    def wlan_neu(self, ssid, passwort):
        """Aus der Einrichtungsseite: neues WLAN vorne einreihen, Hotspot aus, verbinden; klappt es nicht: Hotspot wieder."""
        self.wlan_laeuft = True
        try:
            self._wlan_neu(ssid, passwort)
        finally:
            self.wlan_laeuft = False

    def _wlan_neu(self, ssid, passwort):
        time.sleep(2)                       # Antwortseite noch ausliefern
        alt = self.k.get("wlan") or []
        neu = [{"ssid": ssid, "psk": psk(ssid, passwort)}] + [n for n in alt if n["ssid"] != ssid]
        self.hotspot.stoppen()
        self.anzeige.zeigen([self.t["wlan_versuch"].format(ssid=ssid)])
        wlan_verbindungen(neu, self.k.get("land") or "DE")
        if wlan_verbinden(0):
            self.k["wlan"] = neu[:5]
            konfig_speichern(self.k)
            self.hotspot.fehler = ""
            self.offline_seit = time.time()
            log("WLAN eingerichtet:", ssid)
        else:
            wlan_verbindungen(alt, self.k.get("land") or "DE")
            self.hotspot.fehler = self.t["wlan_fehler"].format(ssid=ssid)
            self.hotspot.starten()

    def wlan_vom_server(self, w):
        """WLAN-Wechsel aus der Verwaltung: neue Liste testen; erreicht der Player den Server damit nicht, zurück zur alten."""
        alt = self.k.get("wlan") or []
        netze = [{"ssid": str(n["ssid"])[:32], "psk": str(n["psk"])} for n in w.get("netze", []) if re.fullmatch(r"[0-9a-f]{64}", str(n.get("psk", "")))]
        netze = (netze + [n for n in alt if n["ssid"] not in {x["ssid"] for x in netze}])[:5]     # bisherige bleiben als Ersatz
        erg = {"art": "wlan", "rev": w["rev"], "ok": True, "hinweis": ""}
        wlan_verbindungen(netze, self.k.get("land") or "DE")
        if netze and netz()[0] != "kabel":
            ok = wlan_verbinden(0) and self.melden_versuch()
            if not ok:
                wlan_verbindungen(alt, self.k.get("land") or "DE")
                if alt:
                    wlan_verbinden(0)
                erg.update(ok=False, hinweis="nicht_erreichbar")
        elif netz()[0] == "kabel":
            erg["hinweis"] = "kabel"
        if erg["ok"]:
            self.k["wlan"] = netze
        self.k["wlan_rev"] = self.wlan_rev = w["rev"]
        konfig_speichern(self.k)
        self.ergebnisse.append(erg)

    # --- Meldung an den Server ---
    def bericht(self):
        art, ssid, signal, ip = netz()
        verbunden, tv_name, ausgang = hdmi()
        v = self.anzeige.video_info() if self.anzeige.url and self.anzeige.laeuft() else {}
        return {"version": VERSION, "modell": modell(), "ram_mb": ram_mb(), "netz": art, "ssid": ssid, "signal": signal, "ip": ip,
                "temperatur": temperatur(), "plattform": "pc" if PC else "pi",
                "drossel": lauf("vcgencmd", "get_throttled")[1].partition("=")[2], "laufzeit": int(time.time() - START),
                "hochgefahren": int(float(lesen("/proc/uptime", "0").split()[0])), "hdmi": verbunden, "tv_name": tv_name,
                "ausgang": ausgang, "zustand": self.zustand, "zustand_text": self.zustand_text, "video": v,
                "schreibschutz": schreibschutz_aktiv(), "cec": bool(glob_liste("/dev/cec*")), "wlan_rev": self.wlan_rev,
                "netze": [n["ssid"] for n in self.k.get("wlan") or []], "letztes_update": self.k.get("letztes_update"),
                "ergebnisse": self.ergebnisse[:10], "browser": Browser.verfuegbar(), "modus_ist": "direkt" if self.browser.laeuft() else "stream",
                "rueckfall": self.rueckfall if time.time() < self.rueckfall_bis else "",
                "fernwartung": bool(self.k.get("fernwartung")), "terminal": bool(self.terminal and self.terminal.offen),
                "fern": self.fern.bericht(), "offline": self.offline.bericht()}

    def melden_versuch(self):
        try:
            code, inhalt = self.server.anfrage("/player/melden", self.bericht())
            if code == 401 and self.server.versatz:           # Uhr wurde gerade korrigiert: gleich noch einmal
                code, inhalt = self.server.anfrage("/player/melden", self.bericht())
        except (OSError, PermissionError, ValueError) as f:
            self.zustand_text = str(f)[:120]
            return False
        if code in (403, 404, 410):
            self.zustand = "gesperrt" if code == 410 else "unbekannt"
            if code == 410:
                self.fern.abmelden()                # seit 1.8: auch aus dem Tailnet
            return False
        if code != 200:
            return False
        try:
            self.soll = json.loads(inhalt)
        except ValueError:
            return False
        self.ergebnisse = []
        self.kontakt = time.time()
        self.offline.soll_merken(self.soll)
        if self.offline.uhr_korrigieren(self.server.abweichung):
            self.server.versatz = 0
        return True

    # --- Befehle ---
    def befehle(self):
        for b in self.soll.get("befehle", []):
            art, erg = b.get("art"), {"id": b.get("id"), "art": b.get("art"), "ok": True}
            try:
                if art == "neustart":
                    self.ergebnisse.append(erg)
                    self.melden_versuch()
                    self.neustart()
                elif art == "player_neu":           # auch: Direktmodus nach einem Rückfall wieder versuchen
                    self.anzeige.beenden()
                    self.browser.beenden()
                    self.direkt_fehler, self.rueckfall_bis, self.rueckfall = [], 0, ""
                elif art == "bild":
                    roh = self.browser.bildschirmfoto() if self.browser.laeuft() else self.anzeige.bildschirmfoto()
                    if roh:
                        self.server.anfrage("/player/bild", roh=roh, zeit=60)
                    else:
                        erg["ok"] = False
                elif art == "protokoll":
                    text = lauf("journalctl", "-b", "-u", "signagecast-player", "-n", "300", "--no-pager")[1]
                    text += "\n\n== dmesg\n" + "\n".join(lauf("dmesg")[1].splitlines()[-80:])
                    self.server.anfrage("/player/protokoll", roh=text.encode()[-200000:], zeit=60)
                elif art in ("cec_an", "cec_aus"):
                    erg["ok"], erg["hinweis"] = cec(art == "cec_an")
                elif art == "erkennen":
                    self.erkennen_bis = time.time() + 30
                elif art == "systemupdate" and PC:      # live-System: Updates kommen mit einem neuen Image
                    erg.update(ok=False, hinweis="pc_image")
                elif art == "systemupdate":
                    self.k["pflege"] = "update"
                    konfig_speichern(self.k)
                    self.ergebnisse.append(erg)
                    self.melden_versuch()
                    if schreibschutz_aktiv():
                        schreibschutz_setzen(False)
                        self.neustart()
                    else:
                        self.systemupdate()
                        if schreibschutz_setzen(bool(self.k.get("schreibschutz", True))):
                            self.neustart()
                    continue
                else:
                    erg.update(ok=False, hinweis="unbekannt")
            except (OSError, PermissionError) as f:
                erg.update(ok=False, hinweis=str(f)[:200])
            self.ergebnisse.append(erg)

    # --- Fernwartung (seit 1.3) ---
    def fernwartung(self):
        """Sitzung starten, wenn der Server eine anbietet und dieser Pi Fernwartung erlaubt; sonst eine laufende beenden."""
        t, laeuft = self.soll.get("terminal"), self.terminal and self.terminal.offen
        if not self.k.get("fernwartung"):
            if laeuft:
                self.terminal.schliessen("abgeschaltet")
            return
        if laeuft and (not t or t.get("sid") != self.terminal.sid):
            self.terminal.schliessen("server", melden=False)
        elif t and not laeuft and isinstance(t.get("sid"), str) and re.fullmatch(r"[0-9a-f]{32}", t["sid"]) \
                and (not self.terminal or self.terminal.sid != t["sid"]):
            try:
                self.terminal = Terminal(self.server, self.k, t["sid"], t.get("spalten", 80), t.get("zeilen", 24))
            except OSError as f:
                log("Fernwartung: Shell startet nicht:", f)

    def fernwartung_hinweis(self):
        """Solange eine Sitzung läuft: klein oben rechts auf dem Fernseher (mpv; im Direktmodus zeigt ihn die TV-Seite)."""
        an = bool(self.terminal and self.terminal.offen)
        if an and self.anzeige.laeuft():
            self.anzeige.befehl("osd-overlay", 2, "ass-events", "{\\an9\\pos(1880,40)\\fs30\\bord2\\shad0\\1c&H00D7FF&}" + self.t["fw_hinweis"],
                                1920, 1080, warten=False)
        elif self.fw_hinweis_an and self.anzeige.laeuft():
            self.anzeige.befehl("osd-overlay", 2, "none", "", warten=False)
        self.fw_hinweis_an = an

    def einstellungen_anwenden(self):
        s = self.soll
        opt = {"lautstaerke": max(0, min(130, int(s.get("lautstaerke", 100)))), "drehung": s.get("drehung", 0) if s.get("drehung") in (0, 90, 180, 270) else 0,
               "modus": {"1080": "1920x1080", "2160": "3840x2160", "720": "1280x720"}.get(str(s.get("aufloesung")), "preferred"),
               "hwdec": "aus" if s.get("hwdec") == "aus" else "auto"}
        if opt != self.k.get("anzeige"):            # merken: nach dem Neustart gleich richtig gedreht
            self.k["anzeige"] = opt
            konfig_speichern(self.k)
        if self.browser.laeuft() and opt != self.browser.optionen:
            if {k: v for k, v in opt.items() if k != "lautstaerke"} == {k: v for k, v in self.browser.optionen.items() if k != "lautstaerke"}:
                self.browser.optionen = opt
                self.browser.lautstaerke_setzen(opt["lautstaerke"])
            else:
                self.browser.beenden()              # neu mit Drehung/Auflösung (nächste Runde)
        elif self.browser.laeuft() and self.browser.lautstaerke != opt["lautstaerke"]:
            self.browser.lautstaerke_setzen(opt["lautstaerke"])
        if s.get("modus") != self.modus_alt:        # Modus in der Verwaltung geändert: neuer Versuch ohne Rückfall
            self.modus_alt, self.direkt_fehler, self.rueckfall_bis, self.rueckfall = s.get("modus"), [], 0, ""
        if self.anzeige.laeuft() and opt != self.anzeige.optionen:
            if {k: v for k, v in opt.items() if k != "lautstaerke"} == {k: v for k, v in self.anzeige.optionen.items() if k != "lautstaerke"}:
                self.anzeige.befehl("set_property", "volume", opt["lautstaerke"], warten=False)
                self.anzeige.optionen = opt
            else:
                self.anzeige.starten(opt)
        elif not self.anzeige.laeuft():
            self.anzeige.optionen = opt
        if "schreibschutz" in s and bool(s["schreibschutz"]) != bool(self.k.get("schreibschutz", True)):
            self.k["schreibschutz"] = bool(s["schreibschutz"])
            konfig_speichern(self.k)
            if schreibschutz_setzen(self.k["schreibschutz"]):
                self.melden_versuch()
                self.neustart()
        if s.get("name") and s["name"] != self.k.get("name"):
            self.k["name"] = str(s["name"])[:60]
            konfig_speichern(self.k)
        w = s.get("wlan")
        if isinstance(w, dict) and isinstance(w.get("rev"), int) and w["rev"] > self.wlan_rev:
            self.wlan_vom_server(w)
        if s.get("bildschirm") in ("an", "aus") and s["bildschirm"] != self.bildschirm:
            ok, _ = cec(s["bildschirm"] == "an")
            self.bildschirm = s["bildschirm"]
            log("Bildschirm per CEC", s["bildschirm"], "ok" if ok else "ohne Antwort")
        elif s.get("bildschirm") is None:
            self.bildschirm = None
        h = s.get("agent")
        if h and h != datei_hash(EIGENE_DATEI):
            self.agent_aktualisieren(h)

    def agent_aktualisieren(self, soll):
        if datei_hash(AGENT_BOOT) == soll:     # liegt schon da und stürzte ab (start.sh nahm
            if not getattr(self, "_boot_agent_gemeldet", False):           # den eingebauten): nicht neu laden, sonst
                log("Agent-Update: dieser Agent stürzte ab – bleibe beim eingebauten bis zum Neustart")   # Schleife (B2)
                self._boot_agent_gemeldet = True
            return
        try:
            code, roh = self.server.anfrage("/player/agent", {}, zeit=60)
        except (OSError, PermissionError) as f:
            log("Agent-Update:", f)
            return
        if code == 200 and hashlib.sha256(roh).hexdigest() == soll:
            if not pruefen(roh):                # seit 0.78.1: ein vollständiges agent.pyz, jedes Modul übersetzbar
                return
            schreiben_sicher(AGENT_BOOT, roh)
            log("Agent aktualisiert – starte neu")
            self.anzeige.beenden()
            self.browser.beenden()
            sys.exit(0)

    # --- Hauptschleife ---
    def netz_art(self, jetzt):
        """Netzart (kabel, wlan, hotspot, keins) höchstens alle 15 s neu fragen – nmcli startet 1–2 Prozesse mit D-Bus
        (Audit P4; bis 2.7 bei jedem Schritt, alle 3 s). Die Grenzen für den Hotspot liegen bei 30–300 s."""
        if jetzt - self.netz_zeit >= 15:
            self.netz_art_alt, self.netz_zeit = netz()[0], jetzt
        return self.netz_art_alt

    def schritt(self):
        jetzt = time.time()
        try:
            self.fern.schritt(jetzt)
        except Exception as f:                  # das Fernnetz darf die Anzeige nie aufhalten
            log("Fernnetz:", repr(f)[:200])
        intervall = max(5, min(120, int(self.soll.get("intervall", 15))))
        if self.k.get("schluessel") and (jetzt - self.letzte_meldung >= intervall or (self.ergebnisse and jetzt - self.kontakt < 60)):
            self.letzte_meldung = jetzt
            if self.melden_versuch():
                self.einstellungen_anwenden()
                self.befehle()
                self.fernwartung()
        self.fernwartung_hinweis()
        self.offline.schritt(jetzt)
        if self.wlan_laeuft:
            self.browser.beenden()
            return
        direkt = self.direkt_gewuenscht(jetzt)
        if self.browser.laeuft() and not direkt:
            self.browser.beenden()
        if not self.anzeige.laeuft() and not direkt:
            if (hdmi()[0] or not ausgaenge()) and jetzt - self.anzeige.gestartet > 10:
                self.anzeige.starten(self.anzeige.optionen)
            return
        online = jetzt - self.kontakt < 60
        art = self.netz_art(jetzt)
        # Netz weg: nach 2 min Hotspot (beim Stromausfall bootet der Pi oft schneller als der Router – nicht zu früh);
        # im Hotspot alle 5 min ohne Gäste kurz die bekannten WLANs versuchen
        if art in ("kabel", "wlan") or kabel_steckt():
            self.offline_seit = jetzt
            if self.hotspot.aktiv:
                self.hotspot.stoppen()
        # vor dem Start des Hotspots frisch fragen: art ist bis 15 s alt (Review P4)
        elif art == "keins" and not self.hotspot.aktiv and jetzt - self.offline_seit > (30 if not self.k.get("wlan") else 120) and netz()[0] == "keins":
            self.hotspot.starten()
            self.hotspot_seit = jetzt
            if not direkt:
                return
        if self.hotspot.aktiv:
            if jetzt - self.hotspot_seit > 300 and self.k.get("wlan") and not self.hotspot.gaeste():
                self.hotspot.stoppen()
                if not direkt:
                    self.anzeige.zeigen([self.t["suche"]])
                wlan_verbindungen(self.k["wlan"], self.k.get("land") or "DE")
                if not wlan_verbinden(0, 60):
                    self.hotspot.starten()
                    self.hotspot_seit = time.time()
                self.netz_zeit = 0                  # gleich neu fragen: das WLAN steht jetzt vielleicht
            if not direkt:                          # mit Offline-Kopie läuft die Seite weiter, der Hotspot im Hintergrund
                return
        if not self.k.get("schluessel"):
            return self.koppel_schritt(jetzt)
        if self.erkennen_bis > jetzt:
            self.anzeige.zeigen([self.k.get("name", ""), f"{modell()} · {netz()[3]}", self.k["id"]], art="einrichtung")
            return
        if self.zustand in ("gesperrt", "unbekannt", "fern_weg"):
            self.anzeige.zeigen([self.t[self.zustand], self.k.get("name", "")], art="einrichtung")
            return
        if not online and self.fern.url and not direkt:   # anderer Standort per Link: hier freigeben (seit 1.8)
            self.zustand = "fern_link"
            self.anzeige.zeigen([self.t["fern_link"], self.k.get("name", ""), self.t["fern_link2"]], qr=self.fern.url)
            return
        aus_gemerkt = self.soll.get("bildschirm") == "aus" and self.offline.nutzbar()   # offline: letzter Zustand bleibt
        if not online and not self.anzeige.url and not direkt and not aus_gemerkt:
            self.zustand = "verbinde"
            self.anzeige.zeigen([self.t["verbinde"] if jetzt - START < 90 else self.t["kein_server"],
                                 self.k.get("name", ""), self.server.basis()] + ([self.zustand_text] if self.zustand_text else []))
            return
        stream = self.soll.get("stream")
        if not stream:
            self.zustand = "kein_tv"
            self.anzeige.zeigen([self.t["kein_tv"], self.k.get("name", "")])
            return
        if self.soll.get("bildschirm") == "aus":      # Bildschirm laut Zeitplan aus: Stream anhalten, Server rendert dann nicht
            self.zustand = "aus"
            self.anzeige.zeigen([""])
            return
        if direkt:
            return self.direkt_schritt(jetzt)
        u = urllib.parse.urlparse(self.server.basis())
        url = f"http://{u.hostname}:{stream['port']}/{stream['pfad']}/index.m3u8"
        if self.anzeige.url != url:
            self.anzeige.spielen(url)
            self.versuche = 0
            return
        ok, grund = self.anzeige.gesund()
        if ok:
            self.zustand, self.zustand_text, self.versuche = "spielt", "", 0
            return
        self.zustand, self.zustand_text = "stream_fehler", grund
        self.versuche += 1
        if self.versuche <= 3 or self.versuche % 5 == 0:
            log("Stream:", grund, "– lade neu")
            self.anzeige.neu_laden()
        if self.versuche > 3:
            self.anzeige.befehl("osd-overlay", 1, "ass-events", "{\\an2\\fs34\\bord2}" + self.t["kein_stream"], 1920, 1080, warten=False)

    # --- Kopplung (Image für mehrere Pis) ---
    def koppel_schritt(self, jetzt):
        self.zustand = "koppeln"
        kp = self.kopplung
        if not kp or jetzt > kp["bis"]:
            if jetzt < self.koppel_pause:
                return
            try:
                kp = self.kopplung = self.koppel_start(jetzt)
            except (OSError, ValueError, KeyError) as f:
                self.kopplung, self.koppel_pause = None, jetzt + 30
                self.zustand_text = str(f)[:120]
                self.anzeige.zeigen([self.t["verbinde"] if jetzt - START < 90 else self.t["kein_server"], self.server.basis(), self.zustand_text])
                return
        self.anzeige.zeigen([self.t["code"].format(code=kp["code"][:3] + " " + kp["code"][3:]), self.t["koppeln1"], self.t["koppeln2"],
                             f"{modell()} · {netz()[3] or ''}"], art="einrichtung")
        if jetzt - kp["gefragt"] < 5:
            return
        kp["gefragt"] = jetzt
        nonce = secrets.token_hex(16)
        try:
            code, inhalt, kopf = self.server.offen("/player/koppeln/status", {"kennung": kp["kennung"], "zeit": nonce})
        except OSError as f:
            self.zustand_text = str(f)[:120]
            return
        if code == 404:                    # abgelaufen oder Server neu gestartet: neuer Code
            self.kopplung = None
            return
        if code != 200:
            return
        erwartet = hmac.new(bytes.fromhex(kp["schluessel"]), f"antwort\n{nonce}\n".encode() + inhalt, "sha256").hexdigest()
        if not hmac.compare_digest(erwartet, kopf.get("X-Signatur", "")):
            log("Kopplung: Antwort ohne gültige Signatur")
            return
        d = json.loads(inhalt)
        if not re.fullmatch(r"[0-9a-f]{8}", str(d.get("id", ""))):
            return
        self.k.update(id=d["id"], schluessel=kp["schluessel"], name=str(d.get("name", ""))[:40],
                      hostname=str(d.get("hostname") or self.k.get("hostname") or "sc-player")[:30])
        self.k.pop("kopplung", None)
        konfig_speichern(self.k)
        log(f"Gekoppelt als {d['id']} „{self.k['name']}“")
        if re.fullmatch(r"[a-z0-9-]{1,30}", self.k["hostname"]):
            lauf("hostnamectl", "set-hostname", self.k["hostname"])
        self.server, self.kopplung, self.zustand, self.zustand_text, self.letzte_meldung = Server(self.k), None, "start", "", 0
        self.anzeige.zeigen([self.t["gekoppelt"], self.k["name"]])

    def koppel_start(self, jetzt):
        """DH-Wert schicken, Antwort des Servers verrechnen: Code für den Bildschirm, Schlüssel für später."""
        a = secrets.randbits(320)
        a_pub = pow(2, a, DH_P)
        code, inhalt, _ = self.server.offen("/player/koppeln", {"a": format(a_pub, "x"), "modell": modell(), "version": VERSION,
                                                                 "plattform": "pc" if PC else "pi"})
        if code == 429:
            raise ValueError("zu viele Kopplungsanfragen – später erneut")
        if code != 200:
            raise ValueError(f"Kopplung: HTTP {code}")
        d = json.loads(inhalt)
        b_pub = int(str(d["b"]), 16)
        if not 2 <= b_pub <= DH_P - 2:
            raise ValueError("Kopplung: ungültige Antwort")
        c, schluessel = dh_ableiten(a, b_pub, a_pub, b_pub)
        gueltig = max(60, min(3600, int(d.get("gueltig") or 600)))
        log(f"Kopplung: Code {c} angezeigt")
        return {"kennung": str(d["kennung"])[:64], "code": c, "schluessel": schluessel, "bis": jetzt + gueltig - 15, "gefragt": 0}

    # --- Direktmodus ---
    def direkt_gewuenscht(self, jetzt):
        s = self.soll
        return (s.get("modus") == "direkt" and Browser.verfuegbar() and jetzt >= self.rueckfall_bis and bool(s.get("stream"))
                and (jetzt - self.kontakt < 120 or self.offline.nutzbar()) and s.get("bildschirm") != "aus"
                and (not self.hotspot.aktiv or self.offline.nutzbar())
                and self.erkennen_bis <= jetzt and self.zustand not in ("gesperrt", "unbekannt", "fern_weg") and not re.search(r"Pi 3|Zero 2", modell()))

    def direkt_url(self):
        if self.offline.gewuenscht():               # seit 2.0: über den lokalen Dienst (Offline-Kopie)
            return f"http://127.0.0.1:{OFFLINE_PORT}/"
        return self.server.basis() + "/anzeige/" + hmac.new(bytes.fromhex(self.k["schluessel"]), b"anzeige", "sha256").hexdigest()[:32]

    def direkt_problem(self, grund, jetzt):
        """Drei Probleme in 10 min: eine Stunde lang den Stream zeigen (die Verwaltung zeigt den Grund)."""
        self.direkt_fehler = [t for t in self.direkt_fehler if jetzt - t < 600] + [jetzt]
        log("Direktmodus:", grund)
        self.browser.beenden()
        if len(self.direkt_fehler) >= 3:
            self.rueckfall, self.rueckfall_bis, self.direkt_fehler = grund, jetzt + 3600, []
            log("Direktmodus: Rückfall auf den Stream für 1 h")

    def zeichnet_nicht(self, jetzt):
        """Seit 2.5: Die Seite meldet dem lokalen Dienst, dass sie zeichnet (daten.json mit bild=1, alle 15 s). Fehlt das
        90 s lang, obwohl der Browser seit 2 min läuft, hängt Chromium – im Emulator gesehen: Kaltstart ohne Server, alle
        Prozesse da, Bild weiß. Ohne Server greift „seite_laedt_nicht“ nie, darum diese Prüfung auf dem Gerät. Nur mit
        Offline-Kopie (sonst sieht der lokale Dienst die Seite nicht), nur wenn die Seite das Lebenszeichen kennt (Kopie ab
        0.90.1 oder schon einmal gesehen) und nur mit angeschlossenem Bildschirm (ohne zeichnet Chromium nie)."""
        o = self.offline
        if self.browser.url != f"http://127.0.0.1:{OFFLINE_PORT}/" or jetzt - self.browser.gestartet < 120:
            return False
        if not (o.bild_zeit or version_ab(o.version, (0, 90, 1))):
            return False
        if ausgaenge() and not hdmi()[0]:
            return False
        return jetzt - max(o.bild_zeit, self.browser.gestartet) > 90

    def direkt_schritt(self, jetzt):
        if self.anzeige.laeuft():                   # mpv gibt den Bildschirm frei (nur einer kann ihn belegen)
            self.anzeige.beenden()
        if self.browser.laeuft() and self.browser.url != self.direkt_url():
            self.browser.beenden()                  # Offline-Kopie ein- oder ausgeschaltet: andere Adresse
        if not self.browser.laeuft():
            if self.browser.gestartet:              # lief und ist beendet: abgestürzt
                self.direkt_problem("abgestuerzt", jetzt)
                return
            self.zustand, self.zustand_text = "direkt_start", ""
            if not self.browser.starten(self.direkt_url(), self.anzeige.optionen, self.k.get("sprache")):
                self.direkt_problem("startet_nicht", jetzt)
            return
        abruf = self.soll.get("direkt_abruf")
        if jetzt - self.browser.gestartet > 90 and jetzt - self.kontakt < 30 and (abruf is None or abruf > 90):
            self.direkt_problem("seite_laedt_nicht", jetzt)   # der Server sieht keine Abrufe der Seite
            return
        if self.zeichnet_nicht(jetzt):
            self.direkt_problem("seite_zeichnet_nicht", jetzt)
            return
        self.zustand, self.zustand_text = "direkt", ""

    def laufen(self):
        opt = dict(STANDARD_ANZEIGE, **(self.k.get("anzeige") or {}))
        if bootbild_laeuft():   # seit 2.9: das Bootbild bleibt, bis mpv (erster Schritt) oder cage (Direktmodus) übernimmt
            self.anzeige.optionen = opt
        else:
            self.anzeige.starten(opt)
        self.anzeige.zeigen([self.t["start"], self.k.get("name", "")])
        self.einrichten()
        try:
            self.offline.starten()
            if self.offline.bereit() and not self.soll:   # Kaltstart: bis zur ersten Antwort gilt der zuletzt gemerkte Stand
                self.soll = self.offline.soll_laden()
                self.modus_alt = self.soll.get("modus")
        except Exception as f:              # die Offline-Kopie darf den Start nie verhindern
            log("Offline-Kopie:", repr(f)[:200])
        gesund_seit = time.time()
        while True:
            try:
                self.schritt()
            except Exception as f:          # nie stehen bleiben – nächster Versuch in 3 s
                log("Fehler:", repr(f)[:300])
            try:                            # Lebenszeichen für die Frist des Bootbilds (bootfrist.sh)
                open(LAUF + "/agent-lebt", "w").close()
            except OSError:
                pass
            if gesund_seit and time.time() - gesund_seit > 120:
                try:
                    open(LAUF + "/fehlstarts", "w").write("0")
                except OSError:
                    pass
                gesund_seit = None
            time.sleep(3)
