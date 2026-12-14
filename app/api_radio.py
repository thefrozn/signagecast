# SignageCast – Datendienst, Ding „Radio“: Radiosender und ihr Puffer.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import queue, radio, re, threading, time
import einstellungen as E
import meldung as M


def radio_weiterleiten(handler, tv_id, sender_id):
    """Radio mit Puffer: den Sender selbst abholen, erst puffer_s Sekunden sammeln und dem Browser auf einen Schlag
    geben, danach laufend weiterreichen – so ist der Browser immer puffer_s voraus und überbrückt Aussetzer des
    Senders. Bricht die Verbindung zum Sender ab, wird ohne Wissen des Browsers neu verbunden."""
    import urllib.request
    e = einst()
    t = fernseher(tv_id)
    sender = next((x for x in e["radio"]["sender"] if x["id"] == sender_id), None)
    if not t or not sender or t["radio_sender"] != sender_id:
        return handler.antwort(404, {"ok": False})
    puffer_s = e["radio"]["puffer_s"]
    daten, ende, typ = queue.Queue(maxsize=4000), threading.Event(), {}

    def holen_sender():
        while not ende.is_set():
            try:
                req = urllib.request.Request(sender["url"], headers=dict(radio.UA, **{"Icy-MetaData": "0"}))
                with urllib.request.urlopen(req, timeout=15) as r:
                    typ.setdefault("ct", (r.headers.get("Content-Type") or "audio/mpeg").split(";")[0])
                    while not ende.is_set():
                        stueck = r.read(8192)
                        if not stueck:
                            break
                        daten.put(stueck, timeout=30)
            except Exception:
                pass
            if not ende.is_set():
                zustand.setdefault("radio_neu", {})[tv_id] = zustand.get("radio_neu", {}).get(tv_id, 0) + 1
                ende.wait(2)              # kurz warten, dann neu verbinden
    threading.Thread(target=holen_sender, daemon=True).start()
    try:
        vorlauf, bis = [], time.time() + puffer_s
        while time.time() < bis or not vorlauf:
            try:
                vorlauf.append(daten.get(timeout=max(0.2, bis - time.time())))
            except queue.Empty:
                if time.time() > bis + 30:
                    return handler.antwort(502, {"ok": False})
        handler.send_response(200)
        handler.send_header("Content-Type", typ.get("ct", "audio/mpeg"))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(b"".join(vorlauf))
        while True:
            try:
                handler.wfile.write(daten.get(timeout=60))
            except queue.Empty:
                break                         # Sender eine Minute stumm: Browser verbindet selbst neu
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass                                  # Browser hat aufgehört (Senderwechsel, Seite neu)
    finally:
        ende.set()


class RadioRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_radio_vorschlaege(self, pfad, q):
        try:
            st = einst()["standort"]
            return self.antwort(200, dict(radio.vorschlaege(st["breite"], st["laenge"], einst()["radio"]["region_woerter"]), ok=True))
        except Exception as ex:
            return self.antwort(200, {"ok": False, "fehler": str(ex)})

    def get_radio_suche(self, pfad, q):
        try:
            return self.antwort(200, {"ok": True, "sender": radio.suchen((q.get("name") or [""])[0])})
        except Exception as ex:
            return self.antwort(200, {"ok": False, "fehler": str(ex)})

    def post_radio_sender(self, p, d):
        url = radio.adresse_pruefen(d.get("url", ""))
        with einst_sperre:                              # Audit D1
            e = einst()
            sender = e["radio"]["sender"] + [{"id": radio.neue_id(), "name": str(d.get("name") or "").strip()[:60] or url[:60], "url": url}]
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(e, {"radio": {"sender": sender}}))
        return {"sender": sender[-1], "einstellungen": einst_aussen()}

    def post_radio_playlist(self, p, d):
        # Inhalt einer M3U/PLS-Datei: jeden Eintrag prüfen (parallel) und die gültigen als Sender übernehmen
        from concurrent.futures import ThreadPoolExecutor
        eintraege = radio.playlist_lesen(d.get("text", ""))

        def pruefen(nu):
            try:
                return nu[0], radio.adresse_pruefen(nu[1]), None
            except ValueError as ex:          # als Meldung mit Kennung – die Verwaltung übersetzt (seit 0.23.3)
                return nu[0], nu[1], ex
        with ThreadPoolExecutor(max_workers=4) as pool:
            ergebnis = list(pool.map(pruefen, eintraege))
        with einst_sperre:                              # Audit D1 (die Prüfung oben läuft ohne Sperre)
            e = einst()
            vorhanden = {x["url"] for x in e["radio"]["sender"]}
            neu = [{"id": radio.neue_id(), "name": (n or u)[:60], "url": u} for n, u, f in ergebnis if not f and u not in vorhanden]
            if neu:
                zustand["einstellungen"] = E.speichern(E.zusammenfuehren(e, {"radio": {"sender": e["radio"]["sender"] + neu}}))
        return {"neu": [x["name"] for x in neu], "fehler": [f"{n or u}: {f}" for n, u, f in ergebnis if f],
                "fehler_m": [dict(M.als_dict(f), name=n or u) for n, u, f in ergebnis if f],
                "doppelt": sum(1 for n, u, f in ergebnis if not f and u in vorhanden), "einstellungen": einst_aussen()}

    def post_radio_sender_x(self, p, d):
        m = re.fullmatch(r"/api/radio/sender/([a-z0-9]{4,12})", p)
        if m:                                     # Sender bearbeiten: Name und/oder Adresse (neue Adresse wird geprüft)
            e = einst()
            alt = next((x for x in e["radio"]["sender"] if x["id"] == m.group(1)), None)
            if not alt:
                raise KeyError("Sender nicht gefunden")
            url = alt["url"]
            if str(d.get("url", "")).strip() and str(d["url"]).strip() != alt["url"]:
                url = radio.adresse_pruefen(d["url"])
            name = str(d.get("name") or "").strip()[:60] or alt["name"]
            with einst_sperre:                          # Audit D1: frisch lesen – die Adressprüfung oben läuft ohne Sperre
                e = einst()
                sender = [dict(x, name=name, url=url) if x["id"] == alt["id"] else x for x in e["radio"]["sender"]]
                zustand["einstellungen"] = E.speichern(E.zusammenfuehren(e, {"radio": {"sender": sender}}))
            return {"einstellungen": einst_aussen()}

    def post_radio_sender_x_entfernen(self, p, d):
        m = re.fullmatch(r"/api/radio/sender/([a-z0-9]{4,12})/entfernen", p)
        if m:
            with einst_sperre:                          # Audit D1
                e = einst()
                sender = [x for x in e["radio"]["sender"] if x["id"] != m.group(1)]
                tvs = [dict(t, radio_sender="" if t["radio_sender"] == m.group(1) else t["radio_sender"]) for t in e["fernseher"]]
                zustand["einstellungen"] = E.speichern(E.zusammenfuehren(e, {"radio": {"sender": sender}, "fernseher": tvs}))
            return {"einstellungen": einst_aussen()}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/radio/vorschlaege'], 33, 'get_radio_vorschlaege'),
    ('GET', 'exakt', ['/api/radio/suche'], 34, 'get_radio_suche'),
    ('POST', 'exakt', ['/api/radio/sender'], 58, 'post_radio_sender'),
    ('POST', 'exakt', ['/api/radio/playlist'], 61, 'post_radio_playlist'),
    ('POST', 'regex', ['/api/radio/sender/([a-z0-9]{4,12})'], 62, 'post_radio_sender_x'),
    ('POST', 'regex', ['/api/radio/sender/([a-z0-9]{4,12})/entfernen'], 63, 'post_radio_sender_x_entfernen'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from kern import einst_sperre, einst, einst_aussen, fernseher, zustand   # noqa: E402
