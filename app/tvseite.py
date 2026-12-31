# SignageCast – Datendienst: Daten für die TV-Seite (daten.json, Wetter, Zeit, Kalender, Kameras, Dateien mit Range).
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import base64, datetime, json, os, radio, re, time, urllib.request
from streams import sonnenhoehe
import einstellungen as E
import kompakt as KOMPAKT
import layouts as L
import meldung as M
import pdf as PDF
import quellen as Q
import stimmung as STI
import unwetter as UW
import zeit as Z


# ---------- Daten für die TV-Seite ----------
def holen():
    """Werte aller Entitäten, die irgendein Layout braucht, plus Wetter und Vorhersage (5 Tage, alle 10 min)."""
    e = einst()
    wetter = e["anzeige"]["wetter"]
    gebraucht = L.entitaeten(e["layouts"], wetter)
    werte = {}
    if not gebraucht:                    # Audit P1: nichts gebraucht → nur Erreichbarkeit statt aller Zustände (1–3 MB)
        ha.get("/api/")
    for st in (ha.get("/api/states") if gebraucht else ()):
        if st["entity_id"] in gebraucht:
            a = st.get("attributes", {})
            werte[st["entity_id"]] = {"state": st.get("state"), "einheit": a.get("unit_of_measurement", ""),
                                      "name": a.get("friendly_name", ""),
                                      **({k: a.get(k) for k in ("temperature", "humidity", "wind_speed", "wind_speed_unit")}
                                         if st["entity_id"].startswith("weather.") else {})}
    if wetter and e["anzeige"]["wetter_quelle"] == "ha" and time.time() - zustand["vh_zeit"] > 600:
        try:
            r = ha.post("/api/services/weather/get_forecasts?return_response", {"entity_id": wetter, "type": "daily"})
            zustand["vorhersage"] = [{"tag": x["datetime"][:10], "zustand": x.get("condition"),
                                      "max": x.get("temperature"), "min": x.get("templow")}
                                     for x in r["service_response"][wetter]["forecast"][:5]]
            zustand["vh_zeit"] = time.time()
        except Exception:
            pass
    w = werte.get(wetter, {})
    return {"wetter": {"entity": wetter, "zustand": w.get("state"), "temperatur": w.get("temperature"),
                       "feuchte": w.get("humidity"), "wind": w.get("wind_speed"), "wind_einheit": w.get("wind_speed_unit") or "km/h"},
            "vorhersage": zustand["vorhersage"], "werte": werte}


def wetter_schleife():
    """Eigenes Wetter (MET Norway): alle 5 min nachsehen – abgerufen wird nur, wenn die Daten abgelaufen sind."""
    while True:
        e = einst()
        if e["anzeige"]["wetter_quelle"] == "met":
            met.holen(e["standort"]["breite"], e["standort"]["laenge"])
        wetter_neu.wait(300)
        wetter_neu.clear()


def zeit_schleife():
    """Abweichung der Systemuhr zur Zeitquelle (NTP) alle 30 min messen; bei geänderter Einstellung sofort."""
    while True:
        e = einst()
        server = e["zeit"]["ntp"]
        if not server:
            try:
                server = Z.standard_server(radio.ort_beschreiben(e["standort"]["breite"], e["standort"]["laenge"]).get("laendercode"))
            except Exception:
                server = "pool.ntp.org"
        zeitzone_setzen()
        host = Z.host_synchronisiert()
        try:
            abw, laufzeit = Z.messen(server)
            # Uhr vom Host synchronisiert und genau genug -> nichts korrigieren (nur kontrollieren);
            # sonst die gemessene Abweichung auf Uhr, Takt und Einspieler anwenden
            zustand["zeit"] = {"server": server, "abweichung_s": round(abw, 4), "laufzeit_ms": round(laufzeit * 1000),
                               "gemessen": time.strftime("%Y-%m-%d %H:%M"), "fehler": None, "fehler_m": None, "host_synchronisiert": host,
                               "korrektur": not (host and abs(abw) < 1.0)}
        except Exception as ex:
            zustand["zeit"] = dict(zustand.get("zeit") or {}, server=server, fehler=str(ex)[:200], fehler_m=M.als_dict(ex), host_synchronisiert=host,
                                   korrektur=False)
        zeit_neu.wait(1800)
        zeit_neu.clear()


def system_zeitzone():
    try:
        return os.path.realpath("/etc/localtime").split("zoneinfo/", 1)[1]
    except Exception:
        return time.tzname[0]


def zeitzone_setzen():
    """Zeitstempel und Tagesgrenzen (Vorhersage, Zeitplan) in der wirksamen Zeitzone – auch wenn der Container in UTC läuft."""
    os.environ["TZ"] = wirksame_zeitzone()
    time.tzset()


def wirksame_zeitzone():
    """Eingestellte Zeitzone, sonst die automatische."""
    return einst()["zeit"]["zeitzone"] or auto_zeitzone()


def auto_zeitzone():
    """Die des Systems – läuft das System in UTC, die des Landes am Standort."""
    e = einst()
    if KOMPAKT.insel() and KOMPAKT.browser_zone():         # seit 0.98: ohne Internet die Zeitzone des Browsers
        return KOMPAKT.browser_zone()
    sz = system_zeitzone()
    if sz in ("Etc/UTC", "UTC", "Etc/Universal", "Universal", "Zulu"):
        try:
            land = radio.ort_beschreiben(e["standort"]["breite"], e["standort"]["laenge"]).get("laendercode", "")
            return Z.ZONE_NACH_LAND.get(land, sz)
        except Exception:
            return sz
    return sz


def kalender_schleife():
    """Termine der Kalender-Bausteine (z. B. Müllabfuhr) alle 10 min aus HA holen."""
    while True:
        e = einst()
        kal = {}
        for l in e["layouts"]:
            for el in l["elemente"]:
                if el["typ"] == "kalender" and el["optionen"]["entity"]:
                    ent, tage = el["optionen"]["entity"], el["optionen"]["tage"]
                    kal[ent] = max(kal.get(ent, 0), tage)
        neu = {}
        for ent, tage in kal.items():
            start = datetime.datetime.now().astimezone()
            ende = start + datetime.timedelta(days=tage)
            try:
                ev = ha.get(f"/api/calendars/{ent}?" + urllib.parse.urlencode({"start": start.isoformat(), "end": ende.isoformat()}))
                neu[ent] = [{"titel": x.get("summary", "")[:80],
                             "start": (x.get("start") or {}).get("dateTime") or (x.get("start") or {}).get("date"),
                             "ganztag": "date" in (x.get("start") or {})} for x in ev][:20]
            except Exception:
                neu[ent] = zustand["kalender"].get(ent, [])
        zustand["kalender"] = neu
        time.sleep(600)


def unwetter_schleife():
    """DWD-Warnungen für den Standort alle 10 min – nur, wenn ein Layout den Baustein „Unwetterwarnung“ nutzt."""
    while True:
        e = einst()
        if any(x["typ"] == "unwetter" for l in e["layouts"] for x in l["elemente"]):
            try:
                zustand["unwetter"] = {"liste": UW.holen(e["standort"]["breite"], e["standort"]["laenge"]), "zeit": time.time(), "fehler": None}
            except Exception as ex:
                zustand["unwetter"] = dict(zustand.get("unwetter") or {"liste": []}, fehler=str(ex)[:200])
        time.sleep(600)


def verlauf_ha_schleife():
    """Verlauf der HA-Entitäten in Diagramm-Bausteinen alle 5 min aus der HA-Historie holen (nur Zahlen)."""
    while True:
        ents = {}
        for l in einst()["layouts"]:
            for el in l["elemente"]:
                if el["typ"] == "diagramm" and el["optionen"].get("entity"):
                    ents[el["optionen"]["entity"]] = max(ents.get(el["optionen"]["entity"], 0), el["optionen"]["stunden"])
        neu = {}
        for ent, std in ents.items():
            start = (datetime.datetime.now().astimezone() - datetime.timedelta(hours=std)).isoformat()
            try:
                roh = ha.get(f"/api/history/period/{urllib.parse.quote(start)}?" +
                             urllib.parse.urlencode({"filter_entity_id": ent, "minimal_response": "", "no_attributes": ""}))
                pkt = []
                for x in (roh[0] if roh else []):
                    z = Q.als_zahl(x.get("state"))
                    if z is not None and x.get("last_changed"):
                        pkt.append([int(datetime.datetime.fromisoformat(x["last_changed"]).timestamp()), z])
                neu[ent] = pkt
            except Exception:
                neu[ent] = (zustand.get("verlauf_ha") or {}).get(ent, [])
        zustand["verlauf_ha"] = neu
        time.sleep(300)


def tv_daten(tv_id, vorschau_layout=None, entwurf=None, kette=False, faehig=None):
    e = einst()
    t = fernseher(tv_id)
    if not t:
        return {"ok": False, "fehler": "unbekannter Fernseher"}
    if kette and faehig and not (vorschau_layout or entwurf):   # seit 0.93: was der Browser der Stream-Kette abspielen kann
        STI.melden("kette:" + t["id"], *faehig)
    v = e["video"]
    # vorschau_layout (seit 0.39): ein bestimmtes Layout zeigen – nur für Vorschaubilder, ändert nichts
    layout = next((l for l in e["layouts"] if l["id"] == vorschau_layout), None) if vorschau_layout else None
    ew = ENTWUERFE.get(entwurf) if entwurf else None     # seit 0.55: ungespeicherter Entwurf aus dem Designer
    layout = (ew and ew["layout"]) or layout or layout_fuer(t, e["layouts"])
    hat_video = any(x["typ"] == "video" and x["sichtbar"] for x in layout.get("elemente", []))
    for sv in STI.benutzt([layout]):             # seit 0.91: Clips des Bausteins „Stimmung“ rechtzeitig laden
        STI.anstossen(sv)
    # seit 0.61: Videofenster mit herkunft "medien" (Geschäftsvorlagen) zeigt nur eigene Medien, nie YouTube
    quelle = "medien" if any(x["typ"] == "video" and x["sichtbar"] and (x.get("optionen") or {}).get("herkunft") == "medien"
                             for x in layout.get("elemente", [])) else t["video_quelle"]
    # seit 0.63: die Stream-Kette (kette=1) zeigt kein YouTube, wenn das für diesen Kanal ausgeschaltet ist
    ohne_youtube = kette and not t.get("youtube_im_stream", True)
    if ohne_youtube:
        quelle = "medien"
    vr = streams.vorrang if streams.vorrang and streams.vorrang["bis"] > time.time() \
        and streams.vorrang.get("tv") in (None, t["id"]) else None
    sender = next((x for x in e["radio"]["sender"] if x["id"] == t["radio_sender"]), None)
    liste = [x for x in streams.liste if x["kategorie"] not in t["kategorien_aus"]] \
        if v["aktiv"] and t["video"] and hat_video and quelle != "medien" else []
    ok = mt_ok()                                  # seit 0.72: Gültigkeit aus der Mediathek
    if t.get("medien_playlist") and pl_ordner(t["medien_playlist"]):   # seit 0.74: eigene Medien aus einer Playlist
        alle_medien = pl_medien(t["medien_playlist"], ok) if t["video"] and hat_video else []
    else:
        alle_medien = [{"id": m["id"], "name": m["name"], "art": m["art"], "url": f"/medien/{m['datei']}", "dauer_s": m["dauer_s"]}
                       for m in e["medien"] if m["aktiv"] and ok(m["datei"][:16])] if t["video"] and hat_video else []
    medien = alle_medien if quelle != "youtube" else []
    with sperre:
        teil = dict(zustand["ha_teil"])
    kal = {k: w for k, w in zustand["kalender"].items()
           if any(x["typ"] == "kalender" and x["optionen"]["entity"] == k for x in layout.get("elemente", []))}
    eins = []
    for x in e["einspieler"]:
        if x["quelle"] == "playlist":           # seit 0.74: die Playlist läuft einmal durch (Bild mit Dauer, Video ganz)
            f = pl_medien(x["playlist"], ok) if x["aktiv"] and (not x["fernseher"] or t["id"] in x["fernseher"]) and pl_ordner(x["playlist"]) else []
            if f:
                eins.append({"id": x["id"], "name": x["name"], "minuten": x["minuten"], "von": x["von"], "bis": x["bis"], "ton": x["ton"],
                             "art": "playlist", "folien": f, "stand": "", "vorlauf_s": 0})
            continue
        a = zustand.get("einspieler", {}).get(x["id"], {})
        if x["aktiv"] and (not x["fernseher"] or t["id"] in x["fernseher"]) and (a.get("url") or a.get("video_id")) \
                and not (ohne_youtube and a.get("art") == "youtube"):
            eins.append({"id": x["id"], "name": x["name"], "minuten": x["minuten"], "von": x["von"], "bis": x["bis"], "ton": x["ton"],
                         "art": a["art"], "url": a.get("lokal") or a.get("url"), "video_id": a.get("video_id"), "stand": a.get("stand", ""),
                         "vorlauf_s": x["vorlauf_s"] if x["puffer"] == "vorlauf" else 0})
    if e["anzeige"]["wetter_quelle"] == "met" and met.daten:
        teil["wetter"] = met.aktuell()
        teil["vorhersage"] = met.vorhersage(5)
    api, bed = Q.baustein_werte(layout, qn, e["sprache"] or "en", e["quellen"], zustand.get("verlauf_ha"))
    if bed:
        teil["werte"] = dict(teil.get("werte") or {}, **bed)
    zt = zustand.get("zeit") or {}
    st = e["standort"]
    tz = L.tageszeit(sonnenhoehe(st["breite"], st["laenge"]), sonnenhoehe(st["breite"], st["laenge"], time.time() + 600))
    ohne_uhr = KOMPAKT.uhr_unbekannt()                      # seit 0.98: Uhren, Countdown und Zeitgesteuertes ruhen
    if ohne_uhr:
        tz, eins = "tag", []
    if ew and ew["tageszeit"]:
        tz = ew["tageszeit"]
    im_takt = takt(t["id"]) if kette else None              # seit 0.97: nur in der Stream-Kette – Takt der Aufnahme
    return dict(teil, **({"takt": im_takt} if im_takt else {}), **({"ohne_uhr": True} if ohne_uhr else {}), ok=True, ha_ok=zustand["ha_fehler"] is None, zeit=int(time.time()), sprache=(ew and ew["sprache"]) or e["sprache"] or "en", tageszeit=tz,
                version=VERSION,                  # seit 0.28.1: TV-Seite lädt nach einem Update neu
                einspieler=eins if hat_video else [],
                zeit_abweichung_ms=round((zt.get("abweichung_s") or 0) * 1000) if zt.get("korrektur") else 0,
                zeitzone=wirksame_zeitzone(),
                einspieler_jetzt=zustand.get("einspieler_jetzt") if zustand.get("einspieler_jetzt", {}).get("bis", 0) > time.time() else None,
                tv=t["id"], layout=layout, kalender=kal, api=api,
                webbild={x["id"]: fotograf.bild(a) for x in layout.get("elemente", []) if (a := webbild_auftrag(x))},
                pdf={x["id"]: {"datei": x["optionen"]["datei"], "seiten": PDF.seiten(PDF_ORDNER, x["optionen"]["datei"]) if ok(x["optionen"]["datei"]) else 0}
                     for x in layout.get("elemente", []) if x["typ"] == "pdf" and x["optionen"]["datei"]},
                # Galerie (seit 0.45): je gezeigtem Ordner nur der Stand – die Folien holt die Seite bei einer Änderung
                galerie={oid: pl_stand(oid, ok) for oid in galerie_im_layout(layout) if oid in {o["id"] for o in e["galerie"]["ordner"]}},
                jetzt_lokal=time.strftime("%Y-%m-%dT%H:%M"), alarm=alarm_fuer(t["id"]),
                medien=medien, medien_modus=quelle, medien_alle=t["medien_alle"],
                # Internet weg (seit 0.38): statt der Live-Kameras eigene Medien im Kreis, sonst ein ruhiges Bild
                offline=NETZ.offline, ersatz={"medien": alle_medien, "bild": "bilder/stile/" + (
                    layout["hintergrund"]["stil"] if layout.get("hintergrund", {}).get("art") == "stil" else "natur") + f"-{tz}.jpg"},
                unwetter=(zustand.get("unwetter") or {}).get("liste", []),
                meldung_extern=meldung_fuer(t["id"]),
                durchsage=durchsage_fuer(t["id"]), streams=liste, allgemein=streams.allgemein_aktiv(), vorrang=vr if liste else None, versatz=t["nr"],
                ton=t["ton"], lautstaerke=t["lautstaerke"],
                radio={"name": sender["name"], "anzeigen": e["radio"]["anzeigen"],
                       # mit Puffer über den Datendienst (siehe radio_weiterleiten), sonst direkt
                       "url": f"/radio/{t['id']}/{sender['id']}" if e["radio"]["puffer_s"] else sender["url"]}
                if t["ton"] == "radio" and sender else None,
                regeln={"takt_s": v["takt_min"] * 60, "mindeststufe": v["mindeststufe"], "schlecht_s": v["schlecht_s"],
                        "sperre_s": int(v["sperre_h"] * 3600)})


def kamera_bild(entity):
    """Kamerabild aus HA – nur für Kameras, die in einem Layout als Baustein stehen."""
    if not any(el["typ"] == "kamera" and el["optionen"]["entity"] == entity
               for l in einst()["layouts"] for el in l["elemente"]):
        return None
    import urllib.request
    req = urllib.request.Request(einst()["ha"]["url"] + f"/api/camera_proxy/{entity}",
                                 headers={"Authorization": "Bearer " + ha._gueltiger_token()})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read(8_000_000)


def ha_schleife():
    # Update von ≤ 0.6: dort stand immer eine Wetter-Entität drin (Voreinstellung). Ist HA beim ersten Abruf nicht
    # erreichbar, auf das eigene Wetter umstellen – sonst bliebe das Wetter leer.
    try:
        roh = json.load(open(E.PFAD)).get("anzeige", {})
        alt_ohne_quelle = "wetter_quelle" not in roh
    except Exception:
        alt_ohne_quelle = False
    erster = True
    while True:
        try:
            teil = holen()
            zustand["ha_fehler"] = None
            zustand["ha_fehler_code"] = None
            with sperre:
                zustand["ha_teil"] = teil
        except Exception as ex:
            zustand["ha_fehler"] = str(ex)[:300]
            zustand["ha_fehler_code"] = (getattr(ex, "code", "") or "unbekannt", getattr(ex, "detail", "") or str(ex)[:200])
            if erster and alt_ohne_quelle and einst()["anzeige"]["wetter_quelle"] == "ha":
                with einst_sperre:                              # Audit D1
                    zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), {"anzeige": {"wetter_quelle": "met"}}))
                wetter_neu.set()
        erster = False
        time.sleep(15)


def datei_mit_range(h, pfad, typ):
    try:
        groesse = os.path.getsize(pfad)
        f = open(pfad, "rb")
    except OSError:
        return h.antwort(404, {"ok": False})
    with f:
        start, ende = 0, groesse - 1
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", h.headers.get("Range", "") or "")
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1)); ende = int(m.group(2)) if m.group(2) else groesse - 1
            else:
                start = max(0, groesse - int(m.group(2)))
            if start >= groesse:
                h.send_response(416); h.send_header("Content-Range", f"bytes */{groesse}"); h.end_headers(); return
            ende = min(ende, groesse - 1)
            h.send_response(206); h.send_header("Content-Range", f"bytes {start}-{ende}/{groesse}")
        else:
            h.send_response(200)
        h.send_header("Content-Type", typ); h.send_header("Accept-Ranges", "bytes")
        h.send_header("Content-Length", str(ende - start + 1)); h.send_header("Cache-Control", "no-cache")
        h.end_headers()
        f.seek(start)
        rest = ende - start + 1
        try:
            while rest > 0:
                teil = f.read(min(1 << 20, rest))
                if not teil:
                    break
                h.wfile.write(teil); rest -= len(teil)
        except OSError:
            pass


def mjpeg_anfrage(q):
    """Adresse und Kopfzeilen für eine MJPEG-Kamera; Benutzer:Passwort in der Adresse -> Basic-Anmeldung."""
    kopf = {"User-Agent": Q.UA}
    kopf.update({k["name"]: k["wert"] for k in q["kopf"]})
    url, pw = Q._url_passwort(q["url"], "")
    if pw is not None:
        t = urllib.parse.urlsplit(q["url"])
        kopf["Authorization"] = "Basic " + base64.b64encode(f"{urllib.parse.unquote(t.username or '')}:{urllib.parse.unquote(pw)}".encode()).decode()
        url = urllib.parse.urlunsplit(t._replace(netloc=t.hostname + (f":{t.port}" if t.port else "")))
    return url, kopf


def mjpeg_weiterleiten(h, qid):
    q = next((x for x in einst()["quellen"] if x["id"] == qid and x["art"] == "video" and x["aktiv"]), None)
    if not q or Q.video_format(q) != "mjpeg":
        return h.antwort(404, {"ok": False})
    url, kopf = mjpeg_anfrage(q)
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=kopf), timeout=10)
    except Exception:
        return h.antwort(502, {"ok": False})
    with r:
        h.send_response(200)
        h.send_header("Content-Type", r.headers.get("Content-Type", "multipart/x-mixed-replace"))
        h.send_header("Cache-Control", "no-store")
        h.end_headers()
        try:
            while True:
                teil = r.read1(65536) if hasattr(r, "read1") else r.read(65536)
                if not teil:
                    break
                h.wfile.write(teil)
        except (OSError, ValueError):
            pass


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_kanaele import alarm_fuer, durchsage_fuer, meldung_fuer   # noqa: E402
from api_layouts import ENTWUERFE, fotograf, webbild_auftrag   # noqa: E402
from api_medien import GALERIE, PDF_ORDNER, galerie_im_layout, mt_ok   # noqa: E402
from api_playlists import pl_medien, pl_ordner, pl_stand   # noqa: E402
from kette import takt   # noqa: E402
from kern import einst_sperre, NETZ, VERSION, einst, fernseher, ha, layout_fuer, met, qn, sperre, streams, wetter_neu, zeit_neu, zustand   # noqa: E402
