#!/bin/sh
# SignageCast – Frist für das Bootbild (seit 0.94), 3 min nach dem Start (signagecast-bootfrist.timer).
# Hat bis dahin niemand das Bild übernommen – der Agent (Player) bzw. der Startbildschirm (Kompakt-Image) legt dann
# /run/signagecast/bootbild-frei an –, zeigt das Bootbild eine schlichte Fehlerseite: Logo, ein Satz, die Adresse der
# Verwaltung. Kein Hinweis auf Tasten. Der Timer prüft danach alle 30 s, solange das Bootbild steht.
# Aufruf: bootfrist.sh player|kompakt   (SC_LAUF und SC_KONFIGE nur für die Tests)
L=${SC_LAUF:-/run/signagecast}
[ -e "$L/bootbild-frei" ] && exit 0
[ -e "$L/bootfrist-gezeigt" ] && exit 0
plymouth --ping 2>/dev/null || exit 0
# Der Agent lebt (Lebenszeichen jünger als 60 s), hat aber noch nicht übernommen – z. B. Fernseher aus: Logo bleibt
if [ -e "$L/agent-lebt" ] && [ $(( $(date +%s) - $(stat -c %Y "$L/agent-lebt") )) -lt 60 ]; then
  exit 0
fi
set -- $(python3 -I - "$1" <<'PY'
import json, os, socket, subprocess, sys, urllib.parse
art, adr, sprache = sys.argv[1], "", "de"
if art == "player":
    for p in os.environ.get("SC_KONFIGE", "/boot/firmware/signagecast.json:/run/signagecast-medium/signagecast.json").split(":"):
        try:
            k = json.load(open(p))
        except (OSError, ValueError):
            continue
        sprache = k.get("sprache") or sprache
        host = urllib.parse.urlparse(k.get("server") or "").hostname
        if host:
            adr = f"https://{host}:19090"
        break
else:
    ip = (subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split() or [""])[0]
    adr = f"https://{ip}:19090" if ip else f"https://{socket.gethostname()}.local:19090"
print(sprache if sprache in ("de", "en") else "de", adr or "-")
PY
)
if [ "$1" = en ]; then satz="SignageCast could not start."; vor="Admin:"; else satz="SignageCast konnte nicht starten."; vor="Verwaltung:"; fi
plymouth display-message --text="$satz"
[ "$2" != - ] && plymouth display-message --text="$vor $2"
mkdir -p "$L" && touch "$L/bootfrist-gezeigt"
exit 0
