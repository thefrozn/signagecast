# SignageCast – Datendienst, Ding „Geräte“: Player (Pi, PC, Browser), Offline-Kopie, Samsung.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import os, re, socket, threading, time
import fernnetz as FN
import fernwartung as FW
import meldung as M
import offline as OFF
import pdf as PDF
import player as PL
import stimmung as STI


# ---------- Raspberry-Pi-Player (seit 0.23) ----------
def player_antwort(g, bericht, ip):
    t = next((t for t in einst()["fernseher"] if t["id"] == g["tv"]), None)
    stream = {"port": PL.daten["stream_port"] or HLS_PORT, "pfad": t["id"]} if t else None
    bildschirm = schalten_soll(t) if t and g["cec_zeitplan"] else None
    antwort = PL.melden(g, bericht, ip, stream, bildschirm)
    if isinstance(bericht, dict) and isinstance(bericht.get("offline"), dict):   # Player mit Offline-Kopie (seit 0.51)
        o = offline_dateien(g)
        antwort["offline"] = {"stand": o["stand"], "grenze_mb": o["grenze_mb"]} if o else {"stand": "", "grenze_mb": 0}
    return antwort


# ---------- Offline-Kopie (seit 0.51) ----------
_offline_merker = {}      # Kanal -> (Zeit, Antwort): die Liste je Kanal höchstens alle 10 s neu aufbauen


def offline_dateien(g):
    """Alles, was der Player dieses Geräts ohne Server braucht (siehe offline.py). None: kein Kanal oder ausgeschaltet."""
    e = einst()
    t = next((t for t in e["fernseher"] if t["id"] == g["tv"]), None)
    grenze = OFF.grenze_mb(PL.daten.get("offline_mb"))
    if not t or not grenze:
        return None
    alt = _offline_merker.get(t["id"])
    if alt and time.time() - alt[0] < 10 and alt[1]["grenze_mb"] == grenze:
        return alt[1]
    ein = [(a, p, OFF.RANG_SEITE) for a, p in OFF.www_dateien(WWW)]
    ls = OFF.layouts_fuer(t, e["layouts"])
    ein += [("/bild/" + n, os.path.join(BILDER, n), OFF.RANG_LAYOUT) for n in OFF.bild_namen(ls)]
    ordner_da = {o["id"] for o in e["galerie"]["ordner"]}
    for l in ls:
        for x in l.get("elemente", []):
            d = x["optionen"].get("datei") if x["typ"] == "pdf" else None
            if d and PDF.NAME.fullmatch(d):
                ein += [(f"/pdf/{d}/{n}.jpg", os.path.join(PDF_ORDNER, d, f"{n}.jpg"), OFF.RANG_GALERIE)
                        for n in range(1, PDF.seiten(PDF_ORDNER, d) + 1)]
        for oid in galerie_im_layout(l):
            if oid in ordner_da:
                ein += _pl_offline(oid)
    for sv in STI.benutzt(ls):                    # seit 0.91: Clips des Bausteins „Stimmung“ (nur geladene, geprüfte)
        if STI.vorhanden(sv):
            ein.append((f"/stimmung/{sv}.mp4", STI.datei(sv), OFF.RANG_LAYOUT))
        else:
            STI.anstossen(sv)
    if t["video"]:
        if t.get("medien_playlist") in ordner_da:   # seit 0.74: eigene Medien des Videofensters aus einer Playlist
            ein += [(a, p, OFF.RANG_MEDIEN) for a, p, _ in _pl_offline(t["medien_playlist"])]
        else:
            ein += [("/medien/" + m["datei"], os.path.join(MEDIEN, m["datei"]), OFF.RANG_MEDIEN) for m in e["medien"] if m["aktiv"]]
        for x in e["einspieler"]:                  # seit 0.74: Einspieler mit einer Playlist
            if x["aktiv"] and x["quelle"] == "playlist" and x["playlist"] in ordner_da and (not x["fernseher"] or t["id"] in x["fernseher"]):
                ein += [(a, p, OFF.RANG_MEDIEN) for a, p, _ in _pl_offline(x["playlist"])]
    dateien = OFF.liste(ein)
    antwort = {"ok": True, "stand": OFF.stand(dateien, VERSION, grenze), "version": VERSION, "grenze_mb": grenze, "dateien": dateien}
    _offline_merker[t["id"]] = (time.time(), antwort)
    return antwort


def _pl_offline(oid):
    """Dateien einer Playlist (und ihrer Ersatz-Playlist) für die Offline-Kopie: Bilder/PDF-Seiten mit Rang Galerie, Videos
    (seit 0.74) mit Rang Medien – reicht der Platz nicht, fallen sie zuerst weg."""
    o = next((x for x in einst()["galerie"]["ordner"] if x["id"] == oid), {})
    aus = []
    for p in [oid] + ([o["ersatz"]] if o.get("ersatz") and o["ersatz"] != oid else []):
        for f in pl_folien(p, alle=True):
            rang = OFF.RANG_MEDIEN if f.get("v") else OFF.RANG_GALERIE
            aus += [("/" + u, pl_pfad(u), rang) for u in (f["u"], f.get("h")) if u and pl_pfad(u)]
    return aus


def player_hinweise(g):
    """Hinweise am Gerät: Passt der Fernseher zum Gerät (_hinweise_geraet), dazu seit 0.93 die des Bausteins „Stimmung“."""
    try:
        return _hinweise_geraet(g) + stimmung_hinweise(g)
    except (TypeError, ValueError, AttributeError):   # unsinniger Gerätebericht: ohne Hinweise statt kaputter Geräteliste
        return []


def stimmung_hinweise(g):
    """Seit 0.93: Hinweise des Bausteins „Stimmung“ (stimmung.hinweise) – im Stream gilt, was der Browser des Servers meldet."""
    t = next((t for t in einst()["fernseher"] if t["id"] == g["tv"]), None)
    if not t:
        return []
    modus = PL.modus_fuer(g)
    return STI.hinweise(OFF.layouts_fuer(t, einst()["layouts"]), modus, g["id"] if modus == "direkt" else "kette:" + t["id"],
                        t["aufloesung"])


def _hinweise_geraet(g):
    """Passt der Fernseher zum Pi? Pi 3/Zero 2 W: nur H.264 bis Full HD; Pi 5: H.264 nur per CPU (kein 4K).
    PC und Browser-Gerät (seit 0.36): keine Codec-Hinweise (Intel/AMD dekodieren beides, der Browser ist unbekannt)."""
    t = next((t for t in einst()["fernseher"] if t["id"] == g["tv"]), None)
    if not t:
        return ["pi_kein_tv"]
    if g.get("modell") == PL.BROWSER:
        return []
    b = (PL.stand.get(g["id"]) or {}).get("bericht") or {}
    modell = b.get("modell") or ""
    if g.get("modell") == "pc" or b.get("plattform") == "pc":
        h = ["pi_heiss"] if (b.get("temperatur") or 0) >= 90 else []
        if PL.online(g["id"]) and b.get("hdmi") is False:
            h.append("pc_kein_bildschirm")
        if g.get("anzeige_modus") == "direkt" and b.get("rueckfall"):
            h.append("pi_direkt_rueckfall")
        if b.get("plattform") == "pi":
            h.append("pc_ist_pi")
        elif g.get("modell") != "pc":
            h.append("pi_ist_pc")
        return h
    klasse = "pi3" if re.search(r"Pi 3|Zero 2", modell) else "pi5" if "Pi 5" in modell else g["modell"] if not modell else "pi4"
    hoehe = 2160 if t["aufloesung"] == 2160 and encoder_fuer(t) != "software" else 1080
    h = []
    if klasse == "pi3" and codec_fuer(t) == "h265":
        h.append("pi_h265")
    if klasse == "pi3" and hoehe == 2160:
        h.append("pi_4k")
    if klasse == "pi5" and codec_fuer(t) == "h264" and hoehe == 2160:
        h.append("pi5_h264_4k")
    if b.get("drossel") not in (None, "", "0x0"):
        h.append("pi_strom")
    if (b.get("temperatur") or 0) >= 80:
        h.append("pi_heiss")
    if PL.online(g["id"]) and b.get("hdmi") is False:
        h.append("pi_kein_hdmi")
    if g.get("anzeige_modus") == "direkt":       # Direktmodus (seit 0.24)
        if klasse == "pi3":
            h.append("pi_direkt_pi3")
        elif b.get("browser") is False:
            h.append("pi_direkt_kein_browser")
        elif b.get("rueckfall"):
            h.append("pi_direkt_rueckfall")
        if klasse != "pi3" and PL.ram_knapp_direkt(b.get("ram_mb")):
            h.append("pi_direkt_ram")     # nur Hinweis (seit 0.34): Chromium samt Cache liegt mit Schreibschutz im RAM
    return h


def player_server():
    """Adresse, unter der die Pis den Server erreichen: eingestellt, sonst eigene IP mit Webhook-Port."""
    ip = eigene_ip()
    if not ip and not CONTAINER:                 # ohne Home Assistant: Adresse der Standardroute (im Container wäre es die interne)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.0.2.1", 9))
                ip = s.getsockname()[0]
        except OSError:
            ip = None
    return PL.daten["server"] or (f"http://{ip}:{WEBHOOK_PORT}" if ip else "")


def player_schleife():
    """Jede Minute: Ausfall eines Players melden (5 min ohne Meldung), sonntags 3 Uhr Systemupdates anstoßen."""
    weg = {}
    while True:
        time.sleep(60)
        try:
            for g in PL.daten["geraete"]:
                s = PL.zuletzt(g["id"])                # Agent: letzte Meldung; Browser-Gerät: letzter Datenabruf
                if s and time.time() - s > 300:
                    if not weg.get(g["id"]):
                        weg[g["id"]] = True
                        melder.melden("player-" + g["id"], "ausfall", "player_aus", name=g["name"])
                elif s:
                    weg.pop(g["id"], None)
                    melder.vorbei("player-" + g["id"], "player_wieder", name=g["name"])
            PL.wochenpflege()
        except Exception as ex:
            print("Player:", ex, flush=True)


def samsung_schleife():
    """Seit 0.71: alle 30 s Zustand der Samsung-Geräte (an/aus, erreichbar) und – wenn eingeschaltet – die Seite von
    selbst öffnen, sobald der Fernseher an ist, aber nichts mehr abruft."""
    time.sleep(20)
    while True:
        try:
            for name in PL.fs_pruefen(player_server().rstrip("/") + "/samsung"):
                PROTOKOLL.eintragen("SignageCast", "system", "samsung_geoeffnet", name)
        except Exception as f:                  # nie die Schleife verlieren
            print("Samsung-Fernsteuerung:", f, flush=True)
        time.sleep(30)


class GeraeteRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def player_post(self, p, d):
        tvs = {t["id"] for t in einst()["fernseher"]}
        if p == "/api/player/neu":
            return {"geraet": PL.neu(d, tvs)["id"]}
        if p == "/api/player/koppeln":                # Code vom Fernseher eingeben (seit 0.25), seit 0.70 auch „Annehmen“
            return {"geraet": PL.koppeln(d.get("code"), {"name": d.get("name", ""), "tv": d.get("tv", "")}, tvs,
                                         kennung=str(d.get("kennung", ""))[:64])["id"]}
        if p == "/api/player/ablehnen":               # seit 0.70: wartendes Gerät abweisen
            PL.ablehnen(str(d.get("kennung", ""))[:64])
            return {}
        if p == "/api/player/sammel-image":           # Image für mehrere Geräte, ohne Schlüssel (seit 0.25; PC seit 0.36)
            if d.get("fern"):                        # anderer Standort nur je Gerät (kein Schlüssel für viele)
                raise M.Meldung("fn_nur_geraet")
            kennung = PL.herunterladen_vorbereiten("", d.get("wlan"), str(d.get("server") or player_server()), bool(d.get("fernwartung")),
                                                   art=d.get("art"), form=d.get("form", "gz"))
            return {"kennung": kennung, "datei": PL.dateiname_fuer(kennung)}
        if p == "/api/player/basis-laden":
            art = "pc" if d.get("art") == "pc" else "pi"
            threading.Thread(target=PL.basis_laden, args=(VERSION, art), daemon=True).start()
            return {}
        if p == "/api/player/einstellungen":
            PL.einstellen(d)
            return {}
        if p == "/api/player/wlan-vergessen":
            PL.wlan_vergessen(str(d.get("ssid", "")))
            return {}
        m = re.fullmatch(r"/api/player/([0-9a-f]{8})/terminal/(start|ein|ende)", p)
        if m:                                        # Fernwartung (seit 0.33)
            return self.terminal_post(m.group(1), m.group(2), d)
        m = re.fullmatch(r"/api/player/([0-9a-f]{8})/samsung", p)
        if m:                                        # seit 0.71: Samsung-Fernseher übers Netzwerk steuern
            PL.fernsteuerung(m.group(1), str(d.get("aktion", "")), player_server().rstrip("/") + "/samsung", d.get("wert"))
            return {}
        m = re.fullmatch(r"/api/player/([0-9a-f]{8})/(aendern|entfernen|befehl|wlan|image|link-neu)", p)
        if not m:
            raise KeyError(p)
        gid, art = m.groups()
        if art == "aendern":
            PL.aendern(gid, d, tvs, verwaltung_wer(self))
        elif art == "entfernen":
            g = PL.entfernen(gid)
            f = (g or {}).get("fern")
            if f and f.get("art") == "link":         # seit 0.42: kein API-Zugang – der Player meldet sich selbst ab
                return {"fern": "link", "fern_ip": f.get("ip", "")}
            if f:                                    # seit 0.41: auch aus dem Tailnet (sonst bliebe nur der Weg zum Server)
                try:
                    if not FERN.aktiv() or FERN.k["art"] != f.get("art"):
                        raise FN.Fehler("fn_aus")
                    name = FERN.entfernen(f.get("ip")) if f.get("ip") else None
                    if not f.get("ip"):
                        FERN.schluessel_zurueck(f.get("kennung"))
                    return {"fern": "entfernt" if name or not f.get("ip") else "nicht_gefunden"}
                except FN.Fehler as x:
                    print("Fernnetz beim Entfernen:", x.code, x.innen, flush=True)
                    return {"fern": "fehler", "fern_text": str(M.Meldung(x.code, d=x.innen))}
        elif art == "befehl":
            PL.befehl(gid, str(d.get("art", "")), verwaltung_wer(self))
        elif art == "wlan":
            PL.wlan_wechseln(gid, d.get("wlan") or {}, verwaltung_wer(self))
        elif art == "image":
            server, f = str(d.get("server") or player_server()), None
            if d.get("fern"):                        # seit 0.41: anderer Standort – Einmal-Schlüssel fürs Tailnet
                g = PL.geraet(gid)
                if not g or g.get("modell") == PL.BROWSER:
                    raise M.Meldung("pi_unbekannt" if not g else "pi_browser_befehl")
                if not FERN.aktiv():
                    raise M.Meldung("fn_aus")
                fern_sicher()
                if FERN.k["art"] == "link":          # seit 0.42: Player meldet sich per Link an (kein Schlüssel)
                    f = {"art": "link", "lan": server, "tag": FERN.k["tag"], "kennung": "", "login": FERN.k["url"]}
                else:
                    schluessel, kid = fern(FERN.schluessel, "SignageCast " + g["name"])
                    f = {"art": FERN.k["art"], "schluessel": schluessel, "kennung": kid,
                         "login": FERN.k["url"] if FERN.k["art"] == "headscale" else ""}
                server = f"http://{FERN.k['server']}:{WEBHOOK_PORT}"
            try:
                kennung = PL.herunterladen_vorbereiten(gid, d.get("wlan"), server, bool(d.get("fernwartung")),
                                                       form=d.get("form", "gz"), fern=f)
            except M.Meldung:
                if f and f["kennung"]:                   # Schlüssel nicht ungenutzt liegen lassen
                    try:
                        FERN.schluessel_zurueck(f["kennung"])
                    except FN.Fehler:
                        pass
                raise
            if f:
                alt = PL.fern_merken(gid, f)
                if alt and alt != f["kennung"]:
                    try:
                        FERN.schluessel_zurueck(alt)         # voriger Schlüssel, nie benutzt
                    except FN.Fehler as x:
                        print("Fernnetz: alter Schlüssel nicht zurückgezogen:", x.code, x.innen, flush=True)
            return {"kennung": kennung, "datei": PL.dateiname_fuer(kennung)}
        elif art == "link-neu":                      # Browser-Gerät: neuer Link, der alte gilt nicht mehr (seit 0.36)
            PL.link_neu(gid)
        return {}

    def terminal_post(self, gid, art, d):
        g = PL.geraet(gid)
        if not g:
            raise M.Meldung("pi_unbekannt")
        if art == "start":
            b = (PL.stand.get(gid) or {}).get("bericht") or {}
            if not PL.online(gid):
                raise M.Meldung("pi_offline")
            if "fernwartung" not in b:
                raise M.Meldung("pi_fernwartung_alt")
            return {"sid": FW.starten(g, bool(b.get("fernwartung")), d.get("spalten"), d.get("zeilen"), d.get("wer"))}
        if art == "ein":
            return {"offen": FW.eingabe(gid, str(d.get("sid", "")), d.get("text") or "", d.get("spalten"), d.get("zeilen"))}
        return {"beendet": FW.beenden(gid, str(d.get("sid", "")))}

    def get_player(self, pfad, q):
        return self.antwort(200, {"ok": True, "jetzt": int(time.time()), "geraete": PL.liste(player_hinweise), "basis": PL.basis_info("pi", VERSION), "basis_pc": PL.basis_info("pc", VERSION),
                                  "wlan": [n["ssid"] for n in PL.daten["wlan"]], "server": PL.daten["server"],
                                  "server_auto": player_server() if not PL.daten["server"] else "", "stream_port": PL.daten["stream_port"],
                                  "offline_mb": OFF.grenze_mb(PL.daten.get("offline_mb")), "hdmi_moeglich": PL.hdmi_moeglich() and not CONTAINER,
                                  "hls_port": HLS_PORT, "webhook_port": WEBHOOK_PORT, "container": CONTAINER, "wartend": PL.wartend(),
                                  "ohne_grafik": ohne_grafik(),
                                  "fern": {"art": FERN.k["art"], "server": FERN.k["server"]} if FERN.aktiv() else None})

    def get_player_image(self, pfad, q):
        # Image je Gerät als Datenstrom (.img.gz, ohne Länge, endet mit der Verbindung)
        kennung = (q.get("t") or [""])[0]
        e = PL.einmal.get(kennung)
        g = PL.geraet(e["id"]) if e and e["id"] else None
        meta = PL.basis_meta(e.get("art", "pi")) if e else None
        if not e or (e["id"] and not g) or not meta:
            return self.antwort(404, {"ok": False, "fehler": str(M.Meldung("pi_link_alt"))})
        self.send_response(200)
        if e.get("form") == "iso":                 # PC-Player roh als ISO (seit 0.36): Länge bekannt
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(meta["groesse"]))
        else:
            self.send_header("Content-Type", "application/gzip")
        self.send_header("Content-Disposition", f'attachment; filename="{PL.dateiname_fuer(kennung)}"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            PL.image_schreiben(kennung, self.wfile.write, einst()["sprache"] or "de", wirksame_zeitzone())
        except (OSError, M.Meldung) as f:
            print("Player-Image:", f, flush=True)
        return

    def get_player_x_terminal_aus(self, pfad, q):
        m = re.fullmatch(r"/api/player/([0-9a-f]{8})/terminal/aus", pfad)
        if m:                                        # Fernwartung: lange Anfrage nach Ausgabe (seit 0.33)
            return self.antwort(200, dict(FW.ausgabe(m.group(1), (q.get("sid") or [""])[0], (q.get("ab") or ["0"])[0]), ok=True))

    def get_player_x_x(self, pfad, q):
        m = re.fullmatch(r"/api/player/([0-9a-f]{8})/(bild|protokoll)", pfad)
        if m:
            if m.group(2) == "bild":                 # seit 0.83 nur im Speicher
                roh = PL.bild(m.group(1))
                if not roh:
                    return self.antwort(404, {"ok": False})
            else:
                try:
                    roh = open(os.path.join(PL.ORDNER, m.group(1) + ".log"), "rb").read()
                except OSError:
                    return self.antwort(404, {"ok": False})
            typ = ("image/png" if roh[:4] == b"\x89PNG" else "image/jpeg") if m.group(2) == "bild" else "text/plain; charset=utf-8"
            return self.antwort(200, roh, typ)

    def post_player(self, p, d):
        if p.startswith("/api/player"):
            return self.player_post(p, d)


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/player'], 19, 'get_player'),
    ('GET', 'exakt', ['/api/player/image'], 22, 'get_player_image'),
    ('GET', 'regex', ['/api/player/([0-9a-f]{8})/terminal/aus'], 20, 'get_player_x_terminal_aus'),
    ('GET', 'regex', ['/api/player/([0-9a-f]{8})/(bild|protokoll)'], 21, 'get_player_x_x'),
    ('POST', 'praefix', ['/api/player'], 66, 'post_player'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_einstellungen import melder   # noqa: E402
from api_kanaele import schalten_soll   # noqa: E402
from api_medien import GALERIE, MEDIEN, PDF_ORDNER, galerie_im_layout   # noqa: E402
from api_playlists import pl_folien, pl_pfad   # noqa: E402
from api_system import eigene_ip, verwaltung_wer   # noqa: E402
from kern import BILDER, CONTAINER, FERN, HLS_PORT, PROTOKOLL, VERSION, WWW, einst, fern, fern_sicher   # noqa: E402
from kette import codec_fuer, encoder_fuer, ohne_grafik   # noqa: E402
from tvseite import wirksame_zeitzone   # noqa: E402
from webhook import WEBHOOK_PORT   # noqa: E402
