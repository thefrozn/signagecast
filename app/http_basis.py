# SignageCast – Datendienst: HTTP-Server und der Bearbeiter des Datendienstes (127.0.0.1:8080) mit dem Router
# der Verwaltungs-API. Die Routen selbst stehen als Mixins in den api_*-Modulen (je Ding der UI-Regel eine Datei).
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import json, os, re, time, urllib.request
from ha import HAFehler
from http.server import SimpleHTTPRequestHandler
import aufruf as AR
import wiedergabe as WG
import durchsage as DS
import einstellungen as E
import meldung as M
import quellen as Q
from api_medien import GALERIE, MEDIEN, MedienRouten, PDF_ORDNER, einspieler_ausliefern, mt_ok, mt_vorschau   # noqa: E402 – schon beim Laden gebraucht
from api_system import SystemRouten, protokoll_verwaltung   # noqa: E402 – schon beim Laden gebraucht
from api_kanaele import KanaeleRouten, ds_warten   # noqa: E402 – schon beim Laden gebraucht
from api_einstellungen import EinstellungenRouten   # noqa: E402 – schon beim Laden gebraucht
from api_geraete import GeraeteRouten   # noqa: E402 – schon beim Laden gebraucht
from api_layouts import LayoutsRouten, fotograf   # noqa: E402 – schon beim Laden gebraucht
from api_radio import RadioRouten, radio_weiterleiten   # noqa: E402 – schon beim Laden gebraucht
from api_live import LiveRouten   # noqa: E402 – schon beim Laden gebraucht
from api_quellen import QuellenRouten   # noqa: E402 – schon beim Laden gebraucht
from api_sicherung import SicherungRouten   # noqa: E402 – schon beim Laden gebraucht
from api_speicherorte import SpeicherorteRouten   # noqa: E402 – schon beim Laden gebraucht
from api_gruppen import GruppenRouten   # noqa: E402 – schon beim Laden gebraucht (seit 0.82)
from api_wiedergabe import WiedergabeRouten   # noqa: E402 – schon beim Laden gebraucht (seit 0.84)


class Router:
    """Verwaltungs-API: Pfad → Methode des Bearbeiters (seit 0.72.2, vorher eine if-Kette in api_get/api_post).
    Exakte Pfade direkt; sonst Muster und Präfixe in der Reihenfolge der früheren Kette; sonst die Rückfall-Route."""

    def __init__(self, routen):
        self.exakt, self.reihe, self.rest = {}, {}, {}
        for methode, art, schluessel, nr, name in routen:
            if art == "exakt":
                for k in schluessel:
                    assert (methode, k) not in self.exakt, k
                    self.exakt[(methode, k)] = name
            elif art == "rest":
                self.rest[methode] = name
            else:
                self.reihe.setdefault(methode, []).append((nr, art, re.compile(schluessel[0]) if art == "regex" else schluessel[0], name))
        for liste in self.reihe.values():
            liste.sort(key=lambda x: x[0])

    def finden(self, methode, pfad):
        name = self.exakt.get((methode, pfad))
        if name:
            return name
        for _, art, muster, name in self.reihe.get(methode, []):
            if (art == "regex" and muster.fullmatch(pfad)) or (art == "praefix" and pfad.startswith(muster)):
                return name
        return self.rest[methode]


class Bearbeiter(KanaeleRouten, GruppenRouten, WiedergabeRouten, GeraeteRouten, LayoutsRouten, QuellenRouten, MedienRouten, LiveRouten, RadioRouten, EinstellungenRouten, SpeicherorteRouten, SicherungRouten, SystemRouten, SimpleHTTPRequestHandler):
    """Datendienst auf 127.0.0.1:8080: TV-Seite und Verwaltungs-API. api_get/api_post wählen die Route über ROUTER;
    jede Route ist eine Methode eines Mixins (api_*.py) mit genau den Anweisungen der früheren if-Kette (seit 0.72.2)."""

    def api_get(self, pfad, q):
        return getattr(self, ROUTER.finden("GET", pfad))(pfad, q)

    def api_post(self, p, d):
        return getattr(self, ROUTER.finden("POST", p))(p, d)

    def __init__(self, *a, **k):
        super().__init__(*a, directory=WWW, **k)

    def log_message(self, *a):
        pass

    # Statische Dateien (seite.js, stil.css …) ohne Cache-Control würde Chromium heuristisch zwischenspeichern – nach einem
    # Update liefe die TV-Seite dann mit altem Code weiter. Seit 0.28.1: immer nachfragen (no-cache, meist 304).
    def send_header(self, k, v):
        if k.lower() == "cache-control":
            self._cache_gesetzt = True
        super().send_header(k, v)

    def end_headers(self):
        if not getattr(self, "_cache_gesetzt", False):
            super().send_header("Cache-Control", "no-cache")
        self._cache_gesetzt = False
        super().end_headers()

    def antwort(self, code, obj, typ="application/json; charset=utf-8"):
        b = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def bild(self, b):
        """Bild aus einer Datenquelle: im <img> wie bisher, direkt geöffnet nie als Seite mit Skript (SVG, Audit S11)."""
        self.send_response(200)
        self.send_header("Content-Type", b["typ"])
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "sandbox; default-src 'none'; img-src data:; style-src 'unsafe-inline'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(b["bild"])))
        self.end_headers()
        self.wfile.write(b["bild"])

    def unveraenderlich(self, pfad, typ):
        """Datei, deren Name ihre Prüfsumme ist (Galerie): darf der Browser lange behalten – spart Netz zu den Pis."""
        try:
            roh = open(pfad, "rb").read()
        except OSError:
            return self.antwort(404, {"ok": False})
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def herunterladen(self, roh, dateiname, typ):
        """Datei mit Content-Disposition – der Browser speichert sie direkt (Cockpit: externer Kanal; Docker: /laden/…)."""
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Disposition", f'attachment; filename="{dateiname}"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def koerper(self, maxlen=12_000_000):
        n = max(0, int(self.headers.get("Content-Length", "0") or 0))   # -1 hieße read(-1): liest bis Verbindungsende (Audit S3)
        if n > maxlen:
            raise E.Fehler("zu groß")
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def zugelassen(self, weg):
        """Zugang über die eine Prüfstelle (zugang.py); bei Ablehnung ist die Antwort schon gesendet (seit 0.72.5)."""
        try:
            ZG.pruefen(self, weg)
            return True
        except ZG.Abgelehnt as a:
            if a.pause is not None:
                time.sleep(a.pause)
            self.antwort(a.code, a.antwort)
            return False

    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        if p.path == "/durchsage.json":               # Long-Polling (seit 0.29): wartet mit ?stand= auf eine Änderung
            qs = urllib.parse.parse_qs(p.query)
            return self.antwort(200, ds_warten((qs.get("tv") or [""])[0], (qs.get("stand") or [""])[0][:60],
                                               aufrufe=(qs.get("vorschau") or [""])[0] != "1"))
        if p.path == "/daten.json":
            qs = urllib.parse.parse_qs(p.query)
            return self.antwort(200, tv_daten((qs.get("tv") or [None])[0], (qs.get("layout") or [None])[0], (qs.get("entwurf") or [None])[0],
                                              kette=(qs.get("kette") or [""])[0] == "1",
                                              faehig=((qs.get("h265") or [""])[0], (qs.get("sti_fehler") or [""])[0])))
        m = re.fullmatch(r"/kamera/(camera\.[a-z0-9_]+)\.jpg", p.path)
        if m:                                     # für die TV-Seite (nur Kameras aus den Layouts)
            try:
                bild = kamera_bild(m.group(1))
            except Exception:
                bild = None
            return self.antwort(200, bild, "image/jpeg") if bild else self.antwort(404, {"ok": False})
        m = re.fullmatch(r"/radio/([a-z][a-z0-9]{0,11})/([a-z0-9]{4,12})", p.path)
        if m:                                     # Radio mit Puffer (für die TV-Seite)
            return radio_weiterleiten(self, m.group(1), m.group(2))
        m = re.fullmatch(r"/medien/([0-9a-f]{16})\.(jpg|png|mp4|webm)", p.path)
        if m:                                     # eigene Medien für die TV-Seite (mit Range für Videos)
            typ = {"jpg": "image/jpeg", "png": "image/png", "mp4": "video/mp4", "webm": "video/webm"}[m.group(2)]
            return datei_mit_range(self, os.path.join(MEDIEN, f"{m.group(1)}.{m.group(2)}"), typ)
        m = STI.PFAD.fullmatch(p.path)
        if m:                                     # seit 0.91: Clip des Bausteins „Stimmung“ – fehlt er, im Hintergrund laden
            if STI.vorhanden(m.group(1)):         # (die TV-Seite zeigt bis dahin das Standbild)
                return datei_mit_range(self, STI.datei(m.group(1)), "video/mp4")
            STI.anstossen(m.group(1))
            return self.antwort(404, {"ok": False})
        m = re.fullmatch(r"/einspieler/([a-z0-9]{4,12})\.mp4", p.path)
        if m:                                     # vorab geladener Einspieler (mit Range, damit der Browser springen kann)
            return einspieler_ausliefern(self, m.group(1))
        m = re.fullmatch(r"/qvideo/([a-z0-9_]{2,16})", p.path)
        if m:                                     # MJPEG-Kamera durchreichen (Zugangsdaten bleiben im Container)
            return mjpeg_weiterleiten(self, m.group(1))
        m = re.fullmatch(r"/pdf/([0-9a-f]{16})/(\d{1,3})\.jpg", p.path)
        if m:                                     # Seite eines PDFs (Baustein „PDF“, seit 0.21)
            try:
                return self.antwort(200, open(os.path.join(PDF_ORDNER, m.group(1), m.group(2) + ".jpg"), "rb").read(), "image/jpeg")
            except OSError:
                return self.antwort(404, {"ok": False})
        m = re.fullmatch(r"/webbild/([0-9a-f]{16})\.png", p.path)
        if m:                                     # Bildschirmfoto einer Webseite (Baustein „Webseite“, Modus Bild)
            try:
                return self.antwort(200, open(fotograf.datei(m.group(1)), "rb").read(), "image/png")
            except OSError:
                return self.antwort(404, {"ok": False})
        m = re.fullmatch(r"/bewertungen/([a-z0-9_]{2,16})(?:\.json|/([A-Za-z0-9_-]{4,200})\.bild)", p.path)
        if m:                                     # Google-Bewertungen (seit 0.89): nur live, nie in daten.json
            from api_layouts import ENTWUERFE
            layouts = einst()["layouts"] + [v["layout"] for v in list(ENTWUERFE.values())]
            code, d = Q.bewertungen_fuer_bildschirm(qn, m.group(1), einst()["quellen"], layouts, self.headers.get("User-Agent", ""))
            if not m.group(2) or code != 200:
                return self.antwort(code, d)
            b = qn.foto(m.group(1), m.group(2))          # Bild des Autors, nur im Arbeitsspeicher
            return self.bild(b) if b else self.antwort(404, {"ok": False})
        m = re.fullmatch(r"/qbild/([a-z0-9_]{2,16})", p.path)
        if m:                                     # Bild aus einer Datenquelle (für die TV-Seite)
            q = next((x for x in einst()["quellen"] if x["id"] == m.group(1) and x["art"] != "google"), None)
            pfad = (urllib.parse.parse_qs(p.query).get("p") or [""])[0]
            b = None
            if q and q["art"] == "bild":
                b = qn.daten(q["id"])
            elif q and pfad and qn.daten(q["id"]) is not None:
                b = qn.bild_aus_url(q, Q.wert_bei(qn.daten(q["id"]), pfad))
            return self.bild(b) if b else self.antwort(404, {"ok": False})
        m = re.fullmatch(r"/durchsage/([0-9a-f]{12}|gong)\.wav", p.path)     # Ton der Durchsagen für die TV-Seite
        if m and AR.audio(m.group(1)):            # seit 0.83: Ton eines Aufrufs – nur im Speicher, nie als Datei
            return self.antwort(200, AR.audio(m.group(1)), "audio/wav")
        if m:
            try:
                return self.antwort(200, open(os.path.join(DS.AUDIO, m.group(1) + ".wav"), "rb").read(), "audio/wav")
            except OSError:
                return self.antwort(404, {"ok": False})
        m = re.fullmatch(r"/galerie/([0-9a-f]{16})(?:\.(jpg|png|k\.jpg|hd\.jpg)|/(\d{1,3})(\.hd)?\.jpg)", p.path)
        if m:                                     # Galerie (seit 0.45): Bild, Full-HD-Fassung, PDF-Seite oder Vorschaubild
            if m.group(3):
                return self.unveraenderlich(os.path.join(GALERIE.dateien, m.group(1), m.group(3) + (m.group(4) or "") + ".jpg"), "image/jpeg")
            endung = m.group(2)
            return self.unveraenderlich(os.path.join(GALERIE.dateien, f"{m.group(1)}.{endung}"),
                                        "image/png" if endung == "png" else "image/jpeg")
        m = re.fullmatch(r"/mediathek/vorschau/([0-9a-f]{16})\.jpg", p.path)
        if m:                                     # seit 0.72: Vorschaubild jeder Datei der Mediathek (auch Videos)
            pfad = mt_vorschau(m.group(1))
            return self.unveraenderlich(pfad, "image/jpeg") if pfad else self.antwort(404, {"ok": False})
        m = re.fullmatch(r"/galerie/ordner/([a-z0-9]{2,12})\.json", p.path)
        if m:                                     # Folien eines Ordners für die TV-Seite (nur, wenn sich der Stand ändert)
            if m.group(1) not in {o["id"] for o in einst()["galerie"]["ordner"]}:
                return self.antwort(404, {"ok": False})
            ok = mt_ok()
            return self.antwort(200, pl_antwort(m.group(1), ok))   # seit 0.73: Playlist (fest oder automatisch)
        m = re.fullmatch(r"/bild/([0-9a-f]{16}\.(jpg|png))", p.path)
        if m:
            try:
                return self.antwort(200, open(os.path.join(BILDER, m.group(1)), "rb").read(), "image/" + ("jpeg" if m.group(2) == "jpg" else "png"))
            except OSError:
                return self.antwort(404, {"ok": False})
        if p.path.startswith("/api/"):            # Verwaltungs-API: nur über zugang.py („verwaltung“)
            if not self.zugelassen("verwaltung"):
                return
            return self.api_get(p.path, urllib.parse.parse_qs(p.query))
        return super().do_GET()

    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        try:
            d = self.koerper(420_000_000 if p == "/api/sicherung/zip" else 100_000_000 if p == "/api/ablage" and ZG.erlaubt(self, "verwaltung") else 12_000_000)
        except Exception:
            return self.antwort(400, {"ok": False, "fehler": "ungültige Anfrage"})
        m = re.fullmatch(r"/meldung/(strike|qualitaet|naechster|allgemein)", p)
        if m:                                     # vom Player der TV-Seite
            vid = str(d.get("video_id", ""))
            if m.group(1) == "naechster":         # seit 0.31: angekündigte Streams vorab prüfen
                ids = d.get("video_ids")
                ok = isinstance(ids, list) and streams.vormerken([str(x) for x in ids[:3]])
            elif m.group(1) == "allgemein":       # seit 0.31.1: viele Streams fallen aus demselben Grund durch
                ok = streams.allgemein_melden(str(d.get("grund", "")), bool(d.get("ende")))
                if ok:
                    streams.liste_bauen()         # zurückgenommene Pausen gelten sofort
            elif m.group(1) == "strike" and not NETZ.jetzt_online():
                ok = False                        # seit 0.38: Internet weg – nicht die Schuld des Streams
                NETZ.neu.set()
            elif m.group(1) == "strike":
                ok = streams.strike(vid, str(d.get("grund", "")))
                if ok:
                    streams.liste_bauen()         # Pause gilt sofort für alle Fernseher
            else:
                ok = streams.qualitaet_melden(vid, str(d.get("stufe", "")), str(d.get("beste", "")), str(d.get("phase", "")))
            return self.antwort(200 if ok else 400, {"ok": ok})
        if p == "/wiedergabe":                    # seit 0.84: Wiedergabebericht der TV-Seite der Render-Kette (Streammodus)
            if not self.zugelassen("seite"):      # nur die Seite selbst – nie über die Verwaltung (19090/Cockpit)
                return
            t = fernseher(str(d.get("kanal", "")))  # nur 127.0.0.1 – die Seiten der Geräte melden über 8890
            wg = einst()["wiedergabe"]
            n = WG.aufnehmen(d.get("eintraege"), t["id"], WG.VIDEOSTREAM, wg["an"], wg["tage"], sofort=True) if t else 0
            return self.antwort(429 if n is None else 200, {"ok": n is not None, "angenommen": n or 0})
        if not p.startswith("/api/"):
            return self.antwort(403, {"ok": False})
        if not self.zugelassen("verwaltung"):         # Verwaltungs-API: nur über zugang.py
            return
        try:
            self.protokoll_detail = None
            antwort = dict(self.api_post(p, d) or {}, ok=True)
            try:
                protokoll_verwaltung(self, p, d, antwort)
            except Exception as ex:               # das Protokoll darf nie eine Änderung scheitern lassen
                print("Protokoll:", repr(ex), flush=True)
            return self.antwort(200, antwort)
        except (E.Fehler, ValueError, KeyError, HAFehler) as ex:
            # 200 mit ok=false: die Verwaltung zeigt den Text direkt an
            m = M.als_dict(ex)
            return self.antwort(200, dict({"ok": False, "fehler": str(ex).strip("'") if isinstance(ex, KeyError) else str(ex), "code": m["code"], "p": m["p"]},
                                          **({"innen": m["innen"]} if m.get("innen") else {})))


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from kern import BILDER, NETZ, WWW, einst, fernseher, qn, streams   # noqa: E402
from tvseite import datei_mit_range, kamera_bild, mjpeg_weiterleiten, tv_daten   # noqa: E402
import stimmung as STI   # noqa: E402


# Routen aller Teile
import zugang as ZG   # noqa: E402
from api_playlists import pl_antwort   # noqa: E402
import api_kanaele, api_geraete, api_layouts, api_quellen, api_medien, api_live, api_radio, api_einstellungen, api_speicherorte, api_sicherung, api_system   # noqa: E402
import api_gruppen   # noqa: E402
import api_wiedergabe   # noqa: E402

ROUTER = Router(api_kanaele.ROUTEN + api_gruppen.ROUTEN + api_wiedergabe.ROUTEN + api_geraete.ROUTEN + api_layouts.ROUTEN + api_quellen.ROUTEN + api_medien.ROUTEN + api_live.ROUTEN + api_radio.ROUTEN + api_einstellungen.ROUTEN + api_speicherorte.ROUTEN + api_sicherung.ROUTEN + api_system.ROUTEN)
