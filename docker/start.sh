#!/bin/bash
# SignageCast – Start im Docker-/Podman-Container (läuft unter tini). Richtet /data ein, gibt dem Benutzer signagecast
# Zugriff auf die Grafik und startet Datendienst und MediaMTX (das Rendern startet MediaMTX auf Abruf).
# Endet einer der beiden, endet der Container – Docker/Podman startet ihn mit "restart: unless-stopped" neu.
set -eu
mkdir -p /data/config
[ "$(stat -c %U /data/config)" = signagecast ] || chown -R signagecast:signagecast /data
chmod 750 /data && chmod 700 /data/config

# Grafik: Gruppe des Geräts übernehmen (Docker: z. B. "render" des Hosts). Gehört es keiner abgebildeten Gruppe
# (rootless Podman mit --group-add keep-groups: "nogroup"), die Gruppen des Containers behalten.
GRUPPEN=--clear-groups
if [ -e /dev/dri/renderD128 ]; then
  GID=$(stat -c %g /dev/dri/renderD128)
  if [ "$GID" = 65534 ]; then
    GRUPPEN=--keep-groups
  elif [ "$GID" != 0 ]; then
    getent group "$GID" >/dev/null || groupadd -g "$GID" grafik
    GRUPPEN="--groups=$GID"
  fi
fi
export HOME=/var/lib/signagecast USER=signagecast
ALS=(setpriv --reuid=signagecast --regid=signagecast "$GRUPPEN" --inh-caps=-all)

NEU=""; [ -f /data/config/einstellungen.json ] || NEU=1

# Stand vor dem Update (seit 0.85): Im Container ist das Image das Programm – vor dem ersten Start einer neuen Version
# sichert dieses Skript die Daten (werkzeug/stand.py, die letzten zwei, nur root). „Stand vor dem Update
# wiederherstellen“ in der Verwaltung legt /data/.stand-wiederherstellen an und beendet den Dienst; beim nächsten Start
# holt dieses Skript die Daten zurück und wartet dann, bis das vorige Image gestartet wird (es nennt die Version).
STAENDE=/data/.staende
# Der Ordner muss root gehören (700) und darf kein Link sein – /data gehört dem Dienst-Benutzer, der könnte sonst einen
# eigenen hinlegen. Ein fremder wird beiseitegelegt (nicht benutzt), dann ein eigener angelegt.
if [ -e "$STAENDE" ] || [ -L "$STAENDE" ]; then
  if [ -L "$STAENDE" ] || [ ! -d "$STAENDE" ] || [ "$(stat -c %u "$STAENDE")" != 0 ]; then
    mv "$STAENDE" "/data/.staende-ungueltig-$(date +%s)"
    echo "Stände vor dem Update: fremden Ordner /data/.staende beiseitegelegt (gehörte nicht root)."
  fi
fi
[ -d "$STAENDE" ] && [ ! -L "$STAENDE" ] || mkdir -m 700 "$STAENDE"         # mkdir folgt keinem Link (stand.py prüft)
python3 -I /opt/signagecast/werkzeug/stand.py reparieren "$STAENDE" || true    # halber Tausch nach Stromausfall
JETZT=$(cat /opt/signagecast/VERSION)
LETZTE=$(cat /data/.version 2>/dev/null || true)
if [ -f /data/.stand-wiederherstellen ] && [ ! -L /data/.stand-wiederherstellen ]; then
  rm -f /data/.stand-wiederherstellen
  if ALT=$(python3 -I /opt/signagecast/werkzeug/stand.py wiederherstellen "$STAENDE" --daten /data --etc /data/config \
           --liste-nach /data/staende.json); then
    echo "$ALT" > /data/.version
    case "$ALT" in
      [0-9]*) IMG="ghcr.io/thefrozn/signagecast:$ALT" ;;
      *) IMG="das zuletzt benutzte Image vor 0.85 (z. B. ghcr.io/thefrozn/signagecast:0.84.0)" ;;
    esac
    echo "Stand vor dem Update wiederhergestellt (Version $ALT). Jetzt $IMG starten (in compose.yaml: image: …)."
    echo "Startet stattdessen wieder dieses Image ($JETZT), wird erneut aktualisiert."
    exec sleep infinity
  else
    echo "Stand vor dem Update nicht wiederhergestellt – es läuft weiter Version $JETZT."
  fi
fi
if expr "$LETZTE" : '[0-9][0-9.]*$' >/dev/null && [ "$LETZTE" != "$JETZT" ] && \
   [ "$(printf '%s\n%s\n' "$LETZTE" "$JETZT" | sort -V | tail -1)" = "$LETZTE" ]; then
  # Die Daten gehören zu einer NEUEREN Version (gerade wiederhergestellt oder versehentlich altes Image): nicht starten –
  # diese Version würde sie nicht lesen können. Erst das passende Image starten.
  echo "Die Daten gehören zu SignageCast $LETZTE. Bitte das Image ghcr.io/thefrozn/signagecast:$LETZTE starten (in compose.yaml: image: …:$LETZTE)."
  exec sleep infinity
fi
if [ -z "$NEU" ] && [ "$LETZTE" != "$JETZT" ]; then
  # neue Version auf vorhandenen Daten: vorher sichern
  # ohne .version: Daten einer Version bis 0.84 (sie merkt sich ihre Version nicht) – Bezeichnung „vor 0.85“
  if ! python3 -I /opt/signagecast/werkzeug/stand.py anlegen "$STAENDE" "${LETZTE:-vor 0.85}" --daten /data --etc /data/config \
       --liste-nach /data/staende.json >/dev/null; then
    echo "Stand vor dem Update ließ sich nicht sichern (Platz?) – SignageCast $JETZT startet nicht, um die Daten nicht zu verändern."
    echo "Platz schaffen oder das vorige Image ${LETZTE:+(:$LETZTE) }weiter verwenden."
    exec sleep infinity
  fi
fi
echo "$JETZT" > /data/.version
if [ ! -f /data/config/mediamtx.yml ]; then
  sed "s#{PFADE}#  tv:\n    runOnDemand: /opt/signagecast/render/tv-render.sh#" /opt/signagecast/render/mediamtx.yml > /data/config/mediamtx.yml
  chown signagecast:signagecast /data/config/mediamtx.yml && chmod 600 /data/config/mediamtx.yml
fi

cd /data
"${ALS[@]}" python3 -I /opt/signagecast/app/dienst.py & DIENST=$!
"${ALS[@]}" /opt/mediamtx/mediamtx /etc/signagecast/mediamtx.yml & MTX=$!
trap 'kill -TERM $DIENST $MTX 2>/dev/null' TERM INT

if [ -n "$NEU" ]; then   # Neuinstallation: mit der Startliste (Tier- und Natur-Livestreams) beginnen
  for _ in $(seq 1 30); do curl -s -o /dev/null http://127.0.0.1:8080/daten.json && break; sleep 1; done
  curl -sS -o /dev/null -H "X-SignageCast: 1" -H "Content-Type: application/json" \
    --data-binary @/opt/signagecast/profile/start.json http://127.0.0.1:8080/api/sicherung && echo "Startliste eingespielt."
fi
echo "SignageCast $(cat /opt/signagecast/VERSION): Verwaltung http://<host>:${SC_VERWALTUNG_PORT:-19090} · Stream http://<host>:${SC_STREAM_PORT:-8888}/tv"

wait -n $DIENST $MTX || true
kill -TERM $DIENST $MTX 2>/dev/null || true
wait
