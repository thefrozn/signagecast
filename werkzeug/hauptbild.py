# SignageCast – Hauptbild für das README (docs/README-RULES.md, Abschnitt 8). Gehört NICHT zum Produkt.
#
#   aufnehmen  – auf einer Testinstanz mit dem neuen Release (root, nur Standardbibliothek, Chromium):
#                Beispieldaten (werkzeug/beispieldaten/<vorlage>.json) einspielen, die echte TV-Seite in 1920×1080
#                aufnehmen, dazu die größte Schrift der Seite (für die Lesbarkeit) – danach die Einstellungen wieder
#                herstellen. Kein Live-Video, keine Fehlermeldung, kein leerer Baustein: sonst Abbruch.
#       python3 hauptbild.py aufnehmen <beispieldaten.json> <de|en> <ausgabe.png>
#   montieren  – auf dem Arbeitsrechner, mit Pillow (nur hier erlaubt): Screenshot perspektivisch in das Raumfoto
#                (docs/img/raeume/<raum>.json mit den vier Ecken des Bildschirms), drei Ausschnitte als Varianten,
#                jede geprüft, die beste wird das Hauptbild (1600 px, JPG unter 400 KB).
#       python3 hauptbild.py montieren <screenshot.png> <raum.json> <version> <de|en> <ausgabeordner>
#   editor     – wie aufnehmen, aber der Layout-Editor mit dem Layout der Beispieldaten (Galerie, 1600×900)
#       python3 hauptbild.py editor <beispieldaten.json> <de|en> <ausgabe.png>
#   uebernehmen – beste Variante je Sprache ins README-Bildverzeichnis, Messwerte als <version>-pruefung.json
#       python3 hauptbild.py uebernehmen <ausgabeordner> <version> <docs/img/hauptbild>
#   raum       – taugt ein Raumfoto? (Bildschirm im Original breit genug für 40 % bei höchstens 1,25-facher Vergrößerung)
#       python3 hauptbild.py raum <raum.json>
#   pruefen    – nur die Qualitätsprüfung für ein fertiges Bild (Werte als JSON).
#       python3 hauptbild.py pruefen <bild.jpg>
import base64, json, os, socket, struct, subprocess, sys, tempfile, time, urllib.request

# Grenzen der Qualitätsprüfung (Abschnitt 8)
MIN_HELLIGKEIT = 95          # mittlere Luminanz 0–255
MAX_DUNKEL = 0.30            # Anteil Pixel mit Luminanz < 40
MIN_SAETTIGUNG = 20          # mittlere Sättigung 0–255 (HSV); helle Praxisräume sind von Natur aus blass
MIN_SCHRIFT = 0.02           # größte Schrift der Vorlage ≥ 2 % der Bildhöhe
MIN_KLEINSTE = 0.015         # kleinste sichtbare Schrift ≥ 1,5 % der Bildhöhe (lesbar bei 800 px Anzeigebreite)
MIN_ANTEIL = 0.40            # Bildschirm des Fernsehers ≥ 40 % der Bildbreite
MAX_VERGROESSERUNG = 1.25    # Raumfoto beim Zuschneiden höchstens 1,25-fach vergrößern
MAX_VERZERRUNG = 0.02        # Abweichung der Ecken ≤ 2 %
BREITE, HOEHE, MAX_KB = 1600, 900, 400


# ---------------------------------------------------------------- aufnehmen (Testinstanz)
class Seite:
    """Minimaler DevTools-Client (Standardbibliothek), wie im Browser-Release-Test."""

    def __init__(self, port):
        ziel = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/json/new?about:blank", method="PUT")))
        pfad = ziel["webSocketDebuggerUrl"].split("/", 3)[3]
        self.s = socket.create_connection(("127.0.0.1", port))
        k = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(f"GET /{pfad} HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       f"Sec-WebSocket-Key: {k}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        a = b""
        while b"\r\n\r\n" not in a:
            a += self.s.recv(1)
        self.nr = 0
        self.rufen("Page.enable")
        self.rufen("Runtime.enable")

    def _senden(self, text):
        d, m = text.encode(), os.urandom(4)
        n = len(d)
        kopf = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536
                                else bytes([0x80 | 127]) + struct.pack(">Q", n))
        self.s.sendall(kopf + m + bytes(b ^ m[i % 4] for i, b in enumerate(d)))

    def _n(self, n):
        b = b""
        while len(b) < n:
            t = self.s.recv(n - len(b))
            if not t:
                raise EOFError
            b += t
        return b

    def _lesen(self):
        daten = b""
        while True:
            a, b = self._n(2)
            n = b & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._n(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._n(8))[0]
            daten += self._n(n)
            if a & 0x80:
                return json.loads(daten)

    def rufen(self, methode, **p):
        self.nr += 1
        self._senden(json.dumps({"id": self.nr, "method": methode, "params": p}))
        while True:
            m = self._lesen()
            if m.get("id") == self.nr:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m.get("result", {})

    def js(self, ausdruck):
        r = self.rufen("Runtime.evaluate", expression=ausdruck, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"])
        return r["result"].get("value")


# Was auf dem Bildschirm nicht sein darf: Platzhalter, Fehler, Hinweis ohne Verbindung, Live-Video von YouTube
PRUEF_JS = r"""(() => {
  const sichtbar = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none" && +s.opacity > 0.05; };
  let groesste = 0, kleinste = 1e9;
  for (const e of document.querySelectorAll("body *")) {
    if (!sichtbar(e)) continue;
    const t = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join("");
    if (t) { const f = parseFloat(getComputedStyle(e).fontSize) || 0; groesste = Math.max(groesste, f); kleinste = Math.min(kleinste, f); }
  }
  const text = document.body.innerText;
  const probleme = [];
  if ([...document.querySelectorAll(".platzhalter")].some(sichtbar)) probleme.push("Platzhalter sichtbar");
  if (/keine Verbindung|no connection|Fehler|error|Lorem ipsum/i.test(text)) probleme.push("Fehler- oder Platzhaltertext");
  if ([...document.querySelectorAll("iframe")].some((f) => sichtbar(f) && /youtube/.test(f.src))) probleme.push("YouTube auf dem Bildschirm");
  if (document.querySelector(".typ-bewertungen.versteckt")) probleme.push("Google-Bewertungen leer");
  const bilder = [...document.images].filter(sichtbar);
  if (bilder.some((b) => !b.complete || !b.naturalWidth)) probleme.push("Bild nicht geladen");
  return {groesste_schrift_px: groesste, kleinste_schrift_px: kleinste === 1e9 ? 0 : kleinste, probleme, bilder: bilder.length};
})()"""


def api(pfad, daten=None):
    kopf = {"X-SignageCast": "1", "Content-Type": "application/json"}
    r = urllib.request.Request("http://127.0.0.1:8080" + pfad, data=None if daten is None else json.dumps(daten).encode(), headers=kopf)
    return json.load(urllib.request.urlopen(r, timeout=120))


def tag_zone(von=9.5, bis=11.5):
    """Leer = Systemzeit, wenn hier gerade Vormittag ist; sonst eine Zeitzone, in der es jetzt zwischen 9:30 und 11:30 ist."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    def stunde(z):
        t = datetime.now(ZoneInfo(z)) if z else datetime.now()
        return t.hour + t.minute / 60
    if von <= stunde("") < bis:
        return ""
    for z in ("Europe/Lisbon", "Europe/Berlin", "Europe/Helsinki", "Europe/Moscow", "Asia/Dubai", "Asia/Karachi", "Asia/Dhaka",
              "Asia/Bangkok", "Asia/Shanghai", "Asia/Tokyo", "Australia/Sydney", "Pacific/Noumea", "Pacific/Auckland",
              "Pacific/Tongatapu", "Pacific/Kiritimati", "Pacific/Pago_Pago", "Pacific/Honolulu", "America/Anchorage",
              "America/Los_Angeles", "America/Denver", "America/Chicago", "America/New_York", "America/Halifax",
              "America/Sao_Paulo", "Atlantic/South_Georgia", "Atlantic/Azores", "Atlantic/Reykjavik"):
        if von <= stunde(z) < bis:
            return z
    raise SystemExit("keine Zeitzone mit Vormittag gefunden")


# Google-Bewertungen (seit 0.89): Die Beispieldaten bringen erfundene Bewertungen mit („google“). Für die Aufnahme
# antwortet ein nachgebautes Google auf 127.0.0.1 (Datendienst mit SC_GOOGLE_TEST per systemd-Drop-in – gilt nur für
# 127.0.0.1); danach Drop-in, Testschlüssel und Quelle wieder weg. Nie echte Bewertungen oder Personen im README.
GOOGLE_PORT, GOOGLE_PID = 18998, "ChIJHauptbildBeispielOrt0000"
GOOGLE_DROPIN = "/etc/systemd/system/signagecast.service.d/hauptbild-google.conf"


def google_attrappe(g, sprache):
    """Nachgebautes Google für die Aufnahme starten und den Datendienst darauf zeigen lassen -> Funktion zum Aufräumen."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    antwort = {"id": GOOGLE_PID, "displayName": {"text": g["ort"]}, "rating": g["bewertung"], "userRatingCount": g["anzahl"],
               "googleMapsUri": "https://maps.google.com/?cid=0",
               "reviews": [{"name": f"places/{GOOGLE_PID}/reviews/HbBew{i}", "rating": b["sterne"], "relativePublishTimeDescription": b["wann"][sprache],
                            "originalText": {"text": b["text"][sprache], "languageCode": sprache}, "authorAttribution": {"displayName": b["autor"]}}
                           for i, b in enumerate(g["bewertungen"])]}

    class Google(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            b = json.dumps(antwort).encode()
            self.send_response(200 if self.path.startswith(f"/v1/places/{GOOGLE_PID}") else 404)
            self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers()
            self.wfile.write(b)
    srv = ThreadingHTTPServer(("127.0.0.1", GOOGLE_PORT), Google)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def dienst():
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "restart", "signagecast"], check=True)
        for _ in range(60):
            try:
                api("/api/status")
                return
            except OSError:
                time.sleep(2)
    os.makedirs(os.path.dirname(GOOGLE_DROPIN), exist_ok=True)
    with open(GOOGLE_DROPIN, "w") as f:
        f.write(f"[Service]\nEnvironment=SC_GOOGLE_TEST=http://127.0.0.1:{GOOGLE_PORT}\n")
    dienst()

    def aufraeumen():
        os.remove(GOOGLE_DROPIN)
        dienst()
        srv.shutdown()
    return aufraeumen


def einspielen(d, basis, sprache, zone):
    """Beispieldaten auf der Testinstanz einspielen -> (Layout-Kennung, Kanal-Kennung)."""
    sys.path.insert(0, "/opt/signagecast/app")
    import layouts as L
    import mcp

    def bild(rel):
        art = "image/png" if rel.endswith(".png") else "image/jpeg"
        return api("/api/bilder", {"daten": f"data:{art};base64," + base64.b64encode(open(os.path.join(basis, rel), "rb").read()).decode()})["bild"]
    logo = bild(d["logo"])
    hg = bild(d["hintergrund"]) if d.get("hintergrund") else ""
    # eigene Playlist für das Videofenster – nur die Bilder der Beispieldaten, nie Reste anderer Tests
    name = d["playlist"][sprache]
    for oid in [o["id"] for o in api("/api/einstellungen")["einstellungen"]["galerie"]["ordner"] if o["name"] == name]:
        api("/api/galerie/ordner", {"aktion": "loeschen", "id": oid})
    api("/api/galerie/ordner", {"aktion": "neu", "name": name})
    gid = next(o["id"] for o in api("/api/einstellungen")["einstellungen"]["galerie"]["ordner"] if o["name"] == name)
    for p in d["medien"]:
        mcp.w_upload_file({"target": "gallery", "folder": gid, "name": os.path.basename(p),
                           "data_base64": base64.b64encode(open(os.path.join(basis, p), "rb").read()).decode()})
    e = dict(api("/api/einstellungen")["einstellungen"], sprache=sprache)
    e["standort"].update(d["standort"])
    if zone:                                      # Tag simuliert: auch die Sonne dorthin, sonst dunkelt „nachts dunkler“ ab
        from datetime import datetime
        from zoneinfo import ZoneInfo
        versatz = datetime.now(ZoneInfo(zone)).utcoffset().total_seconds() / 3600
        e["standort"]["laenge"] = round((versatz * 15 + 180) % 360 - 180, 2)
    e["zeit"] = dict(e.get("zeit") or {}, zeitzone=zone)
    v = json.loads(json.dumps(next(x for x in L.vorlagen(sprache) if x["id"] == d["vorlage"])))
    lid = "hb" + d["vorlage"][:10]
    v.update(id=lid, name=d["playlist"][sprache])
    texte = iter(d["texte"][sprache])
    for el in v["elemente"]:
        if el["typ"] == "logo":
            el["optionen"]["bild"] = logo
        elif el["typ"] == "text":
            el["optionen"]["text"] = next(texte, el["optionen"]["text"])
    if hg:                                        # Jahreszeit über den Hintergrund der Vorlage (Abschnitt 8)
        v["hintergrund"].update(art="bild", bild=hg)
    # Lesbarkeit (Abschnitt 8: kleinste Schrift ≥ 1,5 % der Bildhöhe): Felder vergrößern oder Bausteine weglassen –
    # normale Layout-Einstellungen, null = Baustein weg
    anpassung = d.get("elemente") or {}
    v["elemente"] = [dict(el, **(anpassung.get(el["id"]) or {})) for el in v["elemente"] if not (el["id"] in anpassung and anpassung[el["id"]] is None)]
    if d.get("google"):                           # seit 0.89: Baustein „Google-Bewertungen“ mit erfundenen, freigegebenen Bewertungen
        e["quellen"] = [x for x in e["quellen"] if x["id"] != "hbgoogle"] + [
            {"id": "hbgoogle", "name": d["google"]["ort"], "art": "google", "google": {"place_id": GOOGLE_PID}, "intervall_s": 3600,
             "aktiv": True, "freigabe": {f"HbBew{i}": True for i in range(len(d["google"]["bewertungen"]))}}]
        e["google"] = {"schluessel": "AIzaHauptbildNurAttrappeKeinEchterSchl"}
    for el in v["elemente"]:                      # Lesbarkeit: kleine Zusatzzeilen („info“) bestimmter Listen weglassen
        if el["id"] in (d.get("ohne_info") or []) and el["typ"] == "liste":
            el["optionen"]["zeilen"] = [dict(z, info="") for z in el["optionen"].get("zeilen") or []]
    for z in d.get("zusatz") or []:               # zusätzliche Bausteine (seit 0.89), Google-Bewertungen aus „hbgoogle“
        el = json.loads(json.dumps(z))
        if el["typ"] == "bewertungen":
            el["optionen"]["quelle"] = "hbgoogle"
        v["elemente"].append(el)
    if d.get("wetter") is False:                  # ohne Wetter auch kein Quellenhinweis von MET (11 px, nie lesbar)
        e["anzeige"]["wetter_quelle"] = "ha"
    e["layouts"] = [x for x in e["layouts"] if x["id"] != lid] + [v]
    tv = e["fernseher"][0]
    tv.update(layout=lid, video_quelle="medien", medien_playlist=gid)
    api("/api/einstellungen", e)
    return lid, tv["id"]


class Chromium:
    def __init__(self, sprache, port=9333):
        self.profil = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.cr = subprocess.Popen(["chromium", "--headless=new", "--no-sandbox", "--hide-scrollbars", "--mute-audio",
                                    "--ignore-certificate-errors", f"--remote-debugging-port={port}",
                                    f"--user-data-dir={self.profil.name}", f"--lang={sprache}", "about:blank"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(40):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        self.s = Seite(port)

    def foto(self, pfad):
        with open(pfad, "wb") as f:
            f.write(base64.b64decode(self.s.rufen("Page.captureScreenshot", format="png")["data"]))

    def ende(self):
        self.cr.terminate()
        try:
            self.cr.wait(15)
        except subprocess.TimeoutExpired:
            self.cr.kill()
        self.profil.cleanup()


def aufnehmen(datei, sprache, ausgabe, editor=False):
    basis = os.path.dirname(os.path.abspath(datei))
    d = json.load(open(datei))
    # Tag simulieren: Die Uhr auf dem Bildschirm ist echt. Ist es hier nicht Tag, bekommt die Testinstanz für die Aufnahme
    # eine Zeitzone, in der es gerade Vormittag ist (vorhandene Einstellung „Zeitzone“, nichts wird nachbearbeitet)
    zone = tag_zone()
    vorher = api("/api/einstellungen")["einstellungen"]
    konto, google_weg = None, None
    if d.get("google"):
        if (vorher.get("google") or {}).get("gesetzt"):
            raise SystemExit("Auf dieser Instanz ist ein Google-Schlüssel gespeichert – für die Aufnahme nur eine Testinstanz ohne")
        google_weg = google_attrappe(d["google"], sprache)
    try:
        lid, tv = einspielen(d, basis, sprache, zone)
        time.sleep(20)
        c = Chromium(sprache)
        try:
            if not editor:
                c.s.rufen("Emulation.setDeviceMetricsOverride", width=1920, height=1080, deviceScaleFactor=1, mobile=False)
                c.s.rufen("Page.navigate", url=f"http://127.0.0.1:8080/?tv={tv}")
                time.sleep(45)                     # Seite, Wetter, Medien und Übergänge zur Ruhe kommen lassen
                # Laufband: warten, bis sein Text am linken Rand beginnt (sonst ein fast leeres Band – Abschnitt 8)
                for _ in range(400):
                    if c.s.js("(() => { const l = [...document.querySelectorAll('.laufband span')]; return !l.length || l.every((x) => {"
                              " const r = x.getBoundingClientRect(); return r.left > -40 && r.left < innerWidth * 0.04; }); })()"):
                        break
                    time.sleep(0.25)
                info = c.s.js(PRUEF_JS)
            else:                                  # Galerie: der Layout-Editor mit demselben Layout (16:9, 1600×900)
                import secrets
                konto, pw = "hb-bild", "H-" + secrets.token_urlsafe(16)
                api("/api/konten", {"aktion": "neu", "name": konto, "passwort": pw, "rolle": "verwalten"})
                c.s.rufen("Emulation.setDeviceMetricsOverride", width=1600, height=900, deviceScaleFactor=1, mobile=False)
                if zone:                           # Ebenen-Liste rechnet mit der Uhr des Browsers – dieselbe Zeit wie die Seite
                    c.s.rufen("Emulation.setTimezoneOverride", timezoneId=zone)
                c.s.rufen("Emulation.setLocaleOverride", locale={"de": "de-DE", "en": "en-GB"}[sprache])
                c.s.rufen("Page.navigate", url="https://127.0.0.1:19090/")
                time.sleep(4)
                c.s.js(f"document.querySelector('#name').value={json.dumps(konto)};document.querySelector('#pw').value={json.dumps(pw)};"
                       "document.querySelector('form').submit()")
                time.sleep(6)
                c.s.rufen("Page.navigate", url="https://127.0.0.1:19090/#layout")
                time.sleep(8)
                c.s.js(f"LI = LS.findIndex((l) => l.id === {json.dumps(lid)}); ANSICHT = 'editor'; zeigeSeite('layout')")
                time.sleep(10)
                c.s.js("(() => { const r = document.querySelector('.layoutbereich'); if (r) window.scrollTo(0, r.getBoundingClientRect().top + window.scrollY - 118); })()")
                time.sleep(3)
                info = {"groesste_schrift_px": 0, "probleme": [] if c.s.js("!!document.querySelector('.leinwand, #leinwand, iframe')") else ["Editor nicht offen"]}
            c.foto(ausgabe)
        finally:
            c.ende()
    finally:
        api("/api/einstellungen", dict(vorher, quellen=[x for x in vorher["quellen"] if x["id"] != "hbgoogle"]))   # Testinstanz wie vorher
        if google_weg:
            api("/api/einstellungen", {"google": {"schluessel": ""}})
            google_weg()
        if konto:
            api("/api/konten", {"aktion": "loeschen", "name": konto})
    info["sprache"], info["vorlage"], info["zeitzone"] = sprache, d["vorlage"], zone or "System"
    with open(ausgabe + ".json", "w") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False))
    return 1 if info["probleme"] else 0


# ---------------------------------------------------------------- montieren und prüfen (Arbeitsrechner, Pillow)
def _koeffizienten(ziel, quelle):
    """Koeffizienten für Image.transform(PERSPECTIVE): Punkt im Ziel → Punkt in der Quelle (8×8 lösen)."""
    a, b = [], []
    for (x, y), (u, v) in zip(ziel, quelle):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    n = 8
    m = [r[:] + [b[i]] for i, r in enumerate(a)]
    for c in range(n):                               # Gauß mit Pivot
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c and m[c][c]:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _abbilden(k, x, y):
    w = k[6] * x + k[7] * y + 1
    return (k[0] * x + k[1] * y + k[2]) / w, (k[3] * x + k[4] * y + k[5]) / w


def verzerrung(ecken, breite, hoehe):
    """Wie stark würde die TV-Seite gestreckt oder gestaucht? Seitenverhältnis der Bildfläche im Foto gegen 16:9 – die
    Höhe als Mittel der beiden senkrechten Kanten (Perspektive), die Breite als Mittel der beiden waagrechten. Bei
    schrägem Blick wird die Breite kürzer (Fluchtung), deshalb zählt nur eine Streckung über 16:9 hinaus voll; eine
    Stauchung erst, wenn sie größer ist, als die Perspektive erklärt (kürzere/längere Kante)."""
    l = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5   # noqa: E731
    oben, unten, links, rechts = l(ecken[0], ecken[1]), l(ecken[3], ecken[2]), l(ecken[0], ecken[3]), l(ecken[1], ecken[2])
    verhaeltnis = ((oben + unten) / 2) / ((links + rechts) / 2)
    soll = breite / hoehe
    flucht = min(links, rechts) / max(links, rechts)                    # 1 = frontal
    if verhaeltnis > soll:
        return verhaeltnis / soll - 1                                    # gestreckt (z. B. Weitwinkel am Bildrand)
    return max(0.0, (soll * flucht) / verhaeltnis - 1) if verhaeltnis < soll * flucht else 0.0


def pruefen_bild(pfad, werte_mess=None, alt=None):
    """Bildwerte (Größe, Format, Helligkeit, Sättigung) plus die Messwerte der Montage (Anteil, Vergrößerung, Schrift)."""
    from PIL import Image
    im = Image.open(pfad)
    w, h = im.size
    klein = im.convert("RGB").resize((320, 180))
    lum = list(klein.convert("L").getdata())
    sat = [p[1] for p in klein.convert("HSV").getdata()]
    werte = {"breite": w, "hoehe": h, "kb": round(os.path.getsize(pfad) / 1024), "format": im.format,
             "helligkeit": round(sum(lum) / len(lum), 1), "dunkel_anteil": round(sum(1 for x in lum if x < 40) / len(lum), 3),
             "saettigung": round(sum(sat) / len(sat), 1)}
    werte.update(werte_mess or {})
    fehler = []
    if (w, h) != (BREITE, HOEHE):
        fehler.append(f"Größe {w}×{h} statt {BREITE}×{HOEHE}")
    if werte["format"] not in ("JPEG", "WEBP") or werte["kb"] >= MAX_KB:
        fehler.append(f"{werte['format']} {werte['kb']} KB")
    if werte["helligkeit"] < MIN_HELLIGKEIT or werte["dunkel_anteil"] > MAX_DUNKEL:
        fehler.append("zu dunkel")
    if werte["saettigung"] < MIN_SAETTIGUNG:
        fehler.append("zu blass")
    if "bildschirm_anteil" in werte and werte["bildschirm_anteil"] < MIN_ANTEIL:
        fehler.append(f"Bildschirm nur {werte['bildschirm_anteil']:.0%} der Bildbreite (mindestens {MIN_ANTEIL:.0%})")
    if "vergroesserung" in werte and werte["vergroesserung"] > MAX_VERGROESSERUNG:
        fehler.append(f"Raumfoto {werte['vergroesserung']}-fach vergrößert (höchstens {MAX_VERGROESSERUNG})")
    if "groesste_schrift_prozent" in werte and werte["groesste_schrift_prozent"] < 100 * MIN_SCHRIFT:
        fehler.append("größte Schrift bei halber Größe nicht lesbar")
    if "kleinste_schrift_prozent" in werte and werte["kleinste_schrift_prozent"] < 100 * MIN_KLEINSTE:
        fehler.append(f"kleinste Schrift {werte['kleinste_schrift_prozent']} % der Bildhöhe (mindestens {100 * MIN_KLEINSTE} %)")
    if "verzerrung_prozent" in werte and werte["verzerrung_prozent"] > 100 * MAX_VERZERRUNG:
        fehler.append("Verzerrung an den Ecken")
    if alt is not None and not all(len((alt.get(s) or "").split()) >= 5 for s in ("de", "en")):
        fehler.append("Alternativtext DE/EN fehlt")
    werte["fehler"] = fehler
    return werte


def montieren(screenshot, raum_json, version, sprache, ordner):
    """Zuerst das Raumfoto zuschneiden und auf 1600×900 bringen (höchstens 1,25-fach vergrößert), dann den Screenshot in
    voller Zielauflösung perspektivisch einsetzen (2-fach gerechnet, dann verkleinert: scharf und mit glatten Kanten)."""
    from PIL import Image, ImageChops, ImageFilter
    raum = json.load(open(raum_json))
    basis = os.path.dirname(os.path.abspath(raum_json))
    foto = Image.open(os.path.join(basis, raum["foto"])).convert("RGB")
    bild = Image.open(screenshot).convert("RGB")
    info = json.load(open(screenshot + ".json"))
    if info["probleme"]:
        raise SystemExit(f"Aufnahme ungeeignet: {info['probleme']}")
    for kante in (bild.crop((0, 0, bild.width, 2)), bild.crop((0, bild.height - 2, bild.width, bild.height)),
                  bild.crop((0, 0, 2, bild.height)), bild.crop((bild.width - 2, 0, bild.width, bild.height))):
        if kante.convert("L").getextrema()[1] < 12:
            raise SystemExit("Aufnahme hat einen schwarzen Rand")
    ecken = [tuple(e) for e in raum["ecken"]]          # Bildfläche im Originalfoto: oben links, oben rechts, unten rechts, unten links
    quelle = [(0, 0), (bild.width, 0), (bild.width, bild.height), (0, bild.height)]
    os.makedirs(ordner, exist_ok=True)
    ergebnisse = []
    for nr, (name, aus) in enumerate(raum["ausschnitte"].items(), 1):
        x0, y0, x1, y1 = aus
        if abs((x1 - x0) / (y1 - y0) - 16 / 9) > 0.01:
            raise SystemExit(f"Ausschnitt {name} ist nicht 16:9")
        massstab = BREITE / (x1 - x0)                    # > 1 = vergrößert
        e_ziel = [((x - x0) * massstab, (y - y0) * massstab) for x, y in ecken]
        anteil = (max(x for x, _ in e_ziel) - min(x for x, _ in e_ziel)) / BREITE
        tv_hoehe = min(e_ziel[3][1] - e_ziel[0][1], e_ziel[2][1] - e_ziel[1][1])   # die kürzere Kante (Perspektive)
        q = 2
        raumbild = foto.crop((x0, y0, x1, y1)).resize((BREITE * q, HOEHE * q), Image.LANCZOS)
        kq = _koeffizienten([(x * q, y * q) for x, y in e_ziel], quelle)
        flaeche = bild.transform(raumbild.size, Image.PERSPECTIVE, kq, Image.BICUBIC)
        maske = Image.new("L", bild.size, 255).transform(raumbild.size, Image.PERSPECTIVE, kq, Image.BICUBIC)
        # ein Hauch Spiegelung (Glas) – aus dem stark weichgezeichneten Raum: Im echten Foto steht in der Bildfläche der alte
        # Inhalt (fremde Texte, Logos); scharf würde er durchscheinen (Abschnitt 8: keine fremden Inhalte, seit 0.88)
        glanz = raumbild.resize((BREITE // 16, HOEHE // 16), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)).resize(raumbild.size, Image.BILINEAR)
        flaeche = Image.blend(flaeche, ImageChops.screen(flaeche, glanz), 0.10)
        raumbild.paste(flaeche, (0, 0), maske.filter(ImageFilter.GaussianBlur(0.6 * q)))
        v = raumbild.resize((BREITE, HOEHE), Image.LANCZOS)
        pfad = os.path.join(ordner, f"{version}-{sprache}-variante{nr}-{name}.jpg")
        for qual in (88, 85, 82, 78, 74, 70):
            v.save(pfad, "JPEG", quality=qual, optimize=True, progressive=True)
            if os.path.getsize(pfad) < MAX_KB * 1024:
                break
        mess = {"bildschirm_anteil": round(anteil, 3), "vergroesserung": round(massstab, 3),
                "groesste_schrift_prozent": round(100 * info["groesste_schrift_px"] * tv_hoehe / bild.height / HOEHE, 2),
                "kleinste_schrift_prozent": round(100 * info["kleinste_schrift_px"] * tv_hoehe / bild.height / HOEHE, 2),
                "verzerrung_prozent": round(100 * verzerrung(e_ziel, bild.width, bild.height), 3)}
        w = pruefen_bild(pfad, mess, raum.get("alt"))
        w.update(variante=nr, name=name, datei=pfad)
        ergebnisse.append(w)
    # bevorzugt die mittlere Variante (Raum gut erkennbar, Bildschirm gut lesbar – Entscheidung 2026-12-03); besteht sie
    # nicht, die bestandene mit dem größten Bildschirmanteil
    ok = [w for w in ergebnisse if not w["fehler"]]
    beste = next((w for w in ok if w["name"] == raum.get("bevorzugt", "mittel")), None) or \
        max(ok, key=lambda w: (w["bildschirm_anteil"], w["helligkeit"]), default=None)
    bericht = {"varianten": ergebnisse, "beste": beste and beste["datei"], "aufnahme": info,
               "raum": raum["foto"], "ecken": raum["ecken"]}
    with open(os.path.join(ordner, f"{version}-{sprache}-pruefung.json"), "w") as f:
        json.dump(bericht, f, ensure_ascii=False, indent=1)
    print(json.dumps(bericht, ensure_ascii=False, indent=1))
    return 0 if beste else 1


def uebernehmen(ordner, version, ziel):
    """Beste Variante je Sprache nach <ziel>/<version>-<sprache>.jpg, Messwerte nach <ziel>/<version>-pruefung.json
    (tests/test_readme.py prüft sie); im Ziel bleiben die letzten vier Versionen."""
    import shutil
    werte = {}
    for sprache in ("de", "en"):
        b = json.load(open(os.path.join(ordner, f"{version}-{sprache}-pruefung.json")))
        if not b["beste"]:
            raise SystemExit(f"{sprache}: keine Variante besteht die Prüfung")
        shutil.copy(b["beste"], os.path.join(ziel, f"{version}-{sprache}.jpg"))
        w = next(v for v in b["varianten"] if v["datei"] == b["beste"])
        werte[sprache] = {k: w[k] for k in ("name", "bildschirm_anteil", "vergroesserung", "groesste_schrift_prozent",
                                            "kleinste_schrift_prozent", "verzerrung_prozent", "helligkeit", "saettigung", "kb", "fehler")}
        werte[sprache]["raum"] = b["raum"]
    with open(os.path.join(ziel, f"{version}-pruefung.json"), "w") as f:
        json.dump(werte, f, ensure_ascii=False, indent=1)
        f.write("\n")
    versionen = sorted({n.split("-")[0] for n in os.listdir(ziel) if n.endswith((".jpg", ".webp"))},
                       key=lambda v: [int(x) for x in v[1:].split(".")])
    for alt in versionen[:-4]:
        for n in os.listdir(ziel):
            if n.startswith(alt + "-"):
                os.remove(os.path.join(ziel, n))
    print(json.dumps(werte, ensure_ascii=False, indent=1))


def raum_pruefen(raum_json):
    """Taugt ein Raumfoto? Breiteste mögliche Bildschirm-Abdeckung bei höchstens 1,25-facher Vergrößerung."""
    raum = json.load(open(raum_json))
    xs = [x for x, _ in raum["ecken"]]
    tv = max(xs) - min(xs)
    noetig = MIN_ANTEIL * BREITE / MAX_VERGROESSERUNG   # Bildschirmbreite im Original, die mindestens nötig ist
    return {"foto": raum["foto"], "bildschirm_px": tv, "noetig_px": round(noetig), "geeignet": tv >= noetig}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["aufnehmen"] and len(a) == 4:
        sys.exit(aufnehmen(a[1], a[2], a[3]))
    if a[:1] == ["editor"] and len(a) == 4:
        sys.exit(aufnehmen(a[1], a[2], a[3], editor=True))
    if a[:1] == ["montieren"] and len(a) == 6:
        sys.exit(montieren(*a[1:]))
    if a[:1] == ["uebernehmen"] and len(a) == 4:
        sys.exit(uebernehmen(a[1], a[2], a[3]))
    if a[:1] == ["raum"] and len(a) == 2:
        w = raum_pruefen(a[1])
        print(json.dumps(w, ensure_ascii=False))
        sys.exit(0 if w["geeignet"] else 1)
    if a[:1] == ["pruefen"] and len(a) == 2:
        w = pruefen_bild(a[1])
        print(json.dumps(w, ensure_ascii=False))
        sys.exit(1 if w["fehler"] else 0)
    print(__doc__ or open(__file__).read().split("import")[0])
    sys.exit(2)
