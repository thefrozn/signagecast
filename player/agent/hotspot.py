# SignageCast Player – Hotspot mit Einrichtungsseite, wenn kein Netz da ist.
import re, threading, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .basis import HOTSPOT_IP, konfig_speichern, lauf, lesen, log, wlan_einschalten, wlan_suchen

class Hotspot:
    def __init__(self, player):
        self.p, self.aktiv, self.server, self.netze, self.fehler = player, False, None, [], ""

    def ssid(self):
        name = re.sub(r"[^A-Za-z0-9-]", "", self.p.k.get("name", "")).strip("-")[:16]
        return "SignageCast-" + (name or (self.p.k.get("id") or lesen("/etc/machine-id") or "player")[:6])

    def starten(self):
        if self.aktiv:
            return
        wlan_einschalten()
        self.netze = wlan_suchen()
        pw = self.p.k.get("hotspot_pw") or "signagecast"
        lauf("nmcli", "connection", "delete", "sc-hotspot")
        code, aus = lauf("nmcli", "connection", "add", "save", "no", "type", "wifi", "ifname", "wlan0", "con-name", "sc-hotspot",
                         "autoconnect", "no", "ssid", self.ssid(), "802-11-wireless.mode", "ap", "802-11-wireless.band", "bg",
                         "ipv4.method", "shared", "ipv4.addresses", HOTSPOT_IP + "/24", "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", pw)
        if code == 0:
            code, aus = lauf("nmcli", "connection", "up", "sc-hotspot", zeit=40)
        if code != 0:
            log("Hotspot startet nicht:", aus[-300:])
            return
        self.aktiv = True
        log("Hotspot an:", self.ssid())
        if not self.server:
            try:
                self.server = ThreadingHTTPServer((HOTSPOT_IP, 80), self.bearbeiter())
                threading.Thread(target=self.server.serve_forever, daemon=True).start()
            except OSError as f:
                log("Einrichtungsseite:", f)
        self.anzeigen()

    def anzeigen(self):
        if self.p.browser.laeuft():         # Offline-Kopie läuft: die Seite bleibt stehen, der Hotspot wartet im Hintergrund
            return
        t, pw = self.p.t, self.p.k.get("hotspot_pw") or "signagecast"
        zeilen = [t["wlan_titel"], t["wlan1"], t["wlan1b"].format(ssid=self.ssid(), pw=pw), t["wlan2"], t["wlan3"]]
        if self.fehler:
            zeilen.append(self.fehler)
        self.p.anzeige.zeigen(zeilen, f"WIFI:T:WPA;S:{self.ssid()};P:{pw};;")

    def stoppen(self):
        if self.aktiv:
            lauf("nmcli", "connection", "down", "sc-hotspot", zeit=20)
            lauf("nmcli", "connection", "delete", "sc-hotspot")
            self.aktiv = False
            if self.server:                 # Einrichtungsseite nur, solange der Hotspot läuft – nie im Heimnetz
                self.server.shutdown()
                self.server.server_close()
                self.server = None
            log("Hotspot aus")

    def gaeste(self):
        return bool(lauf("iw", "dev", "wlan0", "station", "dump")[1].strip())

    def bearbeiter(self):
        hs = self

        class B(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def senden(self, html):
                roh = html.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(roh)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(roh)

            def do_GET(self):         # jede Adresse: Einrichtungsseite (Handys öffnen sie so als „Anmeldung im WLAN“)
                self.senden(hs.seite())

            def do_POST(self):
                n = min(int(self.headers.get("Content-Length") or 0), 4096)
                f = urllib.parse.parse_qs(self.rfile.read(n).decode(errors="replace"))
                if (f.get("aktion") or [""])[0] == "fernwartung":      # seit 1.3: am Pi selbst erlauben oder verbieten
                    hs.p.k["fernwartung"] = (f.get("fernwartung") or [""])[0] == "1"
                    konfig_speichern(hs.p.k)
                    log("Fernwartung", "erlaubt" if hs.p.k["fernwartung"] else "verboten", "(Einrichtungsseite)")
                    return self.senden(hs.seite(hinweis=hs.p.t["fw_gespeichert"]))
                ssid = (f.get("ssid_frei") or [""])[0].strip() or (f.get("ssid") or [""])[0].strip()
                pw = (f.get("passwort") or [""])[0]
                if not ssid or not 8 <= len(pw) <= 63:
                    return self.senden(hs.seite("SSID / Passwort (8–63 Zeichen)"))
                self.senden(hs.seite(fertig=True))
                threading.Thread(target=hs.p.wlan_neu, args=(ssid, pw), daemon=True).start()
        return B

    def seite(self, fehler="", fertig=False, hinweis=""):
        import html
        t = self.p.t
        if fertig:
            inhalt = f"<p>{html.escape(t['fertig'])}</p>"
        else:
            opt = "".join(f"<option>{html.escape(s)}</option>" for s in self.netze)
            inhalt = (f"<form method=post><label>{html.escape(t['netz'])}<select name=ssid>{opt}<option value=''>{html.escape(t['anderes'])}"
                      f"</option></select></label><label>{html.escape(t['name'])}<input name=ssid_frei autocapitalize=off></label>"
                      f"<label>{html.escape(t['passwort'])}<input name=passwort type=password minlength=8 maxlength=63 required></label>"
                      f"<button>{html.escape(t['speichern'])}</button></form>" + (f"<p class=f>{html.escape(fehler)}</p>" if fehler else ""))
            an = " checked" if self.p.k.get("fernwartung") else ""
            inhalt += (f"<h2>{html.escape(t['fw_titel'])}</h2><form method=post><input type=hidden name=aktion value=fernwartung>"
                       f"<p>{html.escape(t['fw_text'])}</p><label class=k><input type=checkbox name=fernwartung value=1{an}> "
                       f"{html.escape(t['fw_erlauben'])}</label><button>{html.escape(t['fw_speichern'])}</button></form>"
                       + (f"<p>{html.escape(hinweis)}</p>" if hinweis else ""))
        return (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                f"<title>{html.escape(t['seite_titel'])}</title><style>body{{font:17px system-ui,sans-serif;max-width:28em;margin:2em auto;"
                f"padding:0 16px;background:#111;color:#eee}}label{{display:block;margin:1em 0}}select,input,button{{display:block;width:100%;"
                f"font:inherit;padding:.6em;margin-top:.3em;box-sizing:border-box}}button{{background:#2f7d4f;color:#fff;border:0;border-radius:6px}}"
                f".f{{color:#f88}}h2{{margin-top:2em;font-size:1.2em}}label.k input{{display:inline;width:auto;margin-right:.5em}}</style><h1>{html.escape(t['seite_titel'])}</h1><p>{html.escape(self.p.k.get('name', ''))}</p>{inhalt}")


# ---------- Player ----------
# ---------- Offline-Kopie (seit 2.0 / SignageCast 0.51) ----------
# Direktmodus ohne Server: Der Player hält auf einer eigenen Partition („SCCACHE“, ext4 – nur Images ab 0.51) die TV-Seite
# mit allen Dateien seines Kanals und den letzten Datenstand. Chromium zeigt immer http://127.0.0.1:8891/ – ein kleiner
# Dienst in diesem Agenten liefert Dateien aus der Kopie, holt Daten vom Server und nimmt bei einem Ausfall den letzten
# Stand (mit „offline“: die Seite zeigt dann eigene Medien oder ein lokales Bild statt der Livestreams). Ist der Server
# zurück, kommt die nächste Abfrage (alle 15 s) wieder von ihm – ohne Neustart. Durchsagen und Notfallbild gibt es
# offline nicht. Dateien kommen über den Anzeige-Zugang dieses Geräts; die Liste ist signiert, jede Datei wird gegen
# ihre SHA-256 geprüft.
