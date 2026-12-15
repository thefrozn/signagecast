# SignageCast – Datendienst, Ding „Layouts“: Vorschau, Entwürfe, Webseite als Bild.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import base64, html, json, os, re, subprocess, threading, time, urllib.request
from streams import DATEN
import animationen as ANI
import einstellungen as E
import layouts as L
import meldung as M
import pdf as PDF
import webbild as WB


# ---------- Webseite als Bildschirmfoto (seit 0.20) ----------
WEBBILD = os.path.join(DATEN, "webbild")


def webbild_auftrag(e):
    """Baustein „Webseite“ im Modus Bild -> Auftrag für den Fotografen (Größe wie der iframe: Feld / Zoom + Ausschnitt)."""
    o = e["optionen"]
    if e["typ"] != "webseite" or o.get("modus") != "bild" or not o.get("url"):
        return None
    skala = (o.get("zoom") or 100) / 100
    gr = lambda felder, versatz: max(40, min(WB.GROESSE_MAX, round(felder * 40 / skala + versatz)))
    return {"url": o["url"], "breite": gr(e["w"], o.get("versatz_x", 0)), "hoehe": gr(e["h"], o.get("versatz_y", 0)),
            "faktor": 1, "alle_min": o.get("neu_laden_min") or 60}         # 0 = „nie“ heißt hier: stündlich


def webbild_auftraege():
    """Nur Bausteine der aktuell gezeigten Layouts laufender Fernseher."""
    e, aus = einst(), []
    for t in e["fernseher"]:
        if kette_laeuft(t["id"]):
            lay = layout_fuer(t, e["layouts"])
            jetzt = time.strftime("%Y-%m-%dT%H:%M")
            aus += [a for a in (webbild_auftrag(x) for x in lay.get("elemente", []) if x["sichtbar"] and L.im_zeitraum(x, jetzt)) if a]
    return aus


fotograf = WB.Fotograf(WEBBILD, webbild_auftraege, lambda: einst()["sprache"] or "en")


def vorschau(tv_id):
    t = fernseher(tv_id)
    if not t or not kette_laeuft(t["id"]):
        return None
    aw, ah = aufnahme_fuer(t)
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "x11grab", "-video_size", f"{aw}x{ah}", "-i", anzeige_nr(t),
                        "-frames:v", "1", "-vf", "scale=960:-1", "-f", "mjpeg", "-"], capture_output=True, timeout=15)
    return r.stdout if r.returncode == 0 and r.stdout else None


vorschau_sperre = threading.Lock()
# Live-Vorschau im Layout-Designer (seit 0.55): ungespeicherte Entwürfe, nur im Speicher, nach 30 min weg. Die TV-Seite
# holt sie mit /daten.json?entwurf=<Kennung> – angelegt werden sie nur über die Verwaltung (/api/vorschau/entwurf).
ENTWUERFE = {}
TAGESZEITEN = ("morgen", "tag", "abend", "nacht")


def entwurf_ablegen(d):
    """Entwurf prüfen (fehlertolerant wie der Import) und ablegen; gibt die Kennung zurück."""
    e = einst()
    l, _ = L.import_pruefen(d.get("layout"), (), bild_da=lambda n: os.path.exists(os.path.join(BILDER, n)),
                            quellen=[q["id"] for q in e["quellen"]], pdf_da=lambda n: bool(PDF.seiten(PDF_ORDNER, n)),
                            ordner={o["id"] for o in e["galerie"]["ordner"]})
    kennung = str(d.get("id") or "")
    if not re.fullmatch(r"[0-9a-f]{16}", kennung):
        kennung = os.urandom(8).hex()
    jetzt = time.time()
    with sperre:
        for k in [k for k, v in ENTWUERFE.items() if jetzt - v["zeit"] > 1800]:
            del ENTWUERFE[k]
        while len(ENTWUERFE) >= 20 and kennung not in ENTWUERFE:
            del ENTWUERFE[min(ENTWUERFE, key=lambda k: ENTWUERFE[k]["zeit"])]
        ENTWUERFE[kennung] = {"zeit": jetzt, "layout": l, "tageszeit": d.get("tageszeit") if d.get("tageszeit") in TAGESZEITEN else None,
                              "sprache": d.get("sprache") if d.get("sprache") in ("de", "en") else None}
    return kennung


def vorschau_bild(tv_id, layout_id="", hinweise=False):
    """TV-Seite eines Fernsehers (wahlweise mit einem bestimmten Layout) in einem kurzlebigen Headless-Chromium
    fotografieren, 960 × 540 (seit 0.39). Nur eine Aufnahme gleichzeitig, niedrige Priorität."""
    t = fernseher(tv_id) or (einst()["fernseher"][0] if not tv_id else None)
    if not t:
        raise KeyError(f"unbekannter Fernseher {tv_id}")
    if layout_id and not any(l["id"] == layout_id for l in einst()["layouts"]):
        raise KeyError(f"unbekanntes Layout {layout_id}")
    url = (f"http://127.0.0.1:{os.environ.get('SC_PORT', '8080')}/?tv={t['id']}&vorschau=1" + (f"&layout={layout_id}" if layout_id else "")
           + ("&hinweise=1" if hinweise else ""))
    ziel = os.path.join(DATEN, "vorschau-mcp.png")
    if not vorschau_sperre.acquire(timeout=60):
        raise RuntimeError("Vorschau beschäftigt")
    try:
        dom = WB.aufnehmen(url, 1920, 1080, 0.5, ziel, einst()["sprache"] or "en", dom=hinweise)
        bild = open(ziel, "rb").read()
        try:                                      # seit 0.89: nichts auf der Platte lassen (z. B. Google-Bewertungen im Bild)
            os.remove(ziel)
        except OSError:
            pass
        if not hinweise:
            return bild
        # seit 0.60: Lesbarkeit aus der gezeichneten Seite (www/hinweise.js) und Geometrie aus dem Layout
        m = re.search(r'<script type="application/json" id="sc-hinweise">(.*?)</script>', dom or "", re.S)
        try:
            gemessen = json.loads(html.unescape(m.group(1))) if m else None
        except ValueError:
            gemessen = None
        if layout_id:
            lay = next((l for l in einst()["layouts"] if l["id"] == layout_id), {"elemente": []})
        else:                                     # das wirksame, wie fotografiert (Vorrang, Zeitplan …; Audit B15)
            lay = dict({"elemente": []}, **layout_fuer(t, einst()["layouts"]))
        lid = lay.get("id", layout_id)
        geo = L.hinweise_geometrie(lay)
        alle = {}
        for quelle in (gemessen or {}, geo):
            for eid, liste in quelle.items():
                if isinstance(liste, list):
                    alle.setdefault(eid, []).extend(liste)
        typ = {e["id"]: e["typ"] for e in lay.get("elemente", [])}
        return bild, {"layout": lid, "gemessen": gemessen is not None,
                      "hinweise": [dict(h, baustein=eid, typ=typ.get(eid, "")) for eid, liste in alle.items() for h in liste]}
    finally:
        vorschau_sperre.release()


def einbettbar(url):
    """Erlaubt die Seite das Einbetten (X-Frame-Options / CSP frame-ancestors)? Es wird nichts umgangen."""
    if not re.match(r"https?://", url):                  # nie file:// & Co. (Audit S10) – der Baustein nimmt nur http(s)
        return {"einbettbar": None, "grund": "http/https"}
    try:
        anf = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 SignageCast"})
        with urllib.request.urlopen(anf, timeout=10) as r:
            xfo = (r.headers.get("X-Frame-Options") or "").lower()
            csp = (r.headers.get("Content-Security-Policy") or "").lower()
    except urllib.error.HTTPError as ex:
        return {"einbettbar": None, "grund": f"HTTP {ex.code}"}
    except Exception as ex:
        return {"einbettbar": None, "grund": str(ex)[:200]}
    m = re.search(r"frame-ancestors([^;]*)", csp)
    if m and "*" not in m.group(1):
        return {"einbettbar": False, "grund": "Content-Security-Policy frame-ancestors" + m.group(1)[:120]}
    if xfo in ("deny", "sameorigin"):
        return {"einbettbar": False, "grund": f"X-Frame-Options: {xfo.upper()}"}
    return {"einbettbar": True, "grund": ""}


class LayoutsRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_layouts_versionen(self, pfad, q):
        lid = (q.get("id") or [""])[0]
        return self.antwort(200, {"ok": True, "versionen": VERSIONEN.liste(lid), "geloescht": VERSIONEN.geloeschte()})

    def get_layouts_version(self, pfad, q):
        try:
            return self.antwort(200, {"ok": True, "layout": VERSIONEN.holen((q.get("id") or [""])[0], int((q.get("nr") or ["-1"])[0]))})
        except (KeyError, ValueError):
            return self.antwort(404, {"ok": False})

    def get_layouts_format(self, pfad, q):
        # Formatbeschreibung für Menschen und KI (Markdown)
        return self.antwort(200, L.format_beschreibung().encode(), "text/markdown; charset=utf-8")

    def get_layouts_animationen(self, pfad, q):
        # seit 0.90: Animations-Effekte mit Keyframes, Standardwerten, Messstand und Hinweisen (Designer, MCP)
        return self.antwort(200, {"ok": True, "effekte": ANI.liste(), "standard": ANI.STANDARD,
                                  "grenzen": {"dauer_ms": ANI.DAUER, "verzoegerung_ms": ANI.VERZOEGERUNG, "wiederholung": ANI.WIEDERHOLUNG},
                                  "easings": ANI.EASINGS})

    def get_vorlagen(self, pfad, q):
        return self.antwort(200, {"vorlagen": L.vorlagen(einst()["sprache"] or "de")})

    def get_vorschau_daten(self, pfad, q):
        return self.antwort(200, tv_daten((q.get("tv") or [None])[0]))

    def get_vorschau_bild(self, pfad, q):
        # seit 0.39: Foto der TV-Seite (auch ohne Zuschauer), z. B. für MCP
        try:
            bild = vorschau_bild((q.get("tv") or [""])[0], (q.get("layout") or [""])[0])
        except (RuntimeError, KeyError) as f:
            return self.antwort(200, {"ok": False, "fehler": str(f)[:200]})
        return self.antwort(200, bild, "image/png")

    def get_vorschau_pruefen(self, pfad, q):
        # seit 0.60: Foto + Lesbarkeits-Hinweise in einem Lauf (MCP „preview“)
        try:
            bild, h = vorschau_bild((q.get("tv") or [""])[0], (q.get("layout") or [""])[0], hinweise=True)
        except (RuntimeError, KeyError) as f:
            return self.antwort(200, {"ok": False, "fehler": str(f)[:200]})
        return self.antwort(200, dict(h, ok=True, bild=base64.b64encode(bild).decode()))

    def get_vorschau_jpg(self, pfad, q):
        bild = vorschau((q.get("tv") or [None])[0])
        return self.antwort(200, bild, "image/jpeg") if bild else self.antwort(404, {"ok": False})

    def post_webseite_pruefen(self, p, d):
        return einbettbar(str(d.get("url", "")))

    def post_vorschau_entwurf(self, p, d):
        # Live-Vorschau im Designer (seit 0.55): Entwurf ablegen
        return {"id": entwurf_ablegen(d)}

    def post_layouts_pruefen(self, p, d):
        # Import (seit 0.38): Datei oder eingefügter Text, fehlertolerant
        roh = L.json_aus_text(d["text"]) if isinstance(d.get("text"), str) else d.get("layout")
        e = einst()
        ersetzen = str(d.get("ersetzen") or "")      # seit 0.39: Kennung behalten (Layout ersetzen)
        l, hinweise = L.import_pruefen(roh, [x["id"] for x in e["layouts"] if x["id"] != ersetzen], bild_da=lambda n: os.path.exists(os.path.join(BILDER, n)),
                                       quellen=[q["id"] for q in e["quellen"]],
                                       pdf_da=lambda n: bool(PDF.seiten(PDF_ORDNER, n)),
                                       ordner={o["id"] for o in e["galerie"]["ordner"]})
        typ = {e["id"]: e["typ"] for e in l.get("elemente", [])}
        return {"layout": l, "hinweise": [M.als_dict(h) for h in hinweise],      # seit 0.60 mit Geometrie-Hinweisen (MCP)
                "geometrie": [dict(h, baustein=eid, typ=typ.get(eid, "")) for eid, liste in L.hinweise_geometrie(l).items() for h in liste]}

    def post_layouts_wiederherstellen(self, p, d):
        # alte Fassung zurückholen (seit 0.38) – auch ein gelöschtes Layout
        lid, nr = str(d.get("id", "")), d.get("nr")
        try:
            l = VERSIONEN.holen(lid, nr)
        except KeyError:
            raise M.Meldung("l_version_fehlt") from None
        with einst_sperre:                              # Audit D1
            e = einst()
            neu = [l if x["id"] == lid else x for x in e["layouts"]] if any(x["id"] == lid for x in e["layouts"]) else e["layouts"] + [l]
            alt_layouts = e["layouts"]
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), {"layouts": neu}))
        VERSIONEN.merken(alt_layouts, einst()["layouts"], verwaltung_wer(self))
        self.protokoll_detail = {"text": l["name"]}
        return {"einstellungen": einst_aussen()}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/layouts/versionen'], 13, 'get_layouts_versionen'),
    ('GET', 'exakt', ['/api/layouts/version'], 14, 'get_layouts_version'),
    ('GET', 'exakt', ['/api/layouts/format'], 15, 'get_layouts_format'),
    ('GET', 'exakt', ['/api/layouts/animationen'], 15, 'get_layouts_animationen'),
    ('GET', 'exakt', ['/api/vorlagen'], 25, 'get_vorlagen'),
    ('GET', 'exakt', ['/api/vorschau/daten'], 26, 'get_vorschau_daten'),
    ('GET', 'exakt', ['/api/vorschau/bild'], 36, 'get_vorschau_bild'),
    ('GET', 'exakt', ['/api/vorschau/pruefen'], 37, 'get_vorschau_pruefen'),
    ('GET', 'exakt', ['/api/vorschau.jpg'], 38, 'get_vorschau_jpg'),
    ('POST', 'exakt', ['/api/webseite/pruefen'], 37, 'post_webseite_pruefen'),
    ('POST', 'exakt', ['/api/vorschau/entwurf'], 39, 'post_vorschau_entwurf'),
    ('POST', 'exakt', ['/api/layouts/pruefen'], 40, 'post_layouts_pruefen'),
    ('POST', 'exakt', ['/api/layouts/wiederherstellen'], 41, 'post_layouts_wiederherstellen'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_medien import PDF_ORDNER   # noqa: E402
from api_system import verwaltung_wer   # noqa: E402
from kern import einst_sperre, BILDER, VERSIONEN, einst, einst_aussen, fernseher, layout_fuer, sperre, zustand   # noqa: E402
from kette import anzeige_nr, aufnahme_fuer, kette_laeuft   # noqa: E402
from tvseite import tv_daten   # noqa: E402
