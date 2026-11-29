# SignageCast Player – läuft auf dem Raspberry Pi am Fernseher (Image aus der Verwaltung, seit 0.23).
# Zeigt den fertigen Stream eines SignageCast-Fernsehers per HDMI (mpv direkt auf dem Bildschirm, ohne Desktop), meldet
# sich alle paar Sekunden beim Server (Webhook-Port 8890) und holt dabei Einstellungen und Befehle ab: Pull-Prinzip,
# am Pi ist kein Port offen. Ohne Netz öffnet er einen Hotspot mit Einrichtungsseite; der QR-Code steht auf dem TV.
# Alles, was einen Neustart überstehen muss, steht in /boot/firmware/signagecast.json – so verträgt sich der Player mit
# dem Schreibschutz (overlayroot): das System selbst bleibt unverändert, Stromausfälle schaden der Karte nicht.
# Direktmodus (seit 0.24, Pi 4/5): Statt des Streams zeigt Chromium im Kiosk-Rahmen cage die TV-Seite selbst; Hinweise
# (Start, Hotspot, Fehler) zeigt weiter mpv. Macht der Browser dreimal in 10 min Probleme, nimmt der Pi eine Stunde den Stream.
# Kopplung (seit 0.25): Ein Image für mehrere Pis hat keinen Schlüssel. Der Pi handelt ihn per Diffie-Hellman mit dem
# Server aus und zeigt einen 6-stelligen Code, den man in der Verwaltung eingibt; der Schlüssel geht nie übers Netz.
# Fernwartung (seit 1.3 / SignageCast 0.33): Terminal aus der Verwaltung – nur, wenn dieser Pi es erlaubt („fernwartung“
# in signagecast.json, beim Image erstellen oder auf der Einrichtungsseite; ab Werk aus). Die Shell (root) läuft in einem
# PTY; Ein- und Ausgabe gehen verschlüsselt über zwei signierte Anfragen, am Pi bleibt jeder Port zu. Ende nach 10 min
# ohne Eingabe, spätestens nach 60 min; solange steht „Fernwartung aktiv“ auf dem Fernseher.
# PC-Player (seit 1.5 / SignageCast 0.36, experimentell): derselbe Agent auf x86-64-Geräten (Debian live, UEFI). Merkmal
# /etc/signagecast-pc; statt der Boot-Partition nimmt er die Datenpartition des Sticks (SC_BOOT, start.sh). Unterschiede:
# Modell aus DMI, Bildschirm an jedem Anschluss (HDMI, DisplayPort, …), Ton über den angeschlossenen HDMI/DP-Ausgang,
# Video-Dekodierung per VAAPI, Schreibschutz immer an (live), kein Systemupdate (das kommt mit einem neuen Image).
# Offline-Kopie (seit 2.0 / SignageCast 0.51): Im Direktmodus zeigt Chromium die Seite über einen lokalen Dienst dieses
# Agenten (127.0.0.1:8891), der alle Dateien des Kanals auf der Partition SCCACHE hält – fällt der Server oder das Netz
# aus, läuft das letzte Layout mit dem letzten Datenstand weiter, auch nach einem Kaltstart (siehe „Offline“ unten).
# Nur Python-Standardbibliothek; läuft als root (WLAN, CEC, Neustart), mpv und Chromium als Benutzer „signage“.
#
# Aufbau (seit 0.78.1, vorher eine Datei agent.py): Module nach Aufgabe, auf dem Pi als eine Datei agent.pyz (paket.py).
#   basis        Konstanten, Texte, Konfiguration, Hilfen, Systemwerte, Netz/WLAN, CEC
#   anzeige      mpv und Chromium (Direktmodus), Ton
#   verbindung   signierte Anfragen an den Server
#   fernwartung  Terminal aus der Verwaltung
#   fernnetz     anderer Standort (Tailscale/Headscale)
#   hotspot      Hotspot mit Einrichtungsseite
#   offline      Offline-Kopie und lokaler Dienst
#   player       Player: Meldung, Befehle, Einstellungen, Agent-Update, Hauptschleife, Kopplung, Direktmodus
#   start        main()
#   paket        agent.pyz bauen und prüfen
# Dieses Modul stellt alle Namen gesammelt bereit (Tests, Werkzeuge); die Module selbst importieren nur, was sie brauchen.
from .basis import *        # noqa: F401,F403
from .anzeige import *      # noqa: F401,F403
from .verbindung import *   # noqa: F401,F403
from .fernwartung import *  # noqa: F401,F403
from .fernnetz import *     # noqa: F401,F403
from .hotspot import *      # noqa: F401,F403
from .offline import *      # noqa: F401,F403
from .player import *       # noqa: F401,F403
from .start import *        # noqa: F401,F403
