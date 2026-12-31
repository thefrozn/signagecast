# SignageCast – Datendienst: Pult-/Webhook-Port (8890) – Pult, Webhook, MCP im Heimnetz, Kopplung, Direktmodus,
# Player-Schnittstelle.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst). Seit 0.72.5 läuft jede Anfrage über verteilen():
# Bremse und Zugangsprüfung an einer Stelle (zugang.py), dann der Endpunkt mit dem angemeldeten Zugang – kein Endpunkt
# prüft selbst. Die Teile nutzen gegenseitig ihre Namen – die Importe dafür stehen am Dateiende.
import json, os, re, secrets, subprocess, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler
from ha import HAFehler
import aufruf as AR
import wiedergabe as WG
import durchsage as DS
import fernwartung as FW
import kompakt as KOMPAKT
import mcp as MCP
import meldung as M
import player as PL
import stimmung as STI


# ---------- Meldung per Webhook (seit 0.16) ----------
WEBHOOK_PORT = int(os.environ.get("SC_WEBHOOK_PORT", "8890"))
KOPPEL_SEITEN = {"/samsung": "samsung", "/tv": "tv"}   # seit 0.70: Kopplungsseite für Fernseher-Browser
TESTSEITEN = {("/test", "GET"), ("/test/hls.js", "GET"), ("/test/info", "GET"), ("/test/ergebnis", "POST")}


def pult_fernseher(z):
    return [t for t in einst()["fernseher"] if not z["fernseher"] or t["id"] in z["fernseher"]]


class WebhookBearbeiter(BaseHTTPRequestHandler):
    """Pult-/Webhook-Port: verteilen() prüft jede Anfrage über zugang.py und ruft dann den Endpunkt auf."""
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.verteilen()

    def do_POST(self):
        self.verteilen()

    def do_DELETE(self):
        self.verteilen()

    def verteilen(self):
        """Die eine Stelle für diesen Port: Weg bestimmen, bremsen, Zugang prüfen, Endpunkt mit dem Zugang aufrufen."""
        pfad, m = urllib.parse.urlparse(self.path).path, self.command
        try:
            if m == "DELETE":
                return self.antwort(405 if pfad == "/mcp" and KI.vorhanden() else 404, {"ok": False})
            if m == "POST":
                n = max(0, int(self.headers.get("Content-Length") or 0))   # -1 hieße read(-1): liest bis Verbindungsende (Audit S3)
                if pfad in ("/mcp", "/mcp/koppeln"):
                    return self.mcp(pfad, n, ZG.pruefen(self, "ki_koppeln" if pfad == "/mcp/koppeln" else "ki"))
                if pfad == "/wiedergabe" and ZG.anzeige_cookie(self):    # seit 0.84: Bericht eines Browser-Geräts (Direktmodus)
                    g, t = ZG.pruefen(self, "anzeige", pfad)
                    try:
                        d = json.loads(self.rfile.read(min(n, 400_000)) or b"{}")
                    except ValueError:
                        d = {}
                    wg = einst()["wiedergabe"]
                    k = WG.aufnehmen(d.get("eintraege") if isinstance(d, dict) else None, t["id"], g["id"], wg["an"], wg["tage"],
                                     {x["id"] for x in einst()["fernseher"]}, sofort=True)
                    return self.antwort(429 if k is None else 200, {"ok": k is not None, "angenommen": k or 0})
                if pfad in ("/tv/koppeln", "/tv/koppeln/status"):
                    ZG.bremse(self, "tv_koppeln")
                    return self.tv_koppeln(pfad, self.rfile.read(min(n, 1024)) if n else b"")
                if pfad.startswith("/player/"):
                    if n > 8_000_000:
                        return self.antwort(413, {"ok": False})
                    roh = self.rfile.read(n) if n else b""
                    if pfad.startswith("/player/koppeln"):    # Kopplung eines Pi ohne Schlüssel (die Anmeldung selbst)
                        return self.koppeln(pfad, roh)
                    g, zeit = ZG.pruefen(self, "geraet", pfad, roh)
                    return self.player(pfad, roh, g, zeit)
                roh = self.rfile.read(min(n, 4096)) if n else b""
                try:
                    daten = json.loads(roh) if roh.strip().startswith(b"{") else {"text": roh.decode(errors="replace")}
                except ValueError:
                    daten = {}
                daten = daten if isinstance(daten, dict) else {}
            elif m == "GET":
                if pfad in KOPPEL_SEITEN:
                    return self.koppelseite(KOPPEL_SEITEN[pfad])
                if re.fullmatch(r"/anzeige/[0-9a-f]{32}", pfad):
                    return self.anzeige_link(ZG.pruefen(self, "anzeige_link", pfad), pfad.rsplit("/", 1)[1])
                if ZG.anzeige_cookie(self) and not pfad.startswith(ZG.ANZEIGE_NICHT):
                    return self.anzeige(*ZG.pruefen(self, "anzeige", pfad))
                if pfad == "/mcp":
                    # MCP über HTTP: kein Ereignis-Strom (SSE) vom Server – laut Spezifikation dann 405
                    return self.antwort(405 if KI.vorhanden() else 404, {"ok": False})
                daten = {}
            else:
                return self.send_error(501)
            ZG.bremse(self, "webhook", pfad)
            if (pfad, m) in TESTSEITEN:
                return self.leistungstest(pfad, daten)
            if pfad.startswith("/pult"):
                return self.pult(pfad, daten, ZG.pruefen(self, "pult", pfad))
            if pfad not in ("/meldung", "/alarm"):
                return self.antwort(404, {"ok": False})
            ZG.pruefen(self, "webhook")
            return self.bearbeiten(daten)
        except ZG.Abgelehnt as a:
            return self.ablehnen(a)

    def ablehnen(self, a):
        """Antwort der Zugangsprüfung: Status und JSON, vorher die Bremse (Pause) gegen Raten."""
        if a.pause is not None:
            time.sleep(a.pause)
        roh = json.dumps(a.antwort).encode()
        self.send_response(a.code); self.send_header("Content-Type", "application/json")
        for k, v in a.kopf:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(roh))); self.end_headers(); self.wfile.write(roh)

    def antwort(self, code, obj):
        roh = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(roh)))
        self.send_header("Cache-Control", "no-store")     # Pult-Antworten enthalten Namen: nie zwischenspeichern
        self.end_headers(); self.wfile.write(roh)

    def datei(self, pfad, art):
        roh = open(pfad, "rb").read()
        self.send_response(200); self.send_header("Content-Type", art); self.send_header("Content-Length", str(len(roh)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(roh)

    def leistungstest(self, pfad, daten):
        """Leistungstest auf dem Abspielgerät (seit 0.18): http wie der Stream – aus der https-Verwaltung blockiert der Browser."""
        u, ip = urllib.parse.urlparse(self.path), self.client_address[0]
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

    def bearbeiten(self, daten):
        """Webhook: /meldung (Laufschrift) und /alarm (Notfall-Vollbild) – Schlüssel geprüft in zugang.py."""
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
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
            except M.Meldung as f:                # „text fehlt“ wie bisher, sonst z. B. unbekannter Kanal (Audit B1)
                return self.antwort(400, {"ok": False, "fehler": "text fehlt" if f.code == "al_text" else "kanal unbekannt"})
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

    def pult(self, pfad, daten, z):
        """Durchsage-Pult: nur Meldungen senden/beenden – keine Einstellungen. z = angemeldeter Zugang (zugang.py prüft
        Formularschutz, Sitzung und das Recht der Aktion); None nur für die Seite und die Anmeldung."""
        if pfad == "/pult" and self.command == "GET":     # seit 0.96: Seite weiß, ob der Port https kann (Hinweis bei http)
            roh = open(os.path.join(WWW, "pult.html"), "rb").read()
            if getattr(self.server, "tls", None) is not None:
                roh = roh.replace(b"<body>", b'<body data-https="1">', 1)
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(roh))); self.send_header("Cache-Control", "no-store")
            self.end_headers(); self.wfile.write(roh)
            return
        if pfad == "/pult/anmelden" and self.command == "POST":
            pw = str(daten.get("passwort", ""))
            z = next((z for z in einst()["pult"]["zugaenge"] if z["passwort"] and DS.passwort_ok(pw, z["passwort"])), None)
            if not z:
                time.sleep(1)
                return self.antwort(403, {"ok": False, "fehler": "falsches Passwort"})
            if KOMPAKT.uhr_vom_browser(daten.get("uhr"), daten.get("zone"), 0.5):   # seit 0.98 (Inselbetrieb), vor der Sitzung
                from tvseite import zeitzone_setzen
                zeitzone_setzen()
            token = secrets.token_urlsafe(24)
            pult_sitzungen[token] = {"zugang": z["id"], "bis": time.time() + 12 * 3600}
            roh = json.dumps({"ok": True}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Set-Cookie", f"sc_pult={token}; HttpOnly; SameSite=Strict; Path=/pult; Max-Age=43200" + ("; Secure" if ZG.ist_tls(self) else ""))
            self.send_header("Content-Length", str(len(roh))); self.end_headers(); self.wfile.write(roh)
            return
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
        if pfad == "/pult/alarm":                 # Notfall-Vollbild (seit 0.21): nur Zugänge mit dem Recht „alarm“ (zugang.py)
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
        if pfad == "/pult/meldung" and self.command == "POST":     # Recht „meldung“ prüft zugang.py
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
        if pfad == "/pult/layout" and self.command == "POST":     # Recht „layout“ prüft zugang.py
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
        if pfad == "/pult/schalten" and self.command == "POST":     # Recht „schalten“ prüft zugang.py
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
        if pfad == "/pult/aufruf":                # seit 0.83: Aufrufsystem – Recht „aufruf“ prüft zugang.py
            return self.pult_aufruf(daten, z, erlaubt)
        if pfad == "/pult/abmelden" and self.command == "POST":
            for k in [k for k, v in pult_sitzungen.items() if v["zugang"] == z["id"] and k in (self.headers.get("Cookie") or "")]:
                pult_sitzungen.pop(k, None)
            return self.antwort(200, {"ok": True})
        return self.antwort(404, {"ok": False})

    def pult_aufruf(self, daten, z, erlaubt):
        """Warteschlange des Aufrufsystems (seit 0.83): GET Liste (mit Namen – nur hier, nur im Speicher), POST Aktion.
        Ein auf Fernseher beschränkter Zugang sieht nur Ziele, die Kanäle haben und deren Kanäle alle bei ihm liegen, und
        nur deren Einträge (keine ohne Ziel). Nichts davon ins Protokoll (Namen)."""
        cfg, alle = aufruf_cfg(), [t["id"] for t in einst()["fernseher"]]
        frei = not z["fernseher"]
        ziele = [x for x in cfg["ziele"] if frei or (lambda k: bool(k) and k <= erlaubt)(set(AR.ziel_kanaele(x, alle)))]
        sichtbar = {x["id"] for x in ziele}
        if self.command == "POST":
            a, eid = daten.get("aktion"), str(daten.get("id") or "")
            try:
                ziel = daten.get("ziel") or None
                if ziel is not None and (not isinstance(ziel, str) or ziel not in sichtbar):
                    raise AR.Fehler("ar_ziel")
                if a == "neu":
                    if not frei and not ziel:
                        raise AR.Fehler("ar_ziel")      # beschränkt: nur mit eigenem Ziel (sonst sähe er den Eintrag nicht)
                    x = AR.neu(dict(daten, ziel=ziel or ""), cfg)
                    if daten.get("sofort"):
                        try:
                            AR.aufrufen(x["id"], cfg, alle, einst()["sprache"] or "de", erlaubt=None if frei else erlaubt)
                        except M.Meldung:
                            AR.loeschen(x["id"])        # gescheitert: nichts (keinen Namen) in der Schlange lassen
                            raise
                else:
                    if not any(e["id"] == eid for e in AR.liste(False, None if frei else sichtbar, ohne_ziel=frei)):
                        raise AR.Fehler("ar_unbekannt")
                    if a in ("aufrufen", "erneut"):
                        AR.aufrufen(eid, cfg, alle, einst()["sprache"] or "de", ziel=ziel, erlaubt=None if frei else erlaubt)
                    elif a == "erledigt":
                        AR.erledigt(eid)
                    elif a == "loeschen":
                        AR.loeschen(eid)
                    else:
                        raise AR.Fehler("ar_unbekannt")
            except M.Meldung as f:
                return self.antwort(200, {"ok": False, "code": f.code, "p": getattr(f, "p", {})})
        return self.antwort(200, {"ok": True, "an": cfg["an"], "anzeige": cfg["anzeige"], "ziele": [{"id": x["id"], "name": x["name"]} for x in ziele],
                                  "eintraege": AR.liste(True, None if frei else sichtbar, ohne_ziel=frei)})

    def mcp(self, pfad, n, x):
        """MCP im Heimnetz (seit 0.40): nur für verbundene Computer (Einstellungen → KI-Assistenten).
        POST /mcp mit Authorization: Bearer <Schlüssel> (x = der Computer, geprüft in zugang.py); POST /mcp/koppeln tauscht
        den Einmal-Code der Claude-Desktop-Datei."""
        ip = self.client_address[0]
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
        """POST /tv/koppeln → Code anfragen; POST /tv/koppeln/status {kennung} → warten, abgelaufen oder Pfad der Anzeige.
        Gebremst in zugang.bremse (40 je Minute und Adresse)."""
        ip = self.client_address[0]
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
    def anzeige_link(self, g, schluessel):
        """/anzeige/<Schlüssel> (g = das Gerät, geprüft in zugang.py) setzt ein Cookie und leitet auf die TV-Seite."""
        self.send_response(302); self.send_header("Location", "/?tv=" + urllib.parse.quote(g["tv"] or "-"))
        self.send_header("Set-Cookie", f"sc_anzeige={schluessel}; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000")
        self.send_header("Content-Length", "0"); self.end_headers()

    def anzeige(self, g, t):
        """Direktmodus: reicht die Abrufe der TV-Seite an den Datendienst weiter – nur für den Kanal t dieses Geräts g, nur
        Dateien der TV-Seite und Kameras dieses Kanals, ohne Verwaltungs-API (alles geprüft in zugang.py)."""
        u = urllib.parse.urlparse(self.path)
        m = re.fullmatch(r"/hlscam/(cam_[a-z0-9_]{2,16})/([A-Za-z0-9_.\-]{1,80})", u.path)
        if m:                                     # Kamera-Stream
            self.weiterleiten(HLS_PORT, f"/{m.group(1)}/{m.group(2)}" + ("?" + u.query if u.query else ""))
            return True
        q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if k not in ("tv", "entwurf", "layout", "kette")]
        if u.path in ("/", "/index.html", "/daten.json", "/durchsage.json") or "tv=" in u.query:
            q.append(("tv", t["id"]))             # immer der eigene Fernseher, egal was die Seite fragt
                                                  # (seit 0.92.1 auch nie ?layout= – sonst Kameras fremder Kanäle, Audit S6)
        ziel = u.path + ("?" + urllib.parse.urlencode(q) if q else "")
        if u.path == "/daten.json":
            PL.direkt_abruf[g["id"]] = time.time()
            qs = dict(urllib.parse.parse_qsl(u.query))           # seit 0.93: 4K/H.265-Fähigkeit, nicht abspielbare Clips
            STI.melden(g["id"], qs.get("h265", ""), qs.get("sti_fehler", ""))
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
                PL.kameras_erlaubt[kameras] = set(x.decode() for x in re.findall(        # Kamera-Stream, Kamerabild, MJPEG (S6)
                    rb"/hlscam/(cam_[a-z0-9_]{2,16})/|\"(camera\.[a-z0-9_]+)\"|/(qvideo/[a-z0-9_]{2,16})", roh) for x in x if x)
                if fernwartung and roh.rstrip().endswith(b"}"):   # nur auf diesem Pi: Hinweis „Fernwartung aktiv“ (seit 0.33)
                    roh = roh.rstrip()[:-1] + b', "fernwartung": true}'
                self.send_response(r.status); self.send_header("Content-Type", r.getheader("Content-Type") or "application/json")
                self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(roh)))
                self.end_headers(); self.wfile.write(roh)
                return
            self.send_response(r.status)
            for k in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges", "Cache-Control", "Last-Modified", "ETag",
                      "Content-Security-Policy"):                        # Bilder aus Quellen: sandbox (Audit S11)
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

    def player(self, pfad, roh, g, zeit):
        """Raspberry-Pi-Player (seit 0.23): signierte Meldungen, Bildschirmfotos, Protokolle, Agent-Update. g = das Gerät,
        Signatur und Zeit geprüft in zugang.py."""
        if pfad == "/player/melden":
            try:
                bericht = json.loads(roh or b"{}")
            except ValueError:
                bericht = {}
            antwort = json.dumps(player_antwort(g, bericht, self.client_address[0])).encode()
            typ = "application/json"
        elif pfad == "/player/bild" and (roh[:2] == b"\xff\xd8" or roh[:8] == b"\x89PNG\r\n\x1a\n"):   # PNG seit 0.36 (grim ohne JPEG)
            PL.bild_ablegen(g, roh)                    # seit 0.83 nur im Speicher (kann einen Aufruf mit Namen zeigen)
            antwort, typ = b'{"ok": true}', "application/json"
        elif pfad == "/player/wiedergabe":              # seit 0.84 (Agent 2.3): gesammelte Berichte, auch nach Offline-Zeit
            try:
                d = json.loads(roh or b"{}")
            except ValueError:
                d = {}
            wg = einst()["wiedergabe"]
            k = WG.aufnehmen(d.get("eintraege") if isinstance(d, dict) else None, g.get("tv") or "", g["id"], wg["an"], wg["tage"],
                             {x["id"] for x in einst()["fernseher"]}, sofort=True)
            antwort, typ = json.dumps({"ok": k is not None, "angenommen": k or 0, "gebremst": k is None}).encode(), "application/json"
        elif pfad == "/player/protokoll":
            PL.datei_ablegen(g, ".log", roh[-300_000:])
            antwort, typ = b'{"ok": true}', "application/json"
        elif pfad == "/player/agent":
            antwort, typ = PL.agent_paket()[0], "text/x-python"   # seit 0.78.1 agent.pyz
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


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_einstellungen import KI_DATEIEN, MCP_MAX   # noqa: E402
import zugang as ZG                                                    # noqa: E402
from zugang import ki_fehlversuch                                      # noqa: E402  (falscher Einmal-Code bei der Kopplung)
from api_geraete import offline_dateien, player_antwort   # noqa: E402
from api_kanaele import alarm, alarm_ausloesen, alarm_beenden, aufruf_cfg, ds_melden, durchsage_senden, durchsagen, durchsagen_aktiv, meldung_beenden, meldung_setzen, pult_sitzungen, schalten_stand, tv_namen, tv_schalten, vorrang_beenden, vorrang_setzen, zustand_abfragen   # noqa: E402
from kern import HLS_PORT, KI, PROTOKOLL, VERSION, WWW, einst, layout_fuer, layout_vorrang, zustand   # noqa: E402
from kette import codec_fuer   # noqa: E402
