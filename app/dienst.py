#!/usr/bin/env python3
# SignageCast – Datendienst. Liefert die TV-Seite (www/) und ihre Daten, führt die Streamliste, sucht neue Streams,
# misst die Qualität (Wache) und bietet der Verwaltung (Cockpit-Erweiterung) eine kleine API.
# Lauscht nur auf 127.0.0.1:8080 – von außen ist nur der fertige Videostream (MediaMTX) und Cockpit erreichbar.
# Die eigene Verwaltung (verwaltung.py, Port 19090) reicht ihre Anfragen hierher weiter: im Docker-/Podman-Container
# (SC_BETRIEB=container, kein Cockpit) immer und per http, sonst seit 0.75 per https, sobald es ein Konto gibt.
# Nur Python-Standardbibliothek.
# Seit 0.72.2 ist diese Datei nur noch der Einstieg (Start der Schleifen und Server); der Dienst selbst steht in
# kern.py, tvseite.py, kette.py, webhook.py, http_basis.py und je Ding der UI-Regel in api_*.py.
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import signal, ssl, threading, wache
from streams import DATEN
import aufruf as AR
import wiedergabe as WG
import datenbank as DB
import hardware as HW
import player as PL
import kompakt as KOMPAKT
import usbspeicher as USBS
from kern import NETZ, ORTE, PultServer, Server, einst, qn, streams, zustand   # noqa: E402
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


def datenbank_start():
    """Seit 0.79: Datenbank prüfen und beim ersten Start die JSON-Dateien übernehmen (umzug.py). Wurde übernommen,
    lesen die Teile, die ihre Daten schon beim Import geladen haben, neu aus der Datenbank."""
    import umzug, kern, api_medien, einstellungen as E
    if umzug.beim_start(DATEN):
        kern.PROTOKOLL.laden()
        kern.VERSIONEN.laden()
        kern.KI.laden()
        api_medien.GALERIE.laden()
        zustand["einstellungen"] = E.laden()


def main():
    os.makedirs(DATEN, exist_ok=True)
    datenbank_start()
    # integrity_check im Hintergrund – bei großer Wiedergabe-Tabelle sonst Minuten ohne daten.json (Audit B11)
    threading.Thread(target=DB.integritaet_pruefen, daemon=True, name="db-pruefung").start()
    render_schreiben(einst())
    zeitzone_setzen()
    # seit 0.86 (aus: alle Geräte im Direktmodus) – nur auf dem Kompakt-Image; eine von dort eingespielte Sicherung ändert
    # auf LXC/ISO/Docker nichts
    import layouts as L
    L.UHR_UNBEKANNT = KOMPAKT.uhr_unbekannt       # seit 0.98 (Inselbetrieb): ohne Uhrzeit keine Zeiträume
    PL.STREAMMODUS = lambda: KOMPAKT.streammodus(einst())
    PL.hdmi_erststart([t["id"] for t in einst()["fernseher"]], "Dieser Rechner (HDMI)" if einst().get("sprache") != "en" else "This computer (HDMI)")
    try:                                          # seit 0.87: Wunschliste der USB-Datenträger (neu installiert, Update)
        USBS.auftrag(ORTE.orte)
    except OSError as ex:
        print("USB-Datenträger:", ex, flush=True)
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
        try:                                      # seit 0.84: Wiedergabeberichte im Puffer nicht verlieren (Update, Neustart)
            WG.schreiben()
        except Exception as ex:                   # noqa: BLE001 – beim Beenden nie hängen bleiben
            print("Wiedergabeberichte beim Beenden:", ex, flush=True)
        try:                                      # seit 0.85: Datenbank sauber schließen (WAL eingearbeitet)
            DB.schliessen()
        except Exception as ex:                   # noqa: BLE001
            print("Datenbank beim Beenden:", ex, flush=True)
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
    import verwaltung
    if os.environ.get("SC_BETRIEB") == "container":   # Docker/Podman: immer, http (TLS macht ein Reverse-Proxy)
        threading.Thread(target=verwaltung.starten, daemon=True).start()
    else:                                             # seit 0.75: https auf 19090, sobald es ein Konto gibt
        verwaltung.einschalten(PultServer.tls)
    PL.bilder_alt()                                   # seit 0.83: alte Bildschirmfotos (Dateien) weg – nur noch im Speicher
    AR.beim_leeren(PL.bilder.clear)                   # … und um Mitternacht mit der Warteschlange vergessen
    for ziel in (ha_schleife, streams_schleife, vorab_schleife, suche_schleife, cpu_schleife, kalender_schleife, einspieler_schleife, update_schleife,
                 wetter_schleife, zeit_schleife, qn.schleife, verlauf_ha_schleife, sicherung_schleife,
                 update_auto_schleife, unwetter_schleife, benachrichtigung_schleife, fotograf.schleife,
                 pdf_schleife, schalten_schleife, player_schleife, todo_schleife, samsung_schleife, NETZ.schleife, ausgabe_schleife, abgleich_schleife,
                 AR.schleife, lambda: WG.schleife(einst)):   # seit 0.83: Aufrufe um Mitternacht vergessen; 0.84: Berichte schreiben
        threading.Thread(target=ziel, daemon=True).start()
    threading.Thread(target=wache.schleife, daemon=True,
                     args=(streams, zustand, lambda: [(t["id"], wache.BASIS_PORT + t["nr"]) for t in einst()["fernseher"]
                                                      if kette_laeuft(t["id"])])).start()
    Server(("127.0.0.1", int(os.environ.get("SC_PORT", "8080"))), Bearbeiter).serve_forever()


if __name__ == "__main__":
    main()
