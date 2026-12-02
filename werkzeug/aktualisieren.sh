#!/bin/sh
# SignageCast – Updates (läuft als root, gestartet von signagecast-aktualisieren.path, wenn die Verwaltung eine Anfrage
# ablegt). Erlaubt sind nur diese Aktionen:
#   pruefen      Paketlisten holen, verfügbare System-Updates und neueste SignageCast-Version ermitteln
#   system       alle System-Updates installieren (apt-get upgrade, Konfigurationen bleiben)
#   sicherheit   nur Sicherheitsupdates (Quelle Debian-Security)
#   signagecast  neueste Version holen – nur mit gültiger minisign-Signatur –, vorher Einstellungen sichern, danach
#                prüfen, ob der Dienst läuft; sonst automatisch zurück auf den Stand vor dem Update
#   zurueck      „Stand vor dem Update wiederherstellen“ (seit 0.85): Programm UND Daten genau wie vor dem letzten
#                Update (werkzeug/stand.py; den Stand legt installieren.sh vor jedem Update an). Downgrades gehen nur so –
#                es gibt keine Rückwärts-Migrationen. Was nach dem Update geändert wurde, ist danach weg.
#   kompakt      nur Kompakt-Image (seit 0.86): gewünschten Hostname übernehmen, MediaMTX passend zum Streammodus
# Auf dem Kompakt-Image für den Pi (seit 0.86) gehen system, sicherheit, signagecast und zurueck in die freie
# Systempartition (A/B, kompakt/kompakt.py) – das laufende System ist schreibgeschützt.
#   tailscale    Tailscale für Player an anderen Standorten einrichten (seit 0.42): offizielles Paket (Schlüssel per
#                Prüfsumme festgeschrieben), Kernel-TUN (nie Userspace – dann wäre die Verwaltungs-API aus dem Tailnet
#                offen), Dienst an, der Dienst-Benutzer darf sich per Link anmelden (--operator)
# Ergebnis: /var/lib/signagecast/aktualisierung.json (für die Verwaltung lesbar).
set -u
REPO=thefrozn/signagecast
# Öffentlicher Schlüssel, mit dem jedes Release signiert ist (minisign). Der private Schlüssel liegt beim Projekt.
SCHLUESSEL=RWS+1ozfjYuftY7DYt4RjDJLsJKenGkFL7prSxRjeDuk3c+++cclZqgD
DATEN=/var/lib/signagecast
ANFRAGE=$DATEN/update-anfrage
# Eigener Ordner nur für root: Dateien in $DATEN gehören dem Dienst-Benutzer – dort schreibt root nichts außer dem Status
# (mktemp + mv ersetzt auch einen untergeschobenen Symlink, statt ihm zu folgen)
ROOTDIR=/var/lib/signagecast-aktualisierung
install -d -m 700 -o root -g root "$ROOTDIR"
STAENDE=$ROOTDIR/staende                 # Stände vor dem Update (nur root), die letzten zwei
LOG=$ROOTDIR/letztes.log
# stand.py liegt zusätzlich hier (nur root): die Reparatur beim Start des Dienstes braucht es auch, wenn ein Stromausfall
# mitten im Tausch das Programm-Verzeichnis kurz fehlen ließ (render/signagecast.service, ExecStartPre)
STANDWERKZEUG=$ROOTDIR/stand.py
neuester_stand() {   # Name des neuesten VOLLSTÄNDIGEN Stands (halbe .neu-Ordner zählen nie)
  python3 -I "$STANDWERKZEUG" liste "$STAENDE" 2>/dev/null | python3 -c 'import json,sys
try: l = json.load(sys.stdin)
except ValueError: l = []
print(l[0]["name"] if l else "")'
}
KOMPAKT=""; [ -f /usr/lib/signagecast-kompakt/kompakt ] && KOMPAKT=/opt/signagecast/kompakt/kompakt.py
# Nur für Tests: andere Adresse bzw. Version für Releases. Die Signatur wird trotzdem geprüft. Seit 0.86 nur aus dem
# root-Ordner (Kompakt-Image: .system der Datenpartition), nur echte Dateien von root, feste Form (werkzeug/testquelle.py) –
# bis 0.85 lagen sie in /etc/signagecast, das dem Dienst-Benutzer gehört (Downgrade, root-Dateien per Link nach außen)
TESTORDNER=$ROOTDIR; [ -n "$KOMPAKT" ] && TESTORDNER=$DATEN/.system
testdatei() { python3 -I "$(dirname "$(readlink -f "$0")")/testquelle.py" "$TESTORDNER" "$1" 2>/dev/null; }
QUELLE_BASIS=$(testdatei update-quelle); QUELLE_BASIS=${QUELLE_BASIS:-https://github.com/$REPO/releases/download}
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8

json() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$1"; }
status() {   # status <aktion> <phase: laeuft|ok|fehler|zurueck> <meldung> [extra-json]
  status_datei "$1" "$@"                                          # je Aktion (das letzte „pruefen“ bleibt erhalten)
  [ "${STILL:-}" = 1 ] && [ "$1" = pruefen ] && return            # stilles Auffrischen ändert die „letzte“ Meldung nicht
  status_datei "" "$@"                                            # letzte Aktion
}
status_datei() {   # <ziel: aktion oder leer> <aktion> <phase> <meldung> [extra]
  # Inhalt im root-Ordner erzeugen und nur verschieben: Ein Symlink im Datenordner (gehört dem Dienst) wird so ersetzt,
  # nicht verfolgt – root liest und beschreibt dort nichts direkt.
  ZIEL=$1; shift
  if [ -n "$KOMPAKT" ]; then   # Datenpartition ≠ root-Ordner (RAM): das Werkzeug legt die Datei über ein Handle ab
    python3 -I "$KOMPAKT" status "$ZIEL" "$(printf '{"aktion": %s, "phase": %s, "meldung": %s, "zeit": %s, "ts": %s, "neustart_noetig": false%s}' \
      "$(json "$1")" "$(json "$2")" "$(json "$3")" "$(json "$(date '+%Y-%m-%d %H:%M:%S')")" "$(date +%s)" "${4:+, $4}")"
    return
  fi
  T=$(mktemp "$ROOTDIR/.status.XXXXXX")
  printf '{"aktion": %s, "phase": %s, "meldung": %s, "zeit": %s, "ts": %s, "neustart_noetig": %s%s}\n' \
    "$(json "$1")" "$(json "$2")" "$(json "$3")" "$(json "$(date '+%Y-%m-%d %H:%M:%S')")" "$(date +%s)" \
    "$([ -f /var/run/reboot-required ] && echo true || echo false)" "${4:+, $4}" > "$T"
  chmod 644 "$T" && mv -f "$T" "$DATEN/aktualisierung${ZIEL:+-$ZIEL}.json"
}
protokoll() { echo "$*"; }

pruefen() {
  status pruefen laeuft "Paketlisten werden geholt"
  apt-get update -qq 2>&1 | tail -3
  # „Inst paket [alt] (neu Quelle [arch])“ aus der Simulation; Sicherheitsupdates erkennt man an „-security“
  LISTE=$(apt-get -s -o Debug::NoLocking=1 upgrade 2>/dev/null | python3 -c '
import json, re, sys
pakete = []
for z in sys.stdin:
    m = re.match(r"Inst (\S+) \[([^\]]*)\] \((\S+) ([^)]*)\)", z)
    if m:
        pakete.append({"name": m.group(1), "alt": m.group(2), "neu": m.group(3), "sicherheit": "-security" in m.group(4)})
print(json.dumps(pakete))')
  NEUESTE=$(curl -fsSL -m 20 "https://api.github.com/repos/$REPO/releases/latest" 2>/dev/null | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1)
  status pruefen ok "geprüft" "\"pakete\": ${LISTE:-[]}, \"neueste\": $(json "${NEUESTE:-}"), \"installiert\": $(json "$(cat /opt/signagecast/VERSION)")"
}

system_aktualisieren() {   # $1 = alle | sicherheit
  if [ -n "$KOMPAKT" ]; then python3 -I "$KOMPAKT" ab system "$1"; return; fi
  status "$2" laeuft "Updates werden installiert"
  apt-get update -qq
  if [ "$1" = sicherheit ]; then
    PAKETE=$(apt-get -s -o Debug::NoLocking=1 upgrade 2>/dev/null | awk '/^Inst / && /-security/ {print $2}' | tr '\n' ' ')
    if [ -z "$PAKETE" ]; then status "$2" ok "keine Sicherheitsupdates"; return 0; fi
    # shellcheck disable=SC2086
    apt-get install -y -qq --only-upgrade -o Dpkg::Options::=--force-confold $PAKETE >"$LOG" 2>&1
  else
    apt-get upgrade -y -qq -o Dpkg::Options::=--force-confold >"$LOG" 2>&1
  fi
  RC=$?
  if [ $RC = 0 ]; then status "$2" ok "installiert"; else status "$2" fehler "apt-get: $(tail -2 "$LOG" | tr '\n' ' ')"; fi
}

dienst_gesund() {   # $1 = erwartete Version; bis zu 60 s warten
  for _ in $(seq 1 30); do
    if systemctl is-active -q signagecast && [ "$(cat /opt/signagecast/VERSION)" = "$1" ] \
       && curl -fs -m 5 -o /dev/null http://127.0.0.1:8080/daten.json; then
      return 0
    fi
    sleep 2
  done
  return 1
}

zurueck() {   # $1 = Aktion für den Status. Neuesten Stand vor dem Update wiederherstellen (Programm und Daten)
  if [ -n "$KOMPAKT" ]; then python3 -I "$KOMPAKT" ab zurueck; return; fi   # andere Systempartition + Daten
  install -m 600 /opt/signagecast/werkzeug/stand.py "$STANDWERKZEUG"   # liegt im Programm, das gleich ersetzt wird
  [ -n "$(neuester_stand)" ] || { status "$1" fehler "kein Stand vor dem Update vorhanden"; return 1; }
  systemctl stop signagecast
  if ! ALT=$(python3 -I "$STANDWERKZEUG" wiederherstellen "$STAENDE" --programm /opt/signagecast \
             --liste-nach "$DATEN/staende.json" 2>"$ROOTDIR/stand-fehler"); then
    systemctl start signagecast
    status "$1" fehler "Stand vor dem Update nicht wiederhergestellt: $(tail -1 "$ROOTDIR/stand-fehler")"
    return 1
  fi
  for u in signagecast.service signagecast-mediamtx.service signagecast-hdmi.service; do
    [ -f "/opt/signagecast/render/$u" ] && [ -f "/etc/systemd/system/$u" ] && install -m 644 "/opt/signagecast/render/$u" "/etc/systemd/system/$u"
  done
  if [ -d /opt/signagecast/cockpit/signagecast ] && [ -d /usr/share/cockpit ]; then
    rm -rf /usr/share/cockpit/signagecast && cp -r /opt/signagecast/cockpit/signagecast /usr/share/cockpit/signagecast
  fi
  rm -rf /opt/signagecast.vorher                                # gehört zum alten Weg (bis 0.84)
  systemctl daemon-reload
  systemctl restart signagecast
  if dienst_gesund "$ALT"; then status "$1" zurueck "Stand vor dem Update wiederhergestellt (Version $ALT)"
  else status "$1" fehler "Stand $ALT wiederhergestellt, aber der Dienst läuft nicht"; fi
}

signagecast_aktualisieren() {
  status signagecast laeuft "neueste Version wird ermittelt"
  TAG=$(curl -fsSL -m 20 "https://api.github.com/repos/$REPO/releases/latest" | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1)
  TT=$(testdatei update-tag); [ -n "$TT" ] && TAG=$TT                                   # nur für Tests
  [ -n "$TAG" ] || { status signagecast fehler "keine Version gefunden"; return 1; }
  JETZT=$(cat /opt/signagecast/VERSION)
  if [ "v$JETZT" = "$TAG" ]; then status signagecast ok "bereits aktuell ($JETZT)"; return 0; fi
  ARBEIT=$(mktemp -d)
  A="signagecast-$TAG.tar.gz"
  status signagecast laeuft "lade $TAG"
  if ! curl -fsSL -o "$ARBEIT/$A" "$QUELLE_BASIS/$TAG/$A" || ! curl -fsSL -o "$ARBEIT/SHA256SUMS" "$QUELLE_BASIS/$TAG/SHA256SUMS" \
     || ! curl -fsSL -o "$ARBEIT/$A.minisig" "$QUELLE_BASIS/$TAG/$A.minisig"; then
    rm -rf "$ARBEIT"; status signagecast fehler "Download von $TAG fehlgeschlagen (Signatur vorhanden?)"; return 1
  fi
  # Erst Signatur (beweist: vom Projekt), dann Prüfsumme
  if ! minisign -Vqm "$ARBEIT/$A" -P "$SCHLUESSEL" -x "$ARBEIT/$A.minisig"; then
    rm -rf "$ARBEIT"; status signagecast fehler "Signatur ungültig – Update abgelehnt"; return 1
  fi
  ERWARTET=$(awk -v f="$A" '$2 == f || $2 == "*"f {print $1}' "$ARBEIT/SHA256SUMS")
  if [ "$ERWARTET" != "$(sha256sum "$ARBEIT/$A" | awk '{print $1}')" ]; then
    rm -rf "$ARBEIT"; status signagecast fehler "Prüfsumme falsch – Update abgelehnt"; return 1
  fi
  # Den Stand vor dem Update (Programm und Daten) legt installieren.sh an – merken, welcher bisher der neueste war:
  # nur wenn DIESES Update einen neuen angelegt hat, geht das automatische Zurück darauf (sonst wäre nichts zu holen)
  [ -f /opt/signagecast/werkzeug/stand.py ] && install -m 600 /opt/signagecast/werkzeug/stand.py "$STANDWERKZEUG"
  VORHER_STAND=$(neuester_stand)
  tar xzf "$ARBEIT/$A" -C "$ARBEIT"
  Q=$(find "$ARBEIT" -maxdepth 2 -name installieren.sh -printf '%h\n' | head -1)
  NEU=$(cat "$Q/VERSION")
  if [ -n "$KOMPAKT" ]; then   # in die freie Systempartition installieren, dann Neustart zur Probe
    python3 -I "$KOMPAKT" ab signagecast "$Q"; RC=$?
    rm -rf "$ARBEIT"; return $RC
  fi
  status signagecast laeuft "installiere $NEU"
  if ! SC_STAENDE="$STAENDE" sh "$Q/installieren.sh" >"$LOG" 2>&1; then
    install -m 600 "$Q/werkzeug/stand.py" "$STANDWERKZEUG" 2>/dev/null || true   # neuere Fassung liest den neuen Stand sicher
    rm -rf "$ARBEIT"
    if [ -n "$(neuester_stand)" ] && [ "$(neuester_stand)" != "$VORHER_STAND" ]; then
      status signagecast laeuft "Installation fehlgeschlagen – gehe zurück"; zurueck signagecast
    else                                                        # vor dem Stand gescheitert: es hat sich nichts geändert
      systemctl start signagecast
      status signagecast fehler "Installation fehlgeschlagen, nichts geändert: $(tail -1 "$LOG")"
    fi
    return 1
  fi
  rm -rf "$ARBEIT"
  if dienst_gesund "$NEU"; then
    status signagecast ok "aktualisiert von $JETZT auf $NEU"
  else
    status signagecast laeuft "Dienst läuft nach dem Update nicht – gehe zurück"
    zurueck signagecast
  fi
}

tailscale_einrichten() {
  status tailscale laeuft "Tailscale wird eingerichtet"
  if [ ! -c /dev/net/tun ]; then status tailscale fehler "kein_tun"; return 1; fi
  . /etc/os-release
  K=/usr/share/keyrings/tailscale-archive-keyring.gpg
  if ! curl -fsSL -m 60 "https://pkgs.tailscale.com/stable/debian/$VERSION_CODENAME.noarmor.gpg" -o "$K.neu" \
     || ! echo "3e03dacf222698c60b8e2f990b809ca1b3e104de127767864284e6c228f1fb39  $K.neu" | sha256sum -c - >/dev/null 2>&1; then
    rm -f "$K.neu"; status tailscale fehler "schluessel"; return 1
  fi
  mv -f "$K.neu" "$K"
  echo "deb [signed-by=$K] https://pkgs.tailscale.com/stable/debian $VERSION_CODENAME main" > /etc/apt/sources.list.d/tailscale.list
  apt-get update -qq 2>&1 | tail -3
  if ! apt-get install -y -q tailscale 2>&1 | tail -3; then status tailscale fehler "installation"; return 1; fi
  sed -i 's/^FLAGS=.*userspace.*/FLAGS=""/' /etc/default/tailscaled 2>/dev/null || true
  systemctl enable --now tailscaled >/dev/null 2>&1
  systemctl restart tailscaled
  for _ in $(seq 1 20); do tailscale status --json >/dev/null 2>&1 && break; sleep 1; done
  if ! tailscale set --operator=signagecast; then status tailscale fehler "operator"; return 1; fi
  status tailscale ok "eingerichtet" "\"version\": $(json "$(tailscale version | head -1)")"
}

# ---------- Anfrage auswerten ----------
AKTION=${1:-}
if [ -z "$AKTION" ] && [ -e "$ANFRAGE" ]; then
  if [ -L "$ANFRAGE" ] || [ ! -f "$ANFRAGE" ]; then rm -f "$ANFRAGE"; exit 1; fi   # nur eine echte Datei, kein Symlink
  AKTION=$(head -c 20 "$ANFRAGE" | tr -cd 'a-z')
  rm -f "$ANFRAGE"
fi
case "$AKTION" in
  pruefen) pruefen ;;
  system) system_aktualisieren alle system; [ -n "$KOMPAKT" ] || STILL=1 pruefen ;;   # Liste danach still auffrischen
  sicherheit) system_aktualisieren sicherheit sicherheit; [ -n "$KOMPAKT" ] || STILL=1 pruefen ;;
  signagecast) signagecast_aktualisieren; [ -n "$KOMPAKT" ] || STILL=1 pruefen ;;   # Kompakt: startet gleich neu
  zurueck) zurueck zurueck ;;
  tailscale) tailscale_einrichten ;;
  kompakt) [ -n "$KOMPAKT" ] && python3 -I "$KOMPAKT" ab kompakt ;;
  "") exit 0 ;;
  *) status unbekannt fehler "unbekannte Aktion"; exit 1 ;;
esac
