#!/usr/bin/env python3
# SignageCast – Datendienst. Liefert die TV-Seite (www/) und ihre Daten, führt die Streamliste, sucht neue Streams,
# misst die Qualität (Wache) und bietet der Verwaltung (Cockpit-Erweiterung) eine kleine API.
# Lauscht nur auf 127.0.0.1:8080 – von außen ist nur der fertige Videostream (MediaMTX) und Cockpit erreichbar.
# Im Docker-/Podman-Container (SC_BETRIEB=container) gibt es kein Cockpit: dann liefert verwaltung.py die Verwaltung
# selbst aus (eigene Anmeldung, Port SC_VERWALTUNG_PORT) und reicht ihre Anfragen hierher weiter.
# Nur Python-Standardbibliothek.
# Seit 0.72.2 ist diese Datei nur noch der Einstieg (Start der Schleifen und Server); der Dienst selbst steht in
# kern.py, tvseite.py, kette.py, webhook.py, http_basis.py und je Ding der UI-Regel in api_*.py.
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import signal, ssl, threading, wache
from streams import DATEN
import hardware as HW
import player as PL
from kern import NETZ, PultServer, Server, einst, qn, streams, zustand   # noqa: E402
from tvseite import ha_schleife, kalender_schleife, unwetter_schleife, verlauf_ha_schleife, wetter_schleife, zeit_schleife, zeitzone_setzen   # noqa: E402
from kette import ausgabe_schleife, kette_laeuft, ohne_grafik, render_schreiben   # noqa: E402
from api_kanaele import schalten_schleife   # noqa: E402
from api_geraete import player_schleife, samsung_schleife   # noqa: E402
from api_layouts import fotograf   # noqa: E402
from api_medien import einspieler_schleife, pdf_schleife   # noqa: E402
from api_live import streams_schleife, suche_schleife, vorab_schleife   # noqa: E402
from api_einstellungen import benachrichtigung_schleife, tls_zertifikat   # noqa: E402
from api_speicherorte import abgleich_schleife   # noqa: E402
from api_sicherung import sicherung_schleife   # noqa: E402
from api_system import cpu_schleife, todo_schleife, update_auto_schleife, update_schleife   # noqa: E402
from webhook import WEBHOOK_PORT, WebhookBearbeiter   # noqa: E402
from http_basis import Bearbeiter   # noqa: E402
# Nur für Tests und den Prüfstand (tests/endpunkte_lauf.py), die diese Namen bisher über dienst ansprechen –
# entfällt, sobald sie direkt aus den Teilen importieren (Sprint 0, Ziel 3).
from kern import FERN, KI, ORTE, PROTOKOLL, VERSION, WWW, einst_aussen, fernseher, ha, layout_fuer, layout_vorrang, tailscale_hier   # noqa: E402,F401
from tvseite import tv_daten   # noqa: E402,F401
from kette import fernseher_reste_entfernen   # noqa: E402,F401
from api_kanaele import meldung_beenden, meldung_fuer, meldung_setzen, nach_einschalten, pult_sitzungen, schalten_stand, vorrang_beenden, vorrang_setzen, zustand_abfragen   # noqa: E402,F401
from api_layouts import ENTWUERFE   # noqa: E402,F401
from api_medien import GALERIE, MEDIEN   # noqa: E402,F401
from api_einstellungen import KI_DATEIEN, KI_FEHLVERSUCHE, TLS_ORDNER, mcpb_bauen   # noqa: E402,F401
from api_speicherorte import abgleich_status, galerie_abgleichen   # noqa: E402,F401
from api_sicherung import SICHERUNGEN   # noqa: E402,F401
from api_system import ABLAGE, ABLAGE_MAX, eigene_ip, geaenderte_dinge, protokoll_verwaltung, todo_warnungen   # noqa: E402,F401
from webhook import tv_koppel_versuche, webhook_versuche   # noqa: E402,F401


def main():
    os.makedirs(DATEN, exist_ok=True)
    render_schreiben(einst())
    zeitzone_setzen()
    PL.hdmi_erststart([t["id"] for t in einst()["fernseher"]], "Dieser Rechner (HDMI)" if einst().get("sprache") != "en" else "This computer (HDMI)")
    try:
        n = streams.einsortieren()                # seit 0.37: nach dem Update alte Funde gleich in ihre Kategorien
        if n:
            print(f"Streams einsortiert: {n}", flush=True)
    except Exception as ex:
        print("Einsortieren:", ex, flush=True)

    def beenden(*_):
        # Verlauf (Diagramme) beim Stoppen/Update sichern – sonst fehlen bis zu 5 min Werte
        if qn.verlauf:
            qn.verlauf.speichern()
        os._exit(0)
    signal.signal(signal.SIGTERM, beenden)
    signal.signal(signal.SIGINT, beenden)

    def kodierung():
        zustand["kodierung"] = HW.pruefen()
        k = zustand["kodierung"]
        PL.OHNE_GRAFIK = ohne_grafik()
        print(f"Kodierung: {k['art']} ({k['codec']}, bis {k['max_hoehe']}p)" + (f" – {k['grund']}" if k.get("grund") else ""), flush=True)
        render_schreiben(einst())
    threading.Thread(target=kodierung, daemon=True).start()
    try:
        tls = tls_zertifikat()
        if tls:
            try:
                k = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                k.minimum_version = ssl.TLSVersion.TLSv1_2
                k.load_cert_chain(*tls)
                PultServer.tls = k
            except (OSError, ssl.SSLError) as f:
                print(f"TLS für den Pult-Port nicht verfügbar: {f}", flush=True)
        webhook_server = PultServer(("0.0.0.0", WEBHOOK_PORT), WebhookBearbeiter)
        threading.Thread(target=webhook_server.serve_forever, daemon=True).start()
    except OSError as f:
        print(f"Webhook-Port {WEBHOOK_PORT} nicht verfügbar: {f}", flush=True)
    if os.environ.get("SC_VERWALTUNG_PORT"):
        import verwaltung
        threading.Thread(target=verwaltung.starten, args=(int(os.environ["SC_VERWALTUNG_PORT"]),), daemon=True).start()
    for ziel in (ha_schleife, streams_schleife, vorab_schleife, suche_schleife, cpu_schleife, kalender_schleife, einspieler_schleife, update_schleife,
                 wetter_schleife, zeit_schleife, qn.schleife, verlauf_ha_schleife, sicherung_schleife,
                 update_auto_schleife, unwetter_schleife, benachrichtigung_schleife, fotograf.schleife,
                 pdf_schleife, schalten_schleife, player_schleife, todo_schleife, samsung_schleife, NETZ.schleife, ausgabe_schleife, abgleich_schleife):
        threading.Thread(target=ziel, daemon=True).start()
    threading.Thread(target=wache.schleife, daemon=True,
                     args=(streams, zustand, lambda: [(t["id"], wache.BASIS_PORT + t["nr"]) for t in einst()["fernseher"]
                                                      if kette_laeuft(t["id"])])).start()
    Server(("127.0.0.1", int(os.environ.get("SC_PORT", "8080"))), Bearbeiter).serve_forever()


if __name__ == "__main__":
    main()
