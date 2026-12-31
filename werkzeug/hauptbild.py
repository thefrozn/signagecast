# SignageCast – Hauptbild für das README (docs/README-RULES.md, Abschnitt 8). Gehört NICHT zum Produkt.
# Seit 2026-12-09 animiert: Auf dem Bildschirm laufen ausgeloste Effekte (Erscheinen, Betonung, Verschwinden) als
# nahtlose Schleife; das README zeigt ein animiertes WebP, ein Standbild-JPG dient als Ersatz bei
# „weniger Bewegung“ (Social Preview: fest, docs/logo/signagecast-vorschau.jpg).
#
#   auslosen   – auf dem Arbeitsrechner: je Art einen Effekt auslosen (fest je Version, ohne die Effekte der letzten
#                drei Hauptbilder) -> „erscheinen,betonung,verschwinden“
#       python3 hauptbild.py auslosen <version> <docs/img/hauptbild>
#   aufnehmen  – auf einer Testinstanz mit dem neuen Release (root, nur Standardbibliothek, Chromium):
#                Beispieldaten (werkzeug/beispieldaten/<vorlage>.json) einspielen, die echte TV-Seite in 1920×1080
#                aufnehmen, dazu die größte Schrift der Seite (für die Lesbarkeit) – danach die Einstellungen wieder
#                herstellen. Kein Live-Video, keine Fehlermeldung, kein leerer Baustein: sonst Abbruch. Mit Effekten:
#                Baustein „animation_element“ der Beispieldaten bekommt sie im Layout, die Schleife wird Bild für Bild
#                aufgenommen (alle Animationen angehalten, Zeitpunkt je Bild gesetzt) nach <ausgabe>-bilder/.
#       python3 hauptbild.py aufnehmen <beispieldaten.json> <de|en> <ausgabe.png> [<effekte>]
#   montieren  – auf dem Arbeitsrechner, mit Pillow (nur hier erlaubt): Screenshot perspektivisch in das Raumfoto
#                (docs/img/raeume/<raum>.json mit den vier Ecken des Bildschirms), drei Ausschnitte als Varianten,
#                jede geprüft, die beste wird das Hauptbild (1600 px, JPG unter 400 KB). Gibt es Einzelbilder, wird
#                die beste Variante zusätzlich als animiertes WebP (höchstens 3 MB) montiert und geprüft.
#       python3 hauptbild.py montieren <screenshot.png> <raum.json> <version> <de|en> <ausgabeordner>
#   editor     – wie aufnehmen, aber der Layout-Editor mit dem Layout der Beispieldaten (Galerie, 1600×900)
#       python3 hauptbild.py editor <beispieldaten.json> <de|en> <ausgabe.png>
#   einrichtung – (seit 0.98, Inselbetrieb) vor montieren: mitten in die Schleife kommt das echte Bildschirmfoto der Einrichtung
#                (QR-Codes am HDMI-Ausgang des Kompakt-Images); Standbild bleibt das der Aufnahme
#       python3 hauptbild.py einrichtung <screenshot.png> <konsole.png> <schrift_px>
#   uebernehmen – beste Variante je Sprache ins README-Bildverzeichnis (JPG und WebP), Messwerte als <version>-pruefung.json
#       python3 hauptbild.py uebernehmen <ausgabeordner> <version> <docs/img/hauptbild>
#   raum       – taugt ein Raumfoto? (Bildschirm im Original breit genug für 40 % bei höchstens 1,25-facher Vergrößerung)
#       python3 hauptbild.py raum <raum.json>
#   pruefen    – nur die Qualitätsprüfung für ein fertiges Bild (Werte als JSON); bei einem WebP auch die Animation.
#       python3 hauptbild.py pruefen <bild.jpg|bild.webp>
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
# Animation (seit 2026-12-09)
ANIM_FPS = 15
ANIM_MAX_KB = 3072
ANIM_DAUER_MS = (6000, 8000)  # Länge der Schleife
ANIM_BEWEGUNG = 0.004         # mindestens so viel der Bildfläche ändert sich im Lauf (sonst „keine Animation“)
ANIM_RUHE = 2.0               # außerhalb des Fernsehers: mittlere Abweichung je Bild höchstens so groß (WebP verlustbehaftet)
ANIM_NAHT = 0.0005           # erstes gegen letztes Bild: höchstens dieser Anteil der Pixel deutlich anders (nahtlos)
ANIM_TYPEN = ("erscheinen", "betonung", "verschwinden")
ANIM_NACHGLUEHEN = 1600       # seit 0.91: so lange bleibt es nach einem Effekt mit Teilchen leer (längstes Teilchenleben)
ANIM_TAKT_MS = 1000 / 60      # Teilchen werden je Einzelbild in diesen Schritten weitergerechnet (wie 60 Bilder/s)
ANIM_UEBERBLENDEN = 6         # seit 0.95: Schneefall läuft durch – die ersten 6 Bilder (0,4 s, Baustein unsichtbar) blenden
                              # vom Ende der Aufnahme her über, das letzte Bild ist dann genau das erste (nahtlos)


# ---------------------------------------------------------------- Animation: auslosen und Zeitplan
def _animationen():
    """app/animationen.py – im Repo neben werkzeug/, auf der Testinstanz unter /opt/signagecast/app."""
    for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"), "/opt/signagecast/app"):
        if os.path.isfile(os.path.join(p, "animationen.py")):
            sys.path.insert(0, p)
            import animationen
            return animationen
    raise SystemExit("app/animationen.py nicht gefunden")


def auslosen(version, ordner):
    """Je Art einen Effekt auslosen. Fest je Version (gleiches Ergebnis bei jedem Lauf), ohne die Effekte der letzten
    drei Hauptbilder (aus deren <version>-pruefung.json), damit nicht zweimal hintereinander derselbe kommt."""
    import random
    A = _animationen()
    schon = set()
    vorher = sorted((n for n in os.listdir(ordner) if n.endswith("-pruefung.json") and not n.startswith(version + "-")),
                    key=lambda n: [int(x) for x in n.split("-")[0][1:].split(".")])[-3:]
    for n in vorher:
        w = json.load(open(os.path.join(ordner, n)))
        for sprache in ("de", "en"):
            schon.update(((w.get(sprache) or {}).get("animation") or {}).values())
    r = random.Random("hauptbild-" + version)
    wahl = []
    for typ in ANIM_TYPEN:
        frei = sorted(k for k, e in A.EFFEKTE.items() if e["typ"] == typ and k not in schon)
        wahl.append(r.choice(frei))
    return ",".join(wahl)


def dauer_im_bild(e):
    """Dauer eines Effekts in der Schleife: 0,7–1,4 s; Effekte mit Teilchen (seit 0.91) bis 2,2 s, sonst wirken sie gehetzt."""
    return min(2200 if e.get("partikel") else 1400, max(700, e["dauer_ms"]))


def zeitplan(effekte):
    """Nahtlose Schleife: unsichtbar – Erscheinen – stehen – Betonung – stehen (Standbild) – Verschwinden – unsichtbar.
    effekte: {art: Effekt aus animationen.EFFEKTE} -> (Abschnitte [(beginn_ms, dauer_ms, phase)], Länge, Standbild_ms)."""
    d = {t: dauer_im_bild(effekte[t]) for t in ANIM_TYPEN}
    teile = [("weg", 400), ("erscheinen", d["erscheinen"]), ("da", 1100), ("betonung", d["betonung"]), ("da", 1600),
             ("verschwinden", d["verschwinden"]), ("weg", 400)]
    if effekte["verschwinden"].get("partikel"):   # seit 0.91: Teilchen fliegen nach – hinten länger leer, bis alle verglüht
        teile[6] = ("weg", ANIM_NACHGLUEHEN)
        zuviel = sum(x for _, x in teile) - ANIM_DAUER_MS[1]
        if zuviel > 0:
            teile[4] = ("da", max(600, teile[4][1] - zuviel))
            zuviel = sum(x for _, x in teile) - ANIM_DAUER_MS[1]
        if zuviel > 0:                            # seit 0.93: sehr lange Effekte – auch vorne kürzer stehen
            teile[2] = ("da", max(600, teile[2][1] - zuviel))
    laenge = sum(x for _, x in teile)
    if laenge < ANIM_DAUER_MS[0]:                  # zu kurz: länger stehen lassen
        teile[4] = ("da", teile[4][1] + ANIM_DAUER_MS[0] - laenge)
        laenge = ANIM_DAUER_MS[0]
    abschnitte, t = [], 0
    for phase, x in teile:
        abschnitte.append((t, x, phase))
        t += x
    standbild = abschnitte[4][0] + abschnitte[4][1] // 2
    return abschnitte, laenge, standbild


def phase_bei(abschnitte, t):
    for beginn, dauer, phase in abschnitte:
        if t < beginn + dauer:
            return phase, t - beginn
    return abschnitte[-1][2], abschnitte[-1][1]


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


# Einzelbilder: alle Animationen der Seite anhalten (Laufband, Übergänge), dann je Bild die Keyframes des Bausteins mit
# der Web Animations API an genau diesen Zeitpunkt setzen – dieselben Keyframes und dasselbe Easing wie in www/seite.js
ANIM_JS = r"""((id, P, TAKT) => {
  const d = document.querySelector(`[data-id="${id}"]`);
  if (!d) return false;
  // alles andere anhalten: Timer der Seite (Playlist, Uhr, Datenabruf), Videos, CSS-Animationen (Laufband). Virtuelle
  // Zeit von Chromium (Emulation.setVirtualTimePolicy) ginge auch, dann hängt aber Page.captureScreenshot.
  const letzte = setTimeout(() => {}, 0);
  for (let i = 0; i <= letzte; i++) { clearTimeout(i); clearInterval(i); }
  for (const v of document.querySelectorAll("video")) v.pause();
  for (const a of document.getAnimations()) a.pause();
  // Seit 0.91: requestAnimationFrame läuft nur noch auf Befehl mit fester Uhr – die Teilchen (www/partikel.js) rechnen so je
  // Einzelbild genau dieselben Schritte wie bei 60 Bildern/s, ohne dass echte Zeit vergeht
  const warte = new Map(); let nr = 0, uhr = 0;
  window.requestAnimationFrame = (f) => { warte.set(++nr, f); return nr; };
  window.cancelAnimationFrame = (i) => { warte.delete(i); };
  const takt = (ms) => { for (let s = 0; s < ms - 0.01; s += TAKT) { uhr += TAKT; const jetzt = [...warte.values()]; warte.clear(); for (const f of jetzt) f(uhr); } };
  let lauf = null, art = null, vorher = 0, schneeNeu = false;
  window.__hbBild = (phase, t, gesamt) => {
    if (phase !== art || !lauf) {                    // neuer Abschnitt: eine Animation für den ganzen Abschnitt
      if (lauf) { lauf.cancel(); lauf = null; }
      art = phase;
      const a = P[phase];
      if (a) {
        lauf = d.animate(a.keyframes, { duration: a.dauer_ms, easing: a.easing || "ease", fill: "both" }); lauf.pause();
        if (a.partikel && window.Partikel)            // wie animStarten in www/seite.js (gleicher Startwert)
          Partikel.starten({ art: a.partikel.art, quelle: a.partikel.quelle, menge: a.partikel.menge, ziel: d, anim: lauf, samen: id + ":" + a.effekt });
      }
    }
    d.classList.remove("versteckt");
    d.style.visibility = phase === "weg" ? "hidden" : "";
    if (lauf) lauf.currentTime = t;
    if (gesamt === undefined) { if (window.Partikel) Partikel.alleStoppen(); vorher = 0; schneeNeu = true; }   // Ruhebild ohne Teilchen
    else {
      // seit 0.95: Schneefall des Layouts gehört zur Aufnahme – nach dem Ruhebild neu starten (wie schnee() in www/seite.js)
      // (alleStoppen beendet auch den Schnee, schneeQ in www/seite.js bleibt aber gesetzt – daher eigener Merker)
      if (schneeNeu && typeof schnee === "function" && daten && daten.layout && daten.layout.schneefall) {
        schneeQ = null; schneeStufe = ""; schnee(daten.layout);
      }
      schneeNeu = false;
      takt(Math.max(0, gesamt - vorher)); vorher = gesamt;
    }
    // Videos im Baustein (Stimmung): an den Zeitpunkt der Schleife springen und warten, bis das Bild da ist
    const vs = [...d.querySelectorAll("video")].filter((v) => v.duration > 0);
    return Promise.all(vs.map((v) => new Promise((ok) => {
      const z = ((gesamt || 0) / 1000) % v.duration;
      if (Math.abs(v.currentTime - z) < 0.001) return ok(true);
      v.addEventListener("seeked", () => ok(true), { once: true }); v.currentTime = z; setTimeout(() => ok(false), 3000);
    }))).then(() => true);
  };
  // Seit 0.93: Video im Baustein für die Kontrollfotos vorher/nachher ausblenden – es gehört zur Animation, und nach dem
  // Sprung vom Ende der Schleife zurück auf 0 zeigt Chromium im Foto oft noch das alte Bild
  window.__hbVideo = (an) => { for (const v of d.querySelectorAll("video")) v.style.visibility = an ? "" : "hidden"; };
  return true;
})"""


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


def einspielen(d, basis, sprache, zone, effekte=None):
    """Beispieldaten auf der Testinstanz einspielen -> (Layout-Kennung, Kanal-Kennung). effekte: {art: Effekt} für den
    Baustein „animation_element“ (normale Layout-Einstellung, geprüft wie im Designer)."""
    sys.path.insert(0, "/opt/signagecast/app")
    import layouts as L
    import mcp

    def bild(rel):
        art = "image/png" if rel.endswith(".png") else "image/jpeg"
        return api("/api/bilder", {"daten": f"data:{art};base64," + base64.b64encode(open(os.path.join(basis, rel), "rb").read()).decode()})["bild"]
    logo = bild(d["logo"]) if d.get("logo") else ""   # seit 0.93 optional (Wohnzimmer: kein Logo)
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
        if isinstance(el.get("optionen", {}).get("text"), dict):   # seit 0.91: Text je Sprache
            el["optionen"]["text"] = el["optionen"]["text"][sprache]
        v["elemente"].append(el)
    if effekte:                                   # seit 2026-12-09: Animationen am Baustein, wie im Designer gesetzt
        A = _animationen()
        el = next((x for x in v["elemente"] if x["id"] == d.get("animation_element")), None)
        if not el:
            raise SystemExit("Beispieldaten ohne gültiges „animation_element“")
        el["animationen"] = [A.pruefe_animation({"typ": t, "effekt": e["id"], "dauer_ms": e["dauer_ms"], "wiederholung": 1})
                             for t, e in effekte.items()]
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

    def foto(self, pfad=None):
        b = base64.b64decode(self.s.rufen("Page.captureScreenshot", format="png")["data"])
        if pfad:
            with open(pfad, "wb") as f:
                f.write(b)
        return b


    def ende(self):
        self.cr.terminate()
        try:
            self.cr.wait(15)
        except subprocess.TimeoutExpired:
            self.cr.kill()
        self.profil.cleanup()


def kontrollfoto(c):
    """Foto für den Vergleich vorher/nachher: alles außer dem Video im animierten Baustein (seit 0.93)."""
    c.s.js("__hbVideo(false)")
    try:
        return c.foto()
    finally:
        c.s.js("__hbVideo(true)")


def bilder_aufnehmen(c, element, effekte, ausgabe):
    """Die Schleife Bild für Bild nach <ausgabe>-bilder/ (PNG, 1920×1080), Standbild nach <ausgabe>. Vorher und nachher
    dasselbe Bild „stehen“: unterscheiden sie sich, hat sich sonst etwas bewegt (Uhr, Daten) – dann neu (höchstens 3×)."""
    import shutil
    abschnitte, laenge, standbild = zeitplan(effekte)
    p = {t: dict({k: e[k] for k in ("keyframes", "dauer_ms", "easing")}, effekt=e["id"], partikel=e.get("partikel")) for t, e in effekte.items()}
    if not c.s.js(f"{ANIM_JS}({json.dumps(element)}, {json.dumps(p)}, {ANIM_TAKT_MS})"):
        raise SystemExit(f"Baustein {element} nicht auf der Seite")
    n = round(laenge * ANIM_FPS / 1000)
    # seit 0.95: mit Schneefall K − 1 Bilder mehr aufnehmen (für das Überblenden in animieren)
    k = ANIM_UEBERBLENDEN if c.s.js("!!(daten && daten.layout && daten.layout.schneefall)") else 0
    ordner = ausgabe + "-bilder"
    for versuch in range(3):
        shutil.rmtree(ordner, ignore_errors=True)
        os.makedirs(ordner)
        while not 1 <= time.localtime().tm_sec <= 3:      # Uhr der Seite springt erst in knapp einer Minute
            time.sleep(0.2)
        c.s.js(f"__hbBild('da', 0)")
        vorher, beginn = kontrollfoto(c), time.time()
        for i in range(n + max(0, k - 1)):
            phase, t = phase_bei(abschnitte, i * 1000 / ANIM_FPS)
            c.s.js(f"__hbBild({json.dumps(phase)}, {t}, {i * 1000 / ANIM_FPS})")
            c.foto(os.path.join(ordner, f"{i:04d}.png"))
        c.s.js(f"__hbBild('da', 0)")
        nachher = kontrollfoto(c)
        if nachher == vorher:
            break
        for name, png in (("vorher", vorher), ("nachher", nachher)):   # zum Nachsehen, was sich bewegt hat
            with open(f"{ordner}-{name}.png", "wb") as f:
                f.write(png)
        print(f"Versuch {versuch + 1}: außerhalb der Animation hat sich etwas geändert ({time.time() - beginn:.0f} s) – neu")
    else:
        raise SystemExit("Einzelbilder nicht ruhig zu bekommen")
    i = round(standbild * ANIM_FPS / 1000)
    shutil.copy(os.path.join(ordner, f"{i:04d}.png"), ausgabe)
    return {"fps": ANIM_FPS, "bilder": n, "ueberblenden": k, "laenge_ms": laenge, "standbild": i, "element": element,
            "effekte": {t: e["id"] for t, e in effekte.items()}, "aufnahme_s": round(time.time() - beginn)}


VORHER = "/root/hauptbild-vorher.json"             # Einstellungen der Testinstanz vor der Aufnahme (bis sie zurück sind)


def aufnehmen(datei, sprache, ausgabe, editor=False, effekte=None):
    basis = os.path.dirname(os.path.abspath(datei))
    d = json.load(open(datei))
    if effekte:                                    # „a,b,c“ -> {art: Effekt}
        A = _animationen()
        effekte = dict(zip(ANIM_TYPEN, (A.EFFEKTE[k] for k in effekte.split(","))))
        effekte = {t: dict(e, dauer_ms=dauer_im_bild(e)) for t, e in effekte.items()}   # Baustein und Aufnahme gleich lang
        if [e["typ"] for e in effekte.values()] != list(ANIM_TYPEN):
            raise SystemExit("Effekte in der Reihenfolge erscheinen,betonung,verschwinden angeben")
    # Tag simulieren: Die Uhr auf dem Bildschirm ist echt. Ist es hier nicht Tag, bekommt die Testinstanz für die Aufnahme
    # eine Zeitzone, in der es gerade Vormittag ist (vorhandene Einstellung „Zeitzone“, nichts wird nachbearbeitet)
    zone = tag_zone()
    import signal
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("abgebrochen (SIGTERM)"))    # auch dann zurückstellen (finally)
    if os.path.isfile(VORHER):                     # letzter Lauf hart abgebrochen: zuerst dessen Stand zurückspielen
        api("/api/einstellungen", json.load(open(VORHER)))
        os.remove(VORHER)
        print("Einstellungen des abgebrochenen Laufs zurückgespielt")
    vorher = api("/api/einstellungen")["einstellungen"]
    with open(VORHER, "w") as f:
        json.dump(vorher, f)
    konto, google_weg = None, None
    if d.get("google"):
        if (vorher.get("google") or {}).get("gesetzt"):
            raise SystemExit("Auf dieser Instanz ist ein Google-Schlüssel gespeichert – für die Aufnahme nur eine Testinstanz ohne")
        google_weg = google_attrappe(d["google"], sprache)
    try:
        lid, tv = einspielen(d, basis, sprache, zone, effekte)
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
                if effekte:
                    info["animation"] = bilder_aufnehmen(c, d["animation_element"], effekte, ausgabe)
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
            if not (effekte and not editor):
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
        os.remove(VORHER)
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


def _tv_rahmen(pfad):
    """Rahmen des Fernsehers im fertigen Bild aus <version>-pruefung.json daneben (für readme.sh/pruefen)."""
    name = os.path.basename(pfad)
    version, sprache = name.split("-")[0], name.split("-")[1].split(".")[0]
    j = os.path.join(os.path.dirname(os.path.abspath(pfad)), f"{version}-pruefung.json")
    return (json.load(open(j)).get(sprache) or {}).get("tv_rahmen") if os.path.isfile(j) else None


def webp_zeiten(pfad):
    """Dauer je Bild und Schleifenzahl direkt aus den RIFF-Blöcken (ANIM/ANMF) – Pillow liefert die Dauer nicht."""
    d = open(pfad, "rb").read()
    if d[:4] != b"RIFF" or d[8:12] != b"WEBP":
        return [], None
    zeiten, schleifen, i = [], None, 12
    while i + 8 <= len(d):
        art, n = d[i:i + 4], int.from_bytes(d[i + 4:i + 8], "little")
        if art == b"ANIM":
            schleifen = int.from_bytes(d[i + 12:i + 14], "little")
        elif art == b"ANMF":
            zeiten.append(int.from_bytes(d[i + 20:i + 23], "little"))
        i += 8 + n + (n & 1)
    return zeiten, schleifen


def pruefen_animation(pfad, rahmen):
    """Animiertes WebP: Länge, Schleife, Bewegung nur im Fernseher, Raum ruhig, nahtlos, jedes Bild hell genug."""
    from PIL import Image, ImageChops, ImageDraw, ImageSequence, ImageStat
    im = Image.open(pfad)
    bilder = [f.convert("RGB").resize((320, 180)) for f in ImageSequence.Iterator(im)]
    zeiten, schleifen = webp_zeiten(pfad)
    dauer = sum(zeiten)
    grau = [b.convert("L") for b in bilder]
    werte = {"bilder": len(bilder), "dauer_ms": dauer, "schleife": schleifen == 0}
    fehler = []
    if len(bilder) < 2:
        return dict(werte, fehler=["WebP ist nicht animiert"])
    if not ANIM_DAUER_MS[0] - 100 <= dauer <= ANIM_DAUER_MS[1] + 100:
        fehler.append(f"Schleife {dauer} ms (soll {ANIM_DAUER_MS[0]}–{ANIM_DAUER_MS[1]} ms)")
    if not werte["schleife"]:
        fehler.append("läuft nicht endlos")
    hell = [ImageStat.Stat(g).mean[0] for g in grau]
    werte["helligkeit_min"] = round(min(hell), 1)
    if min(hell) < MIN_HELLIGKEIT:
        fehler.append("ein Bild der Animation ist zu dunkel")
    mx, mn = grau[0], grau[0]
    for g in grau[1:]:
        mx, mn = ImageChops.lighter(mx, g), ImageChops.darker(mn, g)
    bewegt = ImageChops.subtract(mx, mn).point(lambda v: 255 if v > 24 else 0)
    aussen = Image.new("L", (320, 180), 255)
    if rahmen:
        x0, y0, x1, y1 = (round(v * 320 / BREITE) for v in rahmen)
        ImageDraw.Draw(aussen).rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), fill=0)
    anteil_aussen = ImageStat.Stat(aussen).mean[0] / 255
    werte["bewegung"] = round(ImageStat.Stat(bewegt).mean[0] / 255, 4)
    if werte["bewegung"] < ANIM_BEWEGUNG:
        fehler.append("keine sichtbare Animation auf dem Bildschirm")
    if rahmen:
        werte["bewegung_aussen"] = round(ImageStat.Stat(ImageChops.multiply(bewegt, aussen)).mean[0] / 255, 4)
        ruhe = max(ImageStat.Stat(ImageChops.multiply(ImageChops.difference(g, grau[0]), aussen)).mean[0] / anteil_aussen
                   for g in grau)
        werte["ruhe_aussen"] = round(ruhe, 2)
        if werte["bewegung_aussen"] > 0.0005 or ruhe > ANIM_RUHE:
            fehler.append("außerhalb des Fernsehers bewegt sich etwas")
    else:
        fehler.append("Rahmen des Fernsehers unbekannt (pruefung.json)")
    naht = ImageChops.difference(grau[0], grau[-1]).point(lambda v: 255 if v > 24 else 0)
    werte["naht"] = round(ImageStat.Stat(naht).mean[0] / 255, 4)
    if werte["naht"] > ANIM_NAHT:
        fehler.append("Schleife nicht nahtlos (erstes und letztes Bild verschieden)")
    werte["fehler"] = fehler
    return werte


def pruefen_bild(pfad, werte_mess=None, alt=None):
    """Bildwerte (Größe, Format, Helligkeit, Sättigung) plus die Messwerte der Montage (Anteil, Vergrößerung, Schrift).
    Ein WebP ist seit 2026-12-09 das animierte Hauptbild: dann zusätzlich pruefen_animation, Grenze 3 MB."""
    from PIL import Image
    im = Image.open(pfad)
    animiert = pfad.endswith(".webp")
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
    if animiert:
        if werte["format"] != "WEBP" or werte["kb"] > ANIM_MAX_KB:
            fehler.append(f"{werte['format']} {werte['kb']} KB (Animation höchstens {ANIM_MAX_KB} KB)")
        a = pruefen_animation(pfad, (werte_mess or {}).get("tv_rahmen") or _tv_rahmen(pfad))
        fehler += a.pop("fehler")
        werte["animation"] = a
    elif werte["format"] != "JPEG" or werte["kb"] >= MAX_KB:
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


def einrichtung(screenshot, konsole, schrift_px):
    """Den Einrichtungs-Bildschirm in die Schleife setzen: Programm – Verschwinden – QR-Codes – Erscheinen – Betonung –
    Programm. Alle drei Effekte bleiben, zusammen genau 8 s; erstes und letztes Bild sind das Standbild (nahtlos)."""
    import shutil
    from PIL import Image
    info = json.load(open(screenshot + ".json"))
    anim = info["animation"]
    if anim.get("einrichtung") or anim["ueberblenden"]:
        raise SystemExit("schon eingesetzt oder Aufnahme mit Schneefall")
    A = _animationen()
    abschnitte, _, _ = zeitplan({t: A.EFFEKTE[e] for t, e in anim["effekte"].items()})
    ordner = screenshot + "-bilder"
    alle = [Image.open(os.path.join(ordner, n)).convert("RGB") for n in sorted(os.listdir(ordner))]
    qr, steht = Image.open(konsole).convert("RGB"), alle[anim["standbild"]]
    if qr.size != steht.size:
        raise SystemExit("Bildschirmfoto der Einrichtung hat eine andere Größe")
    teil = {}                                        # Einzelbilder je Effekt
    for beginn, dauer, phase in abschnitte:
        if phase in ANIM_TYPEN:
            teil[phase] = [b for i, b in enumerate(alle) if beginn <= i * 1000 / ANIM_FPS < beginn + dauer]
    leer = alle[0]                                   # harter Wechsel wie am Gerät (weich bliebe im WebP ein Schatten stehen)
    vorn = [steht] * 10 + teil["verschwinden"] + [leer]
    hinten = [leer] * 2 + teil["erscheinen"] + [steht] * 5 + teil["betonung"] + [steht] * 8
    n = ANIM_DAUER_MS[1] * ANIM_FPS // 1000 - len(vorn) - len(hinten)
    if n < 2 * ANIM_FPS:
        raise SystemExit(f"Einrichtung nur {n / ANIM_FPS:.1f} s zu sehen")
    neu = vorn + [qr] * n + hinten
    shutil.rmtree(ordner)
    os.makedirs(ordner)
    for i, b in enumerate(neu):
        b.save(os.path.join(ordner, f"{i:04d}.png"), compress_level=1)
    anim.update(bilder=len(neu), laenge_ms=round(len(neu) * 1000 / ANIM_FPS), standbild=0, einrichtung=True)
    info["kleinste_schrift_px"] = min(info["kleinste_schrift_px"], float(schrift_px))
    with open(screenshot + ".json", "w") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print(f"{len(neu)} Bilder, Einrichtung {n / ANIM_FPS:.1f} s")


def montieren(screenshot, raum_json, version, sprache, ordner):
    """Zuerst das Raumfoto zuschneiden und auf 1600×900 bringen (höchstens 1,25-fach vergrößert), dann den Screenshot in
    voller Zielauflösung perspektivisch einsetzen (2-fach gerechnet, dann verkleinert: scharf und mit glatten Kanten)."""
    from PIL import Image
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
        v = _montage(foto, aus, e_ziel, bild.size, raum.get("vorne") or ())(bild)
        pfad = os.path.join(ordner, f"{version}-{sprache}-variante{nr}-{name}.jpg")
        for qual in (88, 85, 82, 78, 74, 70):
            v.save(pfad, "JPEG", quality=qual, optimize=True, progressive=True)
            if os.path.getsize(pfad) < MAX_KB * 1024:
                break
        mess = {"bildschirm_anteil": round(anteil, 3), "tv_rahmen": [round(min(x for x, _ in e_ziel)), round(min(y for _, y in e_ziel)),
                                                                       round(max(x for x, _ in e_ziel)), round(max(y for _, y in e_ziel))], "vergroesserung": round(massstab, 3),
                "groesste_schrift_prozent": round(100 * info["groesste_schrift_px"] * tv_hoehe / bild.height / HOEHE, 2),
                "kleinste_schrift_prozent": round(100 * info["kleinste_schrift_px"] * tv_hoehe / bild.height / HOEHE, 2),
                "verzerrung_prozent": round(100 * verzerrung(e_ziel, bild.width, bild.height), 3)}
        w = pruefen_bild(pfad, mess, raum.get("alt"))
        w.update(variante=nr, name=name, datei=pfad, ausschnitt=aus, e_ziel=e_ziel)
        ergebnisse.append(w)
    # bevorzugt die mittlere Variante (Raum gut erkennbar, Bildschirm gut lesbar – Entscheidung 2026-12-03); besteht sie
    # nicht, die bestandene mit dem größten Bildschirmanteil
    ok = [w for w in ergebnisse if not w["fehler"]]
    beste = next((w for w in ok if w["name"] == raum.get("bevorzugt", "mittel")), None) or \
        max(ok, key=lambda w: (w["bildschirm_anteil"], w["helligkeit"]), default=None)
    # seit 2026-12-09: die beste Variante zusätzlich als animiertes WebP (Einzelbilder aus der Aufnahme)
    if beste and info.get("animation"):
        beste["animiert"] = animieren(screenshot + "-bilder", info["animation"], foto, beste, bild.size, raum.get("vorne") or (),
                                      os.path.join(ordner, f"{version}-{sprache}-animiert.webp"))
        if beste["animiert"]["fehler"]:
            beste["fehler"] = beste["fehler"] + beste["animiert"]["fehler"]
            beste = None
    bericht = {"varianten": ergebnisse, "beste": beste and beste["datei"], "aufnahme": info,
               "raum": raum["foto"], "ecken": raum["ecken"]}
    with open(os.path.join(ordner, f"{version}-{sprache}-pruefung.json"), "w") as f:
        json.dump(bericht, f, ensure_ascii=False, indent=1)
    print(json.dumps(bericht, ensure_ascii=False, indent=1))
    return 0 if beste else 1


def _montage(foto, aus, e_ziel, groesse, vorne=()):
    """Raum zuschneiden (2-fach gerechnet) und eine Funktion liefern, die einen Screenshot einsetzt -> 1600×900.
    vorne (seit 0.91): Vielecke im Foto, die vor dem Bildschirm stehen (z. B. eine Lampe) – dort bleibt das Foto."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    x0, y0, x1, y1 = aus
    q = 2
    raumbild = foto.crop((x0, y0, x1, y1)).resize((BREITE * q, HOEHE * q), Image.LANCZOS)
    quelle = [(0, 0), (groesse[0], 0), (groesse[0], groesse[1]), (0, groesse[1])]
    kq = _koeffizienten([(x * q, y * q) for x, y in e_ziel], quelle)
    maske = Image.new("L", groesse, 255).transform(raumbild.size, Image.PERSPECTIVE, kq, Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.6 * q))
    if vorne:
        s = BREITE * q / (x1 - x0)
        davor = Image.new("L", raumbild.size, 0)
        for vieleck in vorne:
            ImageDraw.Draw(davor).polygon([((x - x0) * s, (y - y0) * s) for x, y in vieleck], fill=255)
        maske = ImageChops.subtract(maske, davor.filter(ImageFilter.GaussianBlur(0.8 * q)))
    # ein Hauch Spiegelung (Glas) – aus dem stark weichgezeichneten Raum: Im echten Foto steht in der Bildfläche der alte
    # Inhalt (fremde Texte, Logos); scharf würde er durchscheinen (Abschnitt 8: keine fremden Inhalte, seit 0.88)
    glanz = raumbild.resize((BREITE // 16, HOEHE // 16), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)).resize(raumbild.size, Image.BILINEAR)

    def einsetzen(bild):
        flaeche = bild.transform(raumbild.size, Image.PERSPECTIVE, kq, Image.BICUBIC)
        flaeche = Image.blend(flaeche, ImageChops.screen(flaeche, glanz), 0.10)
        r = raumbild.copy()
        r.paste(flaeche, (0, 0), maske)
        return r.resize((BREITE, HOEHE), Image.LANCZOS)
    return einsetzen


def animieren(ordner_bilder, anim, foto, variante, groesse, vorne, pfad):
    """Jedes Einzelbild wie das Standbild in denselben Ausschnitt einsetzen, als animiertes WebP speichern (endlos,
    höchstens 3 MB: Qualität schrittweise senken) und prüfen."""
    from PIL import Image
    einsetzen = _montage(foto, variante["ausschnitt"], variante["e_ziel"], groesse, vorne)
    namen = sorted(n for n in os.listdir(ordner_bilder) if n.endswith(".png"))
    k = anim.get("ueberblenden", 0)
    if len(namen) != anim["bilder"] + max(0, k - 1):
        raise SystemExit(f"{len(namen)} Einzelbilder statt {anim['bilder'] + max(0, k - 1)}")
    bilder = [einsetzen(Image.open(os.path.join(ordner_bilder, n)).convert("RGB")) for n in namen]
    if k:                                         # seit 0.95 (Schneefall): Bild i < k = Mischung aus Bild i und Bild i + n − 1,
        n = anim["bilder"]                        # Bild 0 ist damit genau das letzte (n − 1); dort ist der Baustein unsichtbar
        bilder = [Image.blend(bilder[i + n - 1], bilder[i], i / k) for i in range(k)] + bilder[k:n]
    ms = round(1000 / anim["fps"])
    # seit 0.96: zuletzt gründlicher packen (method 6 – langsamer, gleiche Qualität), erst dann weiter senken
    for qual, meth in ((82, 4), (75, 4), (68, 4), (60, 4), (52, 4), (52, 6), (45, 6)):
        bilder[0].save(pfad, "WEBP", save_all=True, append_images=bilder[1:], duration=ms, loop=0, quality=qual, method=meth)
        if os.path.getsize(pfad) <= ANIM_MAX_KB * 1024:
            break
    w = pruefen_bild(pfad, {"tv_rahmen": variante["tv_rahmen"]})
    w.update(datei=pfad, qualitaet=qual, effekte=anim["effekte"])
    return w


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
        if not w.get("animiert"):
            raise SystemExit(f"{sprache}: kein animiertes Hauptbild (seit 2026-12-09 Pflicht)")
        shutil.copy(w["animiert"]["datei"], os.path.join(ziel, f"{version}-{sprache}.webp"))
        werte[sprache] = {k: w[k] for k in ("name", "bildschirm_anteil", "vergroesserung", "groesste_schrift_prozent",
                                            "kleinste_schrift_prozent", "verzerrung_prozent", "helligkeit", "saettigung", "kb", "fehler")}
        werte[sprache]["raum"] = b["raum"]
        werte[sprache]["tv_rahmen"] = w["tv_rahmen"]
        werte[sprache]["animation"] = w["animiert"]["effekte"]
        werte[sprache]["animiert"] = {k: w["animiert"][k] for k in ("kb", "qualitaet")}
        werte[sprache]["animiert"].update(w["animiert"]["animation"])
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
    if a[:1] == ["aufnehmen"] and len(a) in (4, 5):
        sys.exit(aufnehmen(a[1], a[2], a[3], effekte=a[4] if len(a) == 5 else None))
    if a[:1] == ["auslosen"] and len(a) == 3:
        print(auslosen(a[1], a[2]))
        sys.exit(0)
    if a[:1] == ["editor"] and len(a) == 4:
        sys.exit(aufnehmen(a[1], a[2], a[3], editor=True))
    if a[:1] == ["einrichtung"] and len(a) == 4:
        sys.exit(einrichtung(*a[1:]))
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
