# SignageCast – Datendienst: Pult-/Webhook-Port (8890) – Pult, Webhook, MCP im Heimnetz, Kopplung, Direktmodus,
# Player-Schnittstelle.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import json, os, re, secrets, subprocess, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler
from ha import HAFehler
import durchsage as DS
import fernwartung as FW
import mcp as MCP
import meldung as M
import player as PL


# ---------- Meldung per Webhook (seit 0.16) ----------
WEBHOOK_PORT = int(os.environ.get("SC_WEBHOOK_PORT", "8890"))
webhook_versuche = {}                             # IP -> [Zeitpunkte] (höchstens 20 Anfragen je Minute)
tv_koppel_versuche = {}                           # seit 0.70: IP -> [Zeitpunkte] der Kopplungsseite (Nachfragen alle 3 s)
KOPPEL_SEITEN = {"/samsung": "samsung", "/tv": "tv"}   # seit 0.70: Kopplungsseite für Fernseher-Browser


def pult_zugang(handler):
    """Angemeldeter Pult-Zugang aus dem Sitzungs-Cookie (oder None)."""
    for teil in (handler.headers.get("Cookie") or "").split(";"):
        k, _, v = teil.strip().partition("=")
        if k == "sc_pult" and v in pult_sitzungen and pult_sitzungen[v]["bis"] > time.time():
            return next((z for z in einst()["pult"]["zugaenge"] if z["id"] == pult_sitzungen[v]["zugang"]), None)
    return None


def pult_fernseher(z):
    return [t for t in einst()["fernseher"] if not z["fernseher"] or t["id"] in z["fernseher"]]


class WebhookBearbeiter(BaseHTTPRequestHandler):
    """Nur /meldung, nur mit Schlüssel (Authorization: Bearer … oder ?token=…). Alles andere: 404."""
    def log_message(self, *a):
        pass

    def antwort(self, code, obj):
        roh = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(roh)))
        self.end_headers(); self.wfile.write(roh)

    def datei(self, pfad, art):
        roh = open(pfad, "rb").read()
        self.send_response(200); self.send_header("Content-Type", art); self.send_header("Content-Length", str(len(roh)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(roh)

    def bearbeiten(self, daten):
        import hmac
        u = urllib.parse.urlparse(self.path)
        jetzt, ip = time.time(), self.client_address[0]
        liste = [t for t in webhook_versuche.get(ip, []) if jetzt - t < 60]
        webhook_versuche[ip] = (liste + [jetzt])[-200:]
        # 20 Anfragen je Minute und Adresse (gegen Raten von Passwort/Schlüssel); angemeldete Pult-Sitzungen fragen
        # regelmäßig nach (Liste, Notfall, Stand) und teilen sich evtl. eine Adresse – für sie 120 (seit 0.38)
        grenze = 120 if u.path.startswith("/pult/") and u.path != "/pult/anmelden" and pult_zugang(self) else 20
        if len(liste) >= grenze:
            return self.antwort(429, {"ok": False, "fehler": "zu viele Anfragen"})
        # Leistungstest auf dem Abspielgerät (seit 0.18): http wie der Stream – aus der https-Verwaltung blockiert der Browser
        if u.path == "/test" and self.command == "GET":
            return self.datei(os.path.join(WWW, "leistungstest.html"), "text/html; charset=utf-8")
        if u.path == "/test/hls.js" and self.command == "GET":
            return self.datei(os.path.join(WWW, "hls", "hls.light.min.js"), "application/javascript")
        if u.path == "/test/info" and self.command == "GET":
            return self.antwort(200, {"ok": True, "port": HLS_PORT, "sprache": einst()["sprache"] or "en",
                                      "fernseher": [{"id": t["id"], "name": t["name"], "bitrate_mbit": t["bitrate_mbit"],
                                                     "codec": codec_fuer(t), "aufloesung": t["aufloesung"]} for t in einst()["fernseher"]]})
        if u.path == "/test/ergebnis" and self.command == "POST":
            erg = {k: daten.get(k) for k in ("tv", "mbit", "segment_s", "segment_max_s", "dekodiert", "verloren", "stocken", "dauer_s")
                   if isinstance(daten.get(k), (int, float, str)) and len(str(daten.get(k))) < 40}
            erg.update(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), geraet=str(self.headers.get("User-Agent", ""))[:160], ip=ip)
            zustand["leistung_geraete"] = ([erg] + zustand.get("leistung_geraete", []))[:5]
            return self.antwort(200, {"ok": True})
        if u.path.startswith("/pult"):
            return self.pult(u.path, daten)
        if u.path not in ("/meldung", "/alarm"):
            return self.antwort(404, {"ok": False})
        wh = einst()["webhook"]
        q = urllib.parse.parse_qs(u.query)
        gegeben = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip() or (q.get("token") or [""])[0]
        if not wh["aktiv"] or not wh["token"] or not hmac.compare_digest(gegeben.encode(), wh["token"].encode()):
            time.sleep(1)
            return self.antwort(403, {"ok": False})
        if u.path == "/alarm":                    # Notfall-Vollbild (seit 0.21): {"text": …} auslösen, {"aus": true} beenden
            if daten.get("aus") or (q.get("aus") or [""])[0] in ("1", "true"):
                alarm_beenden("Webhook", "webhook")
                return self.antwort(200, {"ok": True, "beendet": True})
            if self.command != "POST":
                return self.antwort(405, {"ok": False})
            tv = str(daten.get("tv", (q.get("tv") or [""])[0]))[:12]
            try:
                text = daten.get("text") or (q.get("text") or [""])[0] or (einst()["alarm"]["vorlagen"] or [""])[0]
                a = alarm_ausloesen(text, [tv] if tv else [], "Webhook", "webhook")
            except M.Meldung:
                return self.antwort(400, {"ok": False, "fehler": "text fehlt"})
            return self.antwort(200, {"ok": True, "id": a["id"]})
        text = str(daten.get("text", (q.get("text") or [""])[0]))[:300].strip()
        if not text:
            zustand["meldung_extern"] = None
            return self.antwort(200, {"ok": True, "geloescht": True})
        try:
            dauer = max(5, min(86400, int(daten.get("dauer", (q.get("dauer") or ["60"])[0]))))
        except (TypeError, ValueError):
            dauer = 60
        stil = daten.get("stil", (q.get("stil") or ["info"])[0])
        zustand["meldung_extern"] = {"text": text, "bis": time.time() + dauer, "stil": stil if stil in ("info", "warnung") else "info",
                                     "tv": str(daten.get("tv", (q.get("tv") or [""])[0]))[:12] or None}
        return self.antwort(200, {"ok": True, "bis": int(zustand["meldung_extern"]["bis"])})

    def pult(self, pfad, daten):
        """Durchsage-Pult: nur Meldungen senden/beenden – keine Einstellungen."""
        if pfad == "/pult" and self.command == "GET":
            return self.datei(os.path.join(WWW, "pult.html"), "text/html; charset=utf-8")
        if self.command == "POST" and self.headers.get("X-Pult") != "1":     # gegen fremde Formulare (CSRF)
            return self.antwort(403, {"ok": False})
        if pfad == "/pult/anmelden" and self.command == "POST":
            pw = str(daten.get("passwort", ""))
            z = next((z for z in einst()["pult"]["zugaenge"] if z["passwort"] and DS.passwort_ok(pw, z["passwort"])), None)
            if not z:
                time.sleep(1)
                return self.antwort(403, {"ok": False, "fehler": "falsches Passwort"})
            token = secrets.token_urlsafe(24)
            pult_sitzungen[token] = {"zugang": z["id"], "bis": time.time() + 12 * 3600}
            roh = json.dumps({"ok": True}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Set-Cookie", f"sc_pult={token}; HttpOnly; SameSite=Strict; Path=/pult; Max-Age=43200")
            self.send_header("Content-Length", str(len(roh))); self.end_headers(); self.wfile.write(roh)
            return
        z = pult_zugang(self)
        if not z:
            return self.antwort(401, {"ok": False})
        p = einst()["pult"]
        if pfad == "/pult/info":
            return self.antwort(200, {"ok": True, "zugang": z["name"], "sprache": einst()["sprache"] or "de",
                                      "fernseher": [{"id": t["id"], "name": t["name"], "schalten": bool(t["ha_schalten"])}
                                                    for t in pult_fernseher(z)],
                                      "rechte": {k: bool(z.get(k)) for k in ("meldung", "layout", "schalten")},
                                      "layouts": [{"id": l["id"], "name": l["name"]} for l in einst()["layouts"]] if z.get("layout") else [],
                                      "vorlagen": p["vorlagen"], "vorlesen": p["vorlesen"] and DS.bereit(p["stimme"]),
                                      "gong": p["gong"], "dauer_s": p["dauer_s"],
                                      "alarm": z.get("alarm", False), "alarm_vorlagen": einst()["alarm"]["vorlagen"] if z.get("alarm") else []})
        erlaubt = {t["id"] for t in pult_fernseher(z)}
        if pfad == "/pult/liste":
            return self.antwort(200, {"ok": True, "liste": [{k: x[k] for k in ("id", "text", "zeit", "von")} | {
                "tvs": [t["name"] for t in einst()["fernseher"] if t["id"] in x["tvs"]], "laeuft": x["bis"] > time.time()}
                for x in (durchsagen_aktiv(), durchsagen)[1] if set(x["tvs"]) & erlaubt]})
        if pfad == "/pult/senden" and self.command == "POST":
            tvs = [x for x in (daten.get("fernseher") or []) if x in erlaubt]
            try:
                dauer = max(10, min(3600, int(daten.get("dauer_s") or p["dauer_s"])))
                did = durchsage_senden(daten.get("text", ""), tvs, bool(daten.get("vorlesen")) and p["vorlesen"],
                                       bool(daten.get("gong", p["gong"])), dauer, z["name"])
                PROTOKOLL.eintragen(z["name"], "pult", "durchsage", ", ".join(t["name"] for t in pult_fernseher(z) if t["id"] in tvs),
                                    dinge=["kanal:" + x for x in (tvs or erlaubt)])
            except (ValueError, RuntimeError, subprocess.TimeoutExpired) as f:
                return self.antwort(200, {"ok": False, "fehler": str(f)[:200], "code": getattr(f, "code", "")})
            return self.antwort(200, {"ok": True, "id": did})
        if pfad == "/pult/beenden" and self.command == "POST":
            for x in durchsagen:
                if x["id"] == daten.get("id") and set(x["tvs"]) & erlaubt:
                    x["bis"] = 0
            ds_melden()
            return self.antwort(200, {"ok": True})
        if pfad == "/pult/alarm":                 # Notfall-Vollbild (seit 0.21): nur Zugänge mit dem Recht „alarm“
            if not z.get("alarm"):
                return self.antwort(403, {"ok": False})
            if self.command == "POST":
                if daten.get("aus"):
                    alarm_beenden(z["name"])
                else:
                    try:
                        alarm_ausloesen(daten.get("text", ""), [x for x in (daten.get("fernseher") or []) if x in erlaubt] or
                                        ([] if not z["fernseher"] else sorted(erlaubt)), z["name"])
                    except M.Meldung as f:
                        return self.antwort(200, {"ok": False, "fehler": str(f), "code": f.code})
            a = alarm["jetzt"]
            return self.antwort(200, {"ok": True, "aktiv": bool(a), **({"text": a["text"], "zeit": a["zeit"], "von": a["von"]} if a else {})})
        if pfad == "/pult/stand":                 # seit 0.38: was das Pult je Fernseher eingestellt hat, Zustand aus HA
            jetzt, mp = time.time(), zustand.get("meldung_pult")
            return self.antwort(200, {"ok": True, "fernseher": [{
                "id": t["id"], "layout": ({"name": layout_fuer(t)["name"], "bis": int(v["bis"]), "von": v["von"]}
                                          if (v := layout_vorrang.get(t["id"])) and v["bis"] > jetzt else None),
                "meldung": {"text": mp["text"], "bis": int(mp["bis"])} if mp and mp["bis"] > jetzt and t["id"] in mp["tvs"] else None,
                "zustand": ((schalten_stand.get(t["id"]) or {}).get("ha") or {}).get("zustand")} for t in pult_fernseher(z)]})
        if pfad == "/pult/meldung" and self.command == "POST":
            if not z.get("meldung"):
                return self.antwort(403, {"ok": False, "code": "p_recht"})
            tvs = [x for x in (daten.get("fernseher") or []) if x in erlaubt]
            if daten.get("aus"):
                meldung_beenden(tvs or erlaubt)
                PROTOKOLL.eintragen(z["name"], "pult", "meldung_aus", tv_namen(tvs or erlaubt), dinge=["kanal:" + x for x in (tvs or erlaubt)])
                return self.antwort(200, {"ok": True})
            try:
                meldung_setzen(tvs, daten.get("text", ""), daten.get("dauer_s"), daten.get("stil"), z["name"])
            except (M.Meldung, ValueError) as f:
                return self.antwort(200, {"ok": False, "code": getattr(f, "code", "d_text_tv")})
            PROTOKOLL.eintragen(z["name"], "pult", "meldung", tv_namen(tvs), dinge=["kanal:" + x for x in (tvs or erlaubt)])
            return self.antwort(200, {"ok": True})
        if pfad == "/pult/layout" and self.command == "POST":
            if not z.get("layout"):
                return self.antwort(403, {"ok": False, "code": "p_recht"})
            tvs = [x for x in (daten.get("fernseher") or []) if x in erlaubt]
            if daten.get("aus"):
                vorrang_beenden(tvs or erlaubt)
                PROTOKOLL.eintragen(z["name"], "pult", "layout_aus", tv_namen(tvs or erlaubt), dinge=["kanal:" + x for x in (tvs or erlaubt)])
                return self.antwort(200, {"ok": True})
            try:
                l, minuten = vorrang_setzen(tvs, daten.get("layout"), daten.get("minuten"), z["name"])
            except (M.Meldung, ValueError) as f:
                return self.antwort(200, {"ok": False, "code": getattr(f, "code", "d_text_tv")})
            PROTOKOLL.eintragen(z["name"], "pult", "layout", f"{l['name']} → {tv_namen(tvs)} ({minuten} min)",
                                dinge=["kanal:" + x for x in (tvs or erlaubt)] + ["layout:" + l["id"]])
            return self.antwort(200, {"ok": True})
        if pfad == "/pult/schalten" and self.command == "POST":
            if not z.get("schalten"):
                return self.antwort(403, {"ok": False, "code": "p_recht"})
            t = next((t for t in pult_fernseher(z) if t["id"] == daten.get("tv")), None)
            if not t or not t["ha_schalten"]:
                return self.antwort(200, {"ok": False, "code": "p_kein_schalten"})
            try:
                tv_schalten(t, bool(daten.get("an")))
            except (HAFehler, M.Meldung) as f:
                return self.antwort(200, {"ok": False, "fehler": str(f)[:200], "code": getattr(f, "code", "")})
            threading.Timer(8, zustand_abfragen).start()
            PROTOKOLL.eintragen(z["name"], "pult", "schalten", f"{t['name']} – {'an' if daten.get('an') else 'aus'}", dinge=["kanal:" + t["id"]])
            return self.antwort(200, {"ok": True})
        if pfad == "/pult/abmelden" and self.command == "POST":
            for k in [k for k, v in pult_sitzungen.items() if v["zugang"] == z["id"] and k in (self.headers.get("Cookie") or "")]:
                pult_sitzungen.pop(k, None)
            return self.antwort(200, {"ok": True})
        return self.antwort(404, {"ok": False})

    def do_GET(self):
        if urllib.parse.urlparse(self.path).path in KOPPEL_SEITEN:
            return self.koppelseite(KOPPEL_SEITEN[urllib.parse.urlparse(self.path).path])
        if self.anzeige():
            return
        if urllib.parse.urlparse(self.path).path == "/mcp":
            # MCP über HTTP: kein Ereignis-Strom (SSE) vom Server – laut Spezifikation dann 405
            return self.antwort(405 if KI.vorhanden() else 404, {"ok": False})
        self.bearbeiten({})

    def do_DELETE(self):
        return self.antwort(405 if urllib.parse.urlparse(self.path).path == "/mcp" and KI.vorhanden() else 404, {"ok": False})

    def mcp(self, pfad, n):
        """MCP im Heimnetz (seit 0.40): nur für verbundene Computer (Einstellungen → KI-Assistenten).
        POST /mcp mit Authorization: Bearer <Schlüssel>; POST /mcp/koppeln tauscht den Einmal-Code der Claude-Desktop-Datei."""
        ip = self.client_address[0]
        if not KI.vorhanden():
            return self.antwort(404, {"ok": False})
        if self.headers.get("Origin"):           # Webseiten im Browser haben hier nichts zu suchen (DNS-Rebinding, CSRF)
            return self.antwort(403, {"ok": False})
        if ki_gesperrt(ip):
            return self.antwort(429, {"ok": False, "fehler": "zu viele Fehlversuche"})
        if pfad == "/mcp/koppeln":
            if n > 4096:
                return self.antwort(413, {"ok": False})
            try:
                d = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                d = {}
            x, schluessel = KI.einloesen(str(d.get("code", "")) if isinstance(d, dict) else "", ip)
            if not x:
                ki_fehlversuch(ip)
                return self.antwort(403, {"ok": False})
            KI_DATEIEN.pop(x["id"], None)             # eingelöst – die Datei ist wertlos
            PROTOKOLL.eintragen(x["name"], "system", "ki_gekoppelt", ip)
            return self.antwort(200, {"ok": True, "schluessel": schluessel})
        x = KI.pruefen((self.headers.get("Authorization") or "").removeprefix("Bearer ").strip(), ip)
        if not x:
            ki_fehlversuch(ip)
            roh = json.dumps({"ok": False, "fehler": "unbekannter Computer"}).encode()
            self.send_response(401); self.send_header("Content-Type", "application/json")
            self.send_header("WWW-Authenticate", 'Bearer realm="SignageCast"'); self.send_header("Content-Length", str(len(roh)))
            self.end_headers(); self.wfile.write(roh)
            return
        if n > MCP_MAX:
            return self.antwort(413, {"ok": False})
        try:
            m = json.loads(self.rfile.read(n) or b"null")
        except ValueError:
            return self.antwort(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "kein JSON"}})
        a = MCP.verarbeiten(m, "MCP " + x["name"], x["recht"] == "lesen")
        if a is None:                            # nur Benachrichtigungen/Antworten
            self.send_response(202); self.send_header("Content-Length", "0"); self.end_headers()
            return
        return self.antwort(200, a)

    # --- Fernseher-Browser koppeln (seit 0.70): /samsung bzw. /tv zeigt einen Code, die Verwaltung nimmt das Gerät an ---
    def koppelseite(self, seite):
        """Schon gekoppelt (gültiges Anzeige-Cookie) → weiter zur Anzeige; sonst die Seite mit dem Code."""
        c = re.search(r"(?:^|;\s*)sc_anzeige=([0-9a-f]{32})", self.headers.get("Cookie") or "")
        if c and PL.geraet_fuer_anzeige(c.group(1)):
            self.send_response(302); self.send_header("Location", "/anzeige/" + c.group(1))
            self.send_header("Set-Cookie", f"sc_koppel={seite}; SameSite=Strict; Path=/; Max-Age=31536000")
            self.send_header("Content-Length", "0"); self.end_headers()
            return
        return self.datei(os.path.join(WWW, "koppeln.html"), "text/html; charset=utf-8")

    def tv_koppeln(self, pfad, roh):
        """POST /tv/koppeln → Code anfragen; POST /tv/koppeln/status {kennung} → warten, abgelaufen oder Pfad der Anzeige."""
        jetzt, ip = time.time(), self.client_address[0]
        liste = [t for t in tv_koppel_versuche.get(ip, []) if jetzt - t < 60]
        tv_koppel_versuche[ip] = (liste + [jetzt])[-100:]
        if len(liste) >= 40:
            return self.antwort(429, {"ok": False})
        try:
            d = json.loads(roh or b"{}")
            d = d if isinstance(d, dict) else {}
        except ValueError:
            d = {}
        if pfad == "/tv/koppeln":
            try:
                return self.antwort(200, dict(PL.browser_anfrage(self.headers.get("User-Agent", ""), ip, "samsung" if d.get("seite") == "samsung" else "tv"),
                                              sprache=einst()["sprache"] or "en"))
            except M.Meldung as f:
                return self.antwort(429, {"ok": False, "code": f.code})
        code, antwort = PL.browser_status(str(d.get("kennung", ""))[:64])
        roh_a = json.dumps(antwort).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(roh_a)))
        if code == 200:                           # merkt sich die Seite: nach Löschen des Geräts zeigt die Anzeige wieder den Code
            self.send_header("Set-Cookie", f"sc_koppel={'samsung' if d.get('seite') == 'samsung' else 'tv'}; SameSite=Strict; Path=/; Max-Age=31536000")
        self.end_headers(); self.wfile.write(roh_a)

    # --- Direktmodus (seit 0.24): der Pi zeigt die TV-Seite selbst ---
    def anzeige(self):
        """/anzeige/<Schlüssel> setzt ein Cookie und leitet auf die TV-Seite; danach reicht der Zugang alle Abrufe der Seite
        an den Datendienst weiter – nur für den Fernseher dieses Pi, ohne Verwaltungs-API. True = beantwortet."""
        u = urllib.parse.urlparse(self.path)
        m = re.fullmatch(r"/anzeige/([0-9a-f]{32})", u.path)
        if m:
            g = PL.geraet_fuer_anzeige(m.group(1))
            if not g:
                time.sleep(1)
                self.antwort(403, {"ok": False})
                return True
            self.send_response(302); self.send_header("Location", "/?tv=" + urllib.parse.quote(g["tv"] or "-"))
            self.send_header("Set-Cookie", f"sc_anzeige={m.group(1)}; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000")
            self.send_header("Content-Length", "0"); self.end_headers()
            return True
        c = re.search(r"(?:^|;\s*)sc_anzeige=([0-9a-f]{32})", self.headers.get("Cookie") or "")
        if not c or u.path.startswith(("/test", "/pult", "/meldung", "/alarm", "/player/")):
            return False
        g = PL.geraet_fuer_anzeige(c.group(1))
        t = next((t for t in einst()["fernseher"] if t["id"] == g["tv"]), None) if g else None
        if not t:
            time.sleep(0 if g else 1)
            self.antwort(403 if not g else 404, {"ok": False})
            return True
        m = re.fullmatch(r"/hlscam/(cam_[a-z0-9_]{2,16})/([A-Za-z0-9_.\-]{1,80})", u.path)
        if m:                                     # Kamera-Stream: nur Kameras aus der letzten daten.json dieses Fernsehers
            if m.group(1) not in PL.kameras_erlaubt.get(t["id"], set()):
                self.antwort(404, {"ok": False})
                return True
            self.weiterleiten(HLS_PORT, f"/{m.group(1)}/{m.group(2)}" + ("?" + u.query if u.query else ""))
            return True
        m = re.fullmatch(r"/radio/([a-z][a-z0-9]{0,11})/.*", u.path)
        if (m and m.group(1) != t["id"]) or not PL.anzeige_pfad_ok(u.path):
            self.antwort(404, {"ok": False})
            return True
        q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if k not in ("tv", "entwurf")]
        if u.path in ("/", "/index.html", "/daten.json", "/durchsage.json") or "tv=" in u.query:
            q.append(("tv", t["id"]))             # immer der eigene Fernseher, egal was die Seite fragt
        ziel = u.path + ("?" + urllib.parse.urlencode(q) if q else "")
        if u.path == "/daten.json":
            PL.direkt_abruf[g["id"]] = time.time()
            PL.browser_ip(g, self.client_address[0])
            self.weiterleiten(int(os.environ.get("SC_PORT", "8080")), ziel, kameras=t["id"], fernwartung=bool(FW.zustand(g["id"])))
        else:
            self.weiterleiten(int(os.environ.get("SC_PORT", "8080")), ziel)
        return True

    def weiterleiten(self, port, ziel, kameras=None, fernwartung=False):
        """GET an 127.0.0.1:<port> durchreichen (mit Range, als Datenstrom – auch Radio und MJPEG)."""
        import http.client
        kopf = {k: self.headers[k] for k in ("Range", "If-None-Match", "If-Modified-Since", "User-Agent") if self.headers.get(k)}
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
            c.request("GET", ziel, headers=kopf)
            r = c.getresponse()
        except OSError:
            return self.antwort(502, {"ok": False})
        try:
            if kameras is not None:               # Kamera-Adressen (nur im Container lesbar) auf diesen Zugang umschreiben
                roh = r.read().replace(f"http://127.0.0.1:{HLS_PORT}/cam_".encode(), b"/hlscam/cam_")
                PL.kameras_erlaubt[kameras] = set(x.decode() for x in re.findall(rb"/hlscam/(cam_[a-z0-9_]{2,16})/", roh))
                if fernwartung and roh.rstrip().endswith(b"}"):   # nur auf diesem Pi: Hinweis „Fernwartung aktiv“ (seit 0.33)
                    roh = roh.rstrip()[:-1] + b', "fernwartung": true}'
                self.send_response(r.status); self.send_header("Content-Type", r.getheader("Content-Type") or "application/json")
                self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(roh)))
                self.end_headers(); self.wfile.write(roh)
                return
            self.send_response(r.status)
            for k in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges", "Cache-Control", "Last-Modified", "ETag"):
                if r.getheader(k):
                    self.send_header(k, r.getheader(k))
            ort = r.getheader("Location") or ""
            if ort.startswith("/") and r.status in (301, 302, 303, 307, 308):   # z. B. MediaMTX: „cookieCheck“-Umleitung
                self.send_header("Location", ("/hlscam" if port == HLS_PORT else "") + ort)
            self.end_headers()
            while True:
                teil = r.read1(65536) if hasattr(r, "read1") else r.read(65536)
                if not teil:
                    break
                self.wfile.write(teil)
        except OSError:
            pass
        finally:
            c.close()

    def koppeln(self, pfad, roh):
        """Pi ohne Schlüssel (Image für mehrere Pis, seit 0.25): DH-Wert austauschen, dann nachfragen, ob sein Code
        in der Verwaltung eingegeben wurde. Die Antwort „gekoppelt“ ist mit dem ausgehandelten Schlüssel signiert."""
        try:
            d = json.loads(roh or b"{}")
            d = d if isinstance(d, dict) else {}
        except ValueError:
            d = {}
        g = None
        if pfad == "/player/koppeln":
            try:
                code, antwort = 200, PL.koppel_anfrage(d, self.client_address[0])
            except M.Meldung as f:
                code, antwort = (429 if f.code == "pi_koppel_voll" else 400), {"ok": False, "code": f.code}
        elif pfad == "/player/koppeln/status":
            code, antwort, g = PL.koppel_status(str(d.get("kennung", ""))[:64])
        else:
            return self.antwort(404, {"ok": False})
        roh_a = json.dumps(antwort).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(roh_a)))
        self.send_header("X-Server-Zeit", str(int(time.time())))
        if g:
            self.send_header("X-Signatur", PL.signatur(g, str(d.get("zeit", ""))[:64], roh_a))
        self.end_headers(); self.wfile.write(roh_a)

    def player(self, pfad, roh):
        """Raspberry-Pi-Player (seit 0.23): signierte Meldungen, Bildschirmfotos, Protokolle, Agent-Update."""
        if pfad.startswith("/player/koppeln"):
            return self.koppeln(pfad, roh)
        g, code, zeit = PL.pruefen(self.headers, pfad, roh)
        if not g:
            if code in (403, 404):
                time.sleep(1)
            roh_a = json.dumps({"ok": False}).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json")
            self.send_header("X-Server-Zeit", str(int(time.time()))); self.send_header("Content-Length", str(len(roh_a)))
            self.end_headers(); self.wfile.write(roh_a)
            return
        if pfad == "/player/melden":
            try:
                bericht = json.loads(roh or b"{}")
            except ValueError:
                bericht = {}
            antwort = json.dumps(player_antwort(g, bericht, self.client_address[0])).encode()
            typ = "application/json"
        elif pfad == "/player/bild" and (roh[:2] == b"\xff\xd8" or roh[:8] == b"\x89PNG\r\n\x1a\n"):   # PNG seit 0.36 (grim ohne JPEG)
            PL.datei_ablegen(g, ".jpg", roh)
            antwort, typ = b'{"ok": true}', "application/json"
        elif pfad == "/player/protokoll":
            PL.datei_ablegen(g, ".log", roh[-300_000:])
            antwort, typ = b'{"ok": true}', "application/json"
        elif pfad == "/player/agent":
            antwort, typ = open(PL.AGENT, "rb").read(), "text/x-python"
        elif pfad == "/player/offline":                 # Dateiliste für die Offline-Kopie (seit 0.51)
            antwort, typ = json.dumps(offline_dateien(g) or {"ok": True, "stand": "", "version": VERSION, "grenze_mb": 0, "dateien": []}).encode(), "application/json"
        elif pfad in ("/player/terminal/ein", "/player/terminal/aus"):   # Fernwartung (seit 0.33)
            try:
                d = json.loads(roh or b"{}")
                d = d if isinstance(d, dict) else {}
            except ValueError:
                d = {}
            erg = FW.pi_ein(g, d) if pfad.endswith("/ein") else FW.pi_aus(g, d)
            antwort, typ = json.dumps(erg).encode(), "application/json"
        else:
            return self.antwort(404, {"ok": False})
        self.send_response(200); self.send_header("Content-Type", typ); self.send_header("Content-Length", str(len(antwort)))
        self.send_header("X-Server-Zeit", str(int(time.time()))); self.send_header("X-Signatur", PL.signatur(g, zeit, antwort))
        self.end_headers(); self.wfile.write(antwort)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if urllib.parse.urlparse(self.path).path in ("/mcp", "/mcp/koppeln"):
            return self.mcp(urllib.parse.urlparse(self.path).path, n)
        if urllib.parse.urlparse(self.path).path in ("/tv/koppeln", "/tv/koppeln/status"):
            return self.tv_koppeln(urllib.parse.urlparse(self.path).path, self.rfile.read(min(n, 1024)) if n else b"")
        if urllib.parse.urlparse(self.path).path.startswith("/player/"):
            if n > 8_000_000:
                return self.antwort(413, {"ok": False})
            return self.player(urllib.parse.urlparse(self.path).path, self.rfile.read(n) if n else b"")
        roh = self.rfile.read(min(n, 4096)) if n else b""
        try:
            daten = json.loads(roh) if roh.strip().startswith(b"{") else {"text": roh.decode(errors="replace")}
        except ValueError:
            daten = {}
        self.bearbeiten(daten if isinstance(daten, dict) else {})


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_einstellungen import KI_DATEIEN, MCP_MAX, ki_fehlversuch, ki_gesperrt   # noqa: E402
from api_geraete import offline_dateien, player_antwort   # noqa: E402
from api_kanaele import alarm, alarm_ausloesen, alarm_beenden, ds_melden, durchsage_senden, durchsagen, durchsagen_aktiv, meldung_beenden, meldung_setzen, pult_sitzungen, schalten_stand, tv_namen, tv_schalten, vorrang_beenden, vorrang_setzen, zustand_abfragen   # noqa: E402
from kern import HLS_PORT, KI, PROTOKOLL, VERSION, WWW, einst, layout_fuer, layout_vorrang, zustand   # noqa: E402
from kette import codec_fuer   # noqa: E402
