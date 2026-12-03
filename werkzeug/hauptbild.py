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
#   pruefen    – nur die Qualitätsprüfung für ein fertiges Bild (Werte als JSON).
#       python3 hauptbild.py pruefen <bild.jpg>
import base64, json, os, socket, struct, subprocess, sys, tempfile, time, urllib.request

# Grenzen der Qualitätsprüfung (Abschnitt 8)
MIN_HELLIGKEIT = 95          # mittlere Luminanz 0–255
MAX_DUNKEL = 0.30            # Anteil Pixel mit Luminanz < 40
MIN_SAETTIGUNG = 20          # mittlere Sättigung 0–255 (HSV); helle Praxisräume sind von Natur aus blass
MIN_SCHRIFT = 0.02           # größte Schrift der Vorlage ≥ 2 % der Bildhöhe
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
  let groesste = 0;
  for (const e of document.querySelectorAll("body *")) {
    if (!sichtbar(e)) continue;
    const t = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join("");
    if (t) groesste = Math.max(groesste, parseFloat(getComputedStyle(e).fontSize) || 0);
  }
  const text = document.body.innerText;
  const probleme = [];
  if ([...document.querySelectorAll(".platzhalter")].some(sichtbar)) probleme.push("Platzhalter sichtbar");
  if (/keine Verbindung|no connection|Fehler|error|Lorem ipsum/i.test(text)) probleme.push("Fehler- oder Platzhaltertext");
  if ([...document.querySelectorAll("iframe")].some((f) => sichtbar(f) && /youtube/.test(f.src))) probleme.push("YouTube auf dem Bildschirm");
  const bilder = [...document.images].filter(sichtbar);
  if (bilder.some((b) => !b.complete || !b.naturalWidth)) probleme.push("Bild nicht geladen");
  return {groesste_schrift_px: groesste, probleme, bilder: bilder.length};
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
    e["zeit"] = dict(e.get("zeit") or {}, zeitzone=zone)
    v = json.loads(json.dumps(next(x for x in L.vorlagen(sprache) if x["id"] == d["vorlage"])))
    lid = "hb" + d["vorlage"][:10]
    v.update(id=lid, name={"de": "Wartezimmer", "en": "Waiting room"}[sprache])
    texte = iter(d["texte"][sprache])
    for el in v["elemente"]:
        if el["typ"] == "logo":
            el["optionen"]["bild"] = logo
        elif el["typ"] == "text":
            el["optionen"]["text"] = next(texte, el["optionen"]["text"])
    if hg:                                        # Jahreszeit über den Hintergrund der Vorlage (Abschnitt 8)
        v["hintergrund"].update(art="bild", bild=hg)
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
    konto = None
    try:
        lid, tv = einspielen(d, basis, sprache, zone)
        time.sleep(20)
        c = Chromium(sprache)
        try:
            if not editor:
                c.s.rufen("Emulation.setDeviceMetricsOverride", width=1920, height=1080, deviceScaleFactor=1, mobile=False)
                c.s.rufen("Page.navigate", url=f"http://127.0.0.1:8080/?tv={tv}")
                time.sleep(45)                     # Seite, Wetter, Medien und Übergänge zur Ruhe kommen lassen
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
        api("/api/einstellungen", vorher)        # Testinstanz wie vorher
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
    """Größte Abweichung der Bildschirm-Ecken nach der Abbildung, bezogen auf die Breite des Fernsehers."""
    quelle = [(0, 0), (breite, 0), (breite, hoehe), (0, hoehe)]
    k = _koeffizienten(ecken, quelle)
    tvb = max(abs(ecken[1][0] - ecken[0][0]), abs(ecken[2][0] - ecken[3][0]), 1)
    return max(((u - q[0]) ** 2 + (v - q[1]) ** 2) ** 0.5 / breite for (u, v), q in
               zip((_abbilden(k, *e) for e in ecken), quelle)) * breite / tvb


def pruefen_bild(pfad, schrift_anteil=None, alt=None, verz=None):
    from PIL import Image
    im = Image.open(pfad)
    w, h = im.size
    klein = im.convert("RGB").resize((320, 180))
    lum = list(klein.convert("L").getdata())
    sat = [p[1] for p in klein.convert("HSV").getdata()]
    werte = {"breite": w, "hoehe": h, "kb": round(os.path.getsize(pfad) / 1024), "format": im.format,
             "helligkeit": round(sum(lum) / len(lum), 1), "dunkel_anteil": round(sum(1 for x in lum if x < 40) / len(lum), 3),
             "saettigung": round(sum(sat) / len(sat), 1)}
    if schrift_anteil is not None:
        werte["schrift_prozent"] = round(100 * schrift_anteil, 2)
    if verz is not None:
        werte["verzerrung_prozent"] = round(100 * verz, 3)
    fehler = []
    if (w, h) != (BREITE, HOEHE):
        fehler.append(f"Größe {w}×{h} statt {BREITE}×{HOEHE}")
    if werte["format"] not in ("JPEG", "WEBP") or werte["kb"] >= MAX_KB:
        fehler.append(f"{werte['format']} {werte['kb']} KB")
    if werte["helligkeit"] < MIN_HELLIGKEIT or werte["dunkel_anteil"] > MAX_DUNKEL:
        fehler.append("zu dunkel")
    if werte["saettigung"] < MIN_SAETTIGUNG:
        fehler.append("zu blass")
    if schrift_anteil is not None and schrift_anteil < MIN_SCHRIFT:
        fehler.append("Schrift bei halber Größe nicht lesbar")
    if verz is not None and verz > MAX_VERZERRUNG:
        fehler.append("Verzerrung an den Ecken")
    if alt is not None and not all(len((alt.get(s) or "").split()) >= 5 for s in ("de", "en")):
        fehler.append("Alternativtext DE/EN fehlt")
    werte["fehler"] = fehler
    return werte


def montieren(screenshot, raum_json, version, sprache, ordner):
    from PIL import Image, ImageChops, ImageFilter
    raum = json.load(open(raum_json))
    basis = os.path.dirname(os.path.abspath(raum_json))
    foto = Image.open(os.path.join(basis, raum["foto"])).convert("RGB")
    bild = Image.open(screenshot).convert("RGB")
    info = json.load(open(screenshot + ".json"))
    if info["probleme"]:
        raise SystemExit(f"Aufnahme ungeeignet: {info['probleme']}")
    ecken = [tuple(e) for e in raum["ecken"]]          # Bildschirmfläche: oben links, oben rechts, unten rechts, unten links
    # Rand der Aufnahme prüfen: die TV-Seite füllt 1920×1080 ganz (kein schwarzer oder weißer Rahmen)
    for kante in (bild.crop((0, 0, bild.width, 2)), bild.crop((0, bild.height - 2, bild.width, bild.height)),
                  bild.crop((0, 0, 2, bild.height)), bild.crop((bild.width - 2, 0, bild.width, bild.height))):
        if kante.convert("L").getextrema()[1] < 12:
            raise SystemExit("Aufnahme hat einen schwarzen Rand")
    k = _koeffizienten(ecken, [(0, 0), (bild.width, 0), (bild.width, bild.height), (0, bild.height)])
    gross = 3                                          # 3-fach rechnen, dann verkleinern: glatte Kanten
    F = foto.resize((foto.width * gross, foto.height * gross), Image.LANCZOS)
    kg = _koeffizienten([(x * gross, y * gross) for x, y in ecken], [(0, 0), (bild.width, 0), (bild.width, bild.height), (0, bild.height)])
    flaeche = bild.transform(F.size, Image.PERSPECTIVE, kg, Image.BICUBIC)
    maske = Image.new("L", bild.size, 255).transform(F.size, Image.PERSPECTIVE, kg, Image.BICUBIC)
    # leuchtender Bildschirm, ein Hauch der echten Spiegelungen des Fotos (wirkt wie Glas)
    flaeche = Image.blend(flaeche, ImageChops.screen(flaeche, F), 0.10)
    F.paste(flaeche, (0, 0), maske.filter(ImageFilter.GaussianBlur(0.6 * gross)))
    zimmer = F.resize(foto.size, Image.LANCZOS)
    hoehe_tv = ((ecken[3][1] - ecken[0][1]) + (ecken[2][1] - ecken[1][1])) / 2
    verz = verzerrung(ecken, bild.width, bild.height)
    os.makedirs(ordner, exist_ok=True)
    ergebnisse = []
    for nr, (name, aus) in enumerate(raum["ausschnitte"].items(), 1):
        x0, y0, x1, y1 = aus
        if abs((x1 - x0) / (y1 - y0) - 16 / 9) > 0.01:
            raise SystemExit(f"Ausschnitt {name} ist nicht 16:9")
        v = zimmer.crop((x0, y0, x1, y1)).resize((BREITE, HOEHE), Image.LANCZOS)
        pfad = os.path.join(ordner, f"{version}-{sprache}-variante{nr}-{name}.jpg")
        for q in (86, 82, 78, 74, 70):
            v.save(pfad, "JPEG", quality=q, optimize=True, progressive=True)
            if os.path.getsize(pfad) < MAX_KB * 1024:
                break
        # größte Schrift der Vorlage im fertigen Bild: px auf der Seite × (Fernsehhöhe / 1080) × Verkleinerung
        anteil = info["groesste_schrift_px"] * (hoehe_tv / bild.height) * (HOEHE / (y1 - y0)) / HOEHE
        w = pruefen_bild(pfad, anteil, raum.get("alt"), verz)
        w.update(variante=nr, name=name, datei=pfad)
        ergebnisse.append(w)
    # bevorzugt die mittlere Variante (Raum gut erkennbar, Bildschirm gut lesbar – Entscheidung 2026-12-03); besteht sie
    # nicht, die bestandene mit der größten Schrift
    ok = [w for w in ergebnisse if not w["fehler"]]
    beste = next((w for w in ok if w["name"] == raum.get("bevorzugt", "mittel")), None) or \
        max(ok, key=lambda w: (w["schrift_prozent"], w["helligkeit"]), default=None)
    bericht = {"varianten": ergebnisse, "beste": beste and beste["datei"], "aufnahme": info,
               "raum": raum["foto"], "ecken": raum["ecken"]}
    with open(os.path.join(ordner, f"{version}-{sprache}-pruefung.json"), "w") as f:
        json.dump(bericht, f, ensure_ascii=False, indent=1)
    print(json.dumps(bericht, ensure_ascii=False, indent=1))
    return 0 if beste else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["aufnehmen"] and len(a) == 4:
        sys.exit(aufnehmen(a[1], a[2], a[3]))
    if a[:1] == ["editor"] and len(a) == 4:
        sys.exit(aufnehmen(a[1], a[2], a[3], editor=True))
    if a[:1] == ["montieren"] and len(a) == 6:
        sys.exit(montieren(*a[1:]))
    if a[:1] == ["pruefen"] and len(a) == 2:
        w = pruefen_bild(a[1])
        print(json.dumps(w, ensure_ascii=False))
        sys.exit(1 if w["fehler"] else 0)
    print(__doc__ or open(__file__).read().split("import")[0])
    sys.exit(2)
