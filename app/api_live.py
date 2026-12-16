# SignageCast – Datendienst, Ding „Live-Videos“: Streamliste, Vorabprüfung, Suche, Themen.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import json, re, subprocess, time, urllib.request
import einstellungen as E
import meldung as M
import quellen as Q
import streams as ST


def streams_schleife():
    while True:
        try:
            streams.aktualisieren(pruefen=NETZ.bedarf())   # Audit P3: YouTube nur fragen, wenn ein Fernseher Live-Videos zeigt
        except Exception as ex:
            streams.status["fehler"] = str(ex)[:300]
        neu_liste.wait(300)
        neu_liste.clear()


def vorab_schleife():
    """Vorabprüfung (seit 0.31): prüft die vom Player angekündigten Streams, sobald er sie meldet – getrennt vom
    5-min-Durchlauf und vom Wechsel am Fernseher. Ein Strike baut die Liste ebenfalls sofort neu (Pause für alle)."""
    while True:
        streams.vor_wecken.wait(60)
        streams.vor_wecken.clear()
        try:
            streams.vorpruefen()
        except Exception as ex:
            streams.status["vorab"] = {"zeit": time.strftime("%Y-%m-%d %H:%M"), "fehler": str(ex)[:300]}


def suche_schleife():
    # Nur zur eingestellten Uhrzeit suchen (nicht nachholen nach einem Neustart – die Suche fragt YouTube viel ab)
    letzte = time.strftime("%H:%M")
    while True:
        time.sleep(30)
        e = einst()["suche"]
        jetzt = time.strftime("%H:%M")
        if jetzt < letzte:                        # Mitternacht: ab dem Tagesanfang, sonst lief 00:00 nie (Audit B16)
            letzte = ""
        if e["aktiv"] and letzte < e["uhrzeit"] <= jetzt:
            try:
                streams.suchen("nacht")
                neu_liste.set()
            except Exception as ex:
                streams.status["suche"] = {"zeit": time.strftime("%Y-%m-%d %H:%M"), "fehler": str(ex)[:300]}
        letzte = jetzt


def video_pruefen(q):
    """Kamera testen: RTSP/HLS mit ffprobe (Codec, Größe), MJPEG mit einem ersten Abruf."""
    f = Q.video_format(q)
    if f == "mjpeg":                              # endloser Stream: nur den Anfang lesen
        url, kopf = mjpeg_anfrage(q)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=kopf), timeout=10) as r:
                art, anfang = r.headers.get("Content-Type", ""), r.read(65536)
        except urllib.error.HTTPError as ex:
            raise Q.Fehler("kam_http", code=ex.code, grund=ex.reason)
        except Exception as ex:
            raise Q.Fehler("kam_nicht_erreichbar", d=ex)
        if not (art.startswith("multipart/") or art.startswith("image/") or b"\xff\xd8\xff" in anfang):
            raise Q.Fehler("kein_mjpeg", typ=art or "–")
        return {"format": f, "content_type": art, "erste_bytes": len(anfang)}
    arg = ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height", "-of", "json"]
    if f == "rtsp":
        arg += ["-rtsp_transport", "tcp"]
    try:
        r = subprocess.run(arg + ["-i", q["url"]], capture_output=True, text=True, timeout=25)
    except subprocess.TimeoutExpired:
        raise Q.Fehler("kam_zeit")
    if r.returncode:
        raise Q.Fehler("kam_fehler", d=(r.stderr.strip().splitlines() or ["–"])[-1].replace(q["url"], "…"))
    streams_ = json.loads(r.stdout or "{}").get("streams", [])
    d = {"format": f, "streams": streams_}
    if any(x.get("codec_name") in ("hevc", "h265") for x in streams_):
        d["hinweis"] = "H.265: kann Chromium im Container nicht dekodieren – an der Kamera H.264 einstellen"
    return d


# Fehler der YouTube Data API -> konkrete Meldung (seit 0.88, UI-Regel Punkt 20)
YT_FEHLER = {"keyInvalid": "yt_ungueltig", "badRequest": "yt_ungueltig", "accessNotConfigured": "yt_nicht_aktiviert",
             "SERVICE_DISABLED": "yt_nicht_aktiviert", "quotaExceeded": "yt_kontingent", "dailyLimitExceeded": "yt_kontingent",
             "rateLimitExceeded": "yt_zu_schnell", "userRateLimitExceeded": "yt_zu_schnell", "ipRefererBlocked": "yt_gesperrt",
             "forbidden": "yt_gesperrt", "API_KEY_SERVICE_BLOCKED": "yt_gesperrt", "netz": "yt_netz"}


class LiveRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_streams(self, pfad, q):
        return self.antwort(200, streams.uebersicht())

    def get_streams_abrufe(self, pfad, q):
        # seit 0.64: Abruf-Protokoll (was bei YouTube gefragt wurde)
        return self.antwort(200, {"eintraege": ST.abruf_liste()})

    def post_suche_api_pruefen(self, p, d):
        # seit 0.63: Schlüssel für die YouTube Data API testen (1 Einheit)
        k = str(d.get("schluessel") or "")
        if k == Q.MASKE or not k:
            k = einst()["suche"]["api_schluessel"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{30,80}", k):
            return {"gueltig": False, "grund": "format"}
        g = ST.api_probe(k)
        ST.abruf_merken("probe", "Schlüssel prüfen", "hand", "api", einheiten=1, ergebnis="in Ordnung" if g is None else "", fehler=g or "")
        return {"gueltig": g is None, "grund": g or ""}

    def post_suche_api_testen(self, p, d):
        # seit 0.88 (UI-Regel Punkt 20): Schlüssel testen mit genau den Daten, die später erscheinen – eine echte Suche
        # nach Live-Videos zum ersten Suchbegriff (100 Einheiten), drei Treffer als Vorschau; Fehler konkret benannt
        k = str(d.get("schluessel") or "")
        if k == Q.MASKE or not k:
            k = einst()["suche"]["api_schluessel"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{30,80}", k):
            raise M.Meldung("yt_format")
        auftraege = streams.such_auftraege()
        begriff = (auftraege[0][0] if auftraege else "") or "live cam"
        try:
            treffer = ST.api_suche(k, begriff)
        except ST.ApiFehler as f:
            ST.abruf_merken("probe", f"Schlüssel testen: {begriff}", "hand", "api", einheiten=0, fehler=f.grund)
            raise M.Meldung(YT_FEHLER.get(f.grund, "yt_fehler"), grund=f.grund) from None
        ST.abruf_merken("probe", f"Schlüssel testen: {begriff}", "hand", "api", einheiten=ST.API_KOSTEN["search"],
                        ergebnis=f"{len(treffer)} Live-Videos")
        if not treffer:
            raise M.Meldung("yt_keine", begriff=begriff)
        return {"begriff": begriff, "einheiten": ST.API_KOSTEN["search"],
                "treffer": [{"titel": t[:120], "url": "https://www.youtube.com/watch?v=" + v} for v, t in treffer[:3]]}

    def post_kategorien_loeschen(self, p, d):
        # eigene Kategorie löschen, ihre Streams in eine andere (seit 0.37)
        kid, ziel = str(d.get("id", "")), str(d.get("ziel") or "neu")
        with einst_sperre:                              # Audit D1
            ks = einst()["kategorien"]
            k = next((x for x in ks if x["id"] == kid), None)
            if not k or ziel == kid or not any(x["id"] == ziel for x in ks):
                raise M.Meldung("e_kat_unbekannt")
            if k["eingebaut"]:
                raise M.Meldung("e_kat_eingebaut")
            zustand["einstellungen"] = E.speichern(dict(einst(), kategorien=[x for x in ks if x["id"] != kid]))
        n = streams.einsortieren({kid: ziel})
        neu_liste.set()
        return {"einstellungen": einst_aussen(), "verschoben": n}

    def post_streams(self, p, d):
        kat = d.get("kategorie", "neu")
        s = streams.hinzufuegen(str(d.get("link", "")), d.get("name") or None,
                                kat if any(k["id"] == kat for k in einst()["kategorien"]) else "neu",
                                d.get("breite"), d.get("laenge"))
        neu_liste.set()
        return {"stream": s}

    def post_suche_starten(self, p, d):
        return {"suche": streams.suchen("mcp" if str(d.get("anlass")) == "mcp" else "hand")}

    def post_liste_neu(self, p, d):
        neu_liste.set()
        return {}

    def post_streams_xx(self, p, d):
        m = re.fullmatch(r"/api/streams/([\w-]{11}|UC[\w-]{22})(/[a-z-]+)?", p)
        if m:
            sid, aktion = m.group(1), m.group(2)
            if not aktion:
                s = streams.aendern(sid, d)
            elif aktion == "/entfernen":
                s = streams.entfernen(sid, ablehnen=bool(d.get("ablehnen")))
            elif aktion == "/strikes-zuruecksetzen":
                s = streams.strikes_zuruecksetzen(d.get("video_id") or sid)
            elif aktion == "/zeigen":
                x = streams.alle()["streams"].get(sid)
                if not x:
                    raise KeyError(sid)
                tv = d.get("tv") if fernseher(d.get("tv")) else None
                streams.vorrang = {"video_id": d.get("video_id") or sid, "name": x["name"], "tv": tv,
                                   "bis": time.time() + einst()["video"]["takt_min"] * 60}
                s = streams.vorrang
            else:
                raise KeyError(aktion)
            neu_liste.set()
            return {"stream": s}

    def post_abgelehnt_x_freigeben(self, p, d):
        m = re.fullmatch(r"/api/abgelehnt/([\w-]{11}|UC[\w-]{22})/freigeben", p)
        if m:
            with_d = streams.alle()
            with_d["abgelehnt"] = [a for a in with_d["abgelehnt"] if a != m.group(1)]
            streams._speichern(with_d)
            return {}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/streams'], 27, 'get_streams'),
    ('GET', 'exakt', ['/api/streams/abrufe'], 28, 'get_streams_abrufe'),
    ('POST', 'exakt', ['/api/suche/api-pruefen'], 3, 'post_suche_api_pruefen'),
    ('POST', 'exakt', ['/api/suche/api-testen'], 3, 'post_suche_api_testen'),
    ('POST', 'exakt', ['/api/kategorien/loeschen'], 51, 'post_kategorien_loeschen'),
    ('POST', 'exakt', ['/api/streams'], 53, 'post_streams'),
    ('POST', 'exakt', ['/api/suche/starten'], 56, 'post_suche_starten'),
    ('POST', 'exakt', ['/api/liste/neu'], 57, 'post_liste_neu'),
    ('POST', 'regex', ['/api/streams/([\\w-]{11}|UC[\\w-]{22})(/[a-z-]+)?'], 54, 'post_streams_xx'),
    ('POST', 'regex', ['/api/abgelehnt/([\\w-]{11}|UC[\\w-]{22})/freigeben'], 55, 'post_abgelehnt_x_freigeben'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from kern import NETZ, einst_sperre, einst, einst_aussen, fernseher, neu_liste, streams, zustand   # noqa: E402
from tvseite import mjpeg_anfrage   # noqa: E402
