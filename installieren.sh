#!/bin/sh
# SignageCast – Installation und Update auf Debian 13 (z. B. Proxmox-LXC mit durchgereichter Intel-Grafik /dev/dri/renderD128).
# Aufruf als root im Projektordner:  sh installieren.sh [--profil datei.json]
# Optional: SC_STREAM_PORT=8899 sh installieren.sh  – anderer Port für den Stream (Standard 8888, wird gemerkt).
# Optional: SC_SICHERUNG=/pfad/sicherung.zip [SC_SICHERUNG_PASSWORT=…] – Sicherung (ZIP oder .json) gleich einspielen.
# Optional: SC_PASSWORT=… (oder SC_PASSWORT_DATEI=/pfad) – Startpasswort für tvadmin selbst vorgeben.
# Der Benutzer tvadmin bekommt sonst ein zufälliges Startpasswort (seit 0.62 auch im Container/LXC, vorher „tvadmin“). Es
# wird am Ende angezeigt und steht in /root/signagecast-startpasswort (nur root), bis es geändert ist – danach löscht
# signagecast-startpasswort.path die Datei. Ist Cockpit schon installiert, erscheint SignageCast dort als Menüpunkt.
# Ein erneuter Aufruf aktualisiert Programm und Dienste; Einstellungen und Daten bleiben erhalten.
# Seit 0.86: SC_CHROOT=1 – Installation in ein System, das gerade nicht läuft (Kompakt-Image für den Pi: Bau des Images
# und Updates in die freie Systempartition, kompakt/kompakt.py). Dann startet nichts, kein Stand vor dem Update (legt
# kompakt.py selbst an), kein Startpasswort und kein Zugang (beides erst beim ersten Start des Geräts – nie im Image).
set -eu
CHROOT=${SC_CHROOT:-}
QUELLE=$(cd "$(dirname "$0")" && pwd)
MTX_VERSION=v1.21.3
PROFIL=""
[ "${1:-}" = "--profil" ] && PROFIL=$(readlink -f "$2")
# Neuinstallation ohne Profil: mit der Startliste (Tier- und Natur-Livestreams) beginnen
if [ -z "$PROFIL" ] && [ ! -f /etc/signagecast/einstellungen.json ] && [ ! -d /etc/tv-stream ]; then
  PROFIL="$QUELLE/profile/start.json"
fi

[ "$(id -u)" = 0 ] || { echo "Bitte als root ausführen."; exit 1; }
grep -q 'VERSION_ID="13"' /etc/os-release || echo "Warnung: getestet nur mit Debian 13."
# Ohne Grafik geht es auch (seit 0.69): neue Geräte starten im Direktmodus, der Streammodus kodiert per CPU
[ -e /dev/dri/renderD128 ] || echo "Hinweis: keine Grafikeinheit (/dev/dri/renderD128) gefunden. SignageCast läuft trotzdem:
  neue Geräte starten im Direktmodus (braucht am Server keine Grafik). Der Streammodus geht auch, kodiert dann aber
  per CPU (ca. 1–2 Kerne je Kanal, höchstens Full HD)."

# Container (lxc, docker …) oder nativ (VM/echter Rechner)?
UMGEBUNG=$(systemd-detect-virt -c 2>/dev/null || true); [ -n "$UMGEBUNG" ] || UMGEBUNG=none
[ -n "$CHROOT" ] && UMGEBUNG=none                 # Image-Bau im Container/chroot: Ziel ist ein echter Rechner (Pi)
ARCH=$(dpkg --print-architecture 2>/dev/null || echo amd64)
JETZT=--now; [ -n "$CHROOT" ] && JETZT=""          # im chroot nur einschalten, nicht starten (systemctl lehnt --now dort ab)
# Stream-Port: angegeben > gemerkt > 8888
PORT=${SC_STREAM_PORT:-$(python3 -I "$QUELLE/werkzeug/sicher_schreiben.py" lesen /etc/signagecast/umgebung 2>/dev/null | sed -n 's/^SC_STREAM_PORT=//p' || true)}
PORT=${PORT:-8888}
case "$PORT" in *[!0-9]*|"") echo "SC_STREAM_PORT muss eine Zahl sein."; exit 1;; esac
# Ist der Port schon von einem anderen Programm belegt? (MediaMTX von SignageCast selbst ist ok)
if [ -z "$CHROOT" ] && command -v ss >/dev/null && ss -ltnpH "sport = :$PORT" 2>/dev/null | grep -v '"mediamtx"' | grep -q .; then
  echo "Port $PORT ist schon belegt:"; ss -ltnpH "sport = :$PORT"
  echo "Bitte einen anderen Stream-Port wählen, z. B.:  SC_STREAM_PORT=$((PORT + 11)) sh installieren.sh"
  exit 1
fi
[ -d /usr/share/cockpit ] && [ ! -d /usr/share/cockpit/signagecast ] && COCKPIT_DA=1

echo "== Pakete"
export DEBIAN_FRONTEND=noninteractive
if [ -f /etc/apt/sources.list.d/debian.sources ] && ! grep -q "non-free" /etc/apt/sources.list.d/debian.sources; then
  sed -i "s/^Components:.*/Components: main contrib non-free non-free-firmware/" /etc/apt/sources.list.d/debian.sources
fi
apt-get update -qq
# cracklib-runtime (seit 0.54.1): Wörterbuch für die Passwortprüfung in Cockpit – ohne es meldet „Passwort setzen“
# „error loading dictionary“ und hält jedes Passwort für schwach (ist nur „empfohlen“, fehlt mit --no-install-recommends)
apt-get install -y -qq --no-install-recommends xvfb chromium ffmpeg vainfo mesa-va-drivers \
  pulseaudio pulseaudio-utils fonts-roboto-unhinted fonts-dejavu-core fonts-open-sans fonts-lato fonts-montserrat \
  fonts-ubuntu fonts-cantarell fonts-comic-neue fonts-firacode fonts-noto-core fonts-noto-color-emoji python3 python3-pyzipper python3-smbc curl ca-certificates openssl procps minisign poppler-utils \
  cockpit-ws cockpit-system cockpit-bridge cracklib-runtime util-linux >/dev/null
# util-linux (immer vorhanden): taskset, ionice, prlimit – Vorrang für die Anzeige auf dem Kompakt-Image (seit 0.86)
# Intel-Grafik (VAAPI, Quick Sync) gibt es nur für amd64 – seit 0.86 auch arm64 (Kompakt-Image für den Pi)
if [ "$ARCH" = amd64 ]; then
  apt-get install -y -qq --no-install-recommends intel-media-va-driver-non-free libmfx-gen1.2 >/dev/null
fi

echo "== MediaMTX $MTX_VERSION"
if ! /opt/mediamtx/mediamtx --version 2>/dev/null | grep -q "$MTX_VERSION"; then
  T=$(mktemp -d); F=mediamtx_${MTX_VERSION}_linux_$([ "$ARCH" = arm64 ] && echo arm64 || echo amd64).tar.gz
  curl -sSfL -o "$T/$F" "https://github.com/bluenviron/mediamtx/releases/download/$MTX_VERSION/$F"
  curl -sSfL -o "$T/sum" "https://github.com/bluenviron/mediamtx/releases/download/$MTX_VERSION/checksums.sha256"
  (cd "$T" && grep -F "*$F" sum | sha256sum -c - >/dev/null) || { echo "Prüfsumme MediaMTX falsch"; exit 1; }
  mkdir -p /opt/mediamtx && tar xzf "$T/$F" -C /opt/mediamtx && rm -rf "$T"
fi

echo "== Benutzer und Ordner"
id signagecast >/dev/null 2>&1 || useradd -r -M -d /var/lib/signagecast -s /usr/sbin/nologin signagecast

# Umzug einer Installation unter dem alten Namen „TV-Stream“ (bis 0.4.1): Dienste stoppen, Einstellungen und Daten
# (Streams, Strikes, Layouts, Bilder, Browser-Profile) übernehmen, alte Programmteile entfernen.
if [ -d /etc/tv-stream ] && [ ! -d /etc/signagecast ]; then
  echo "   Umzug von TV-Stream: /etc/tv-stream, /var/lib/tv-stream -> signagecast"
  systemctl disable --now tv-stream >/dev/null 2>&1 || true
  if grep -qs "/etc/tv-stream/mediamtx.yml" /etc/systemd/system/mediamtx.service; then
    systemctl disable --now mediamtx >/dev/null 2>&1 || true
    rm -f /etc/systemd/system/mediamtx.service
  fi
  rm -f /etc/systemd/system/tv-stream.service
  pkill -u tv -f "/opt/tv-stream/" 2>/dev/null || true
  for n in ffmpeg chromium Xvfb pulseaudio; do pkill -KILL -u tv -x $n 2>/dev/null || true; done
  mv /etc/tv-stream /etc/signagecast
  [ -d /var/lib/tv-stream ] && mv /var/lib/tv-stream /var/lib/signagecast
  rm -rf /var/lib/signagecast/run /var/lib/signagecast/kette-* /opt/tv-stream /usr/share/cockpit/tv-stream
  # Pfade in der MediaMTX-Konfiguration – der Datendienst schreibt sie beim Start ohnehin neu
  sed -i "s#/opt/tv-stream/#/opt/signagecast/#g" /etc/signagecast/mediamtx.yml
  UMZUG=1
fi
install -d -o signagecast -g signagecast -m 750 /var/lib/signagecast
install -d -o signagecast -g signagecast -m 700 /etc/signagecast
if [ "$PORT" != 8888 ] || [ -f /etc/signagecast/umgebung ]; then
  # seit 0.86 über sicher_schreiben.py: der Ordner gehört dem Dienst-Benutzer – nie einem Link dort folgen
  echo "SC_STREAM_PORT=$PORT" | python3 -I "$QUELLE/werkzeug/sicher_schreiben.py" schreiben /etc/signagecast/umgebung 600
fi
chown -R signagecast:signagecast /etc/signagecast
# Datenordner dem Dienst – außer den Ordnern nur für root (Kompakt-Image seit 0.86: .staende = Stände vor dem Update,
# .system = A/B-Zustand, Passwort-Datei; Docker: .staende). chown -R folgt keinem Link.
chown signagecast:signagecast /var/lib/signagecast
find /var/lib/signagecast -mindepth 1 -maxdepth 1 ! -name .staende ! -name .system -exec chown -R signagecast:signagecast {} +

echo "== Programm"
rm -rf /opt/signagecast.neu && mkdir -p /opt/signagecast.neu
cp -r "$QUELLE/app" "$QUELLE/www" "$QUELLE/render" "$QUELLE/werkzeug" "$QUELLE/player" "$QUELLE/VERSION" /opt/signagecast.neu/
[ -d "$QUELLE/kompakt" ] && cp -r "$QUELLE/kompakt" /opt/signagecast.neu/   # seit 0.86: Werkzeug des Kompakt-Images
mkdir -p /opt/signagecast.neu/cockpit && cp -r "$QUELLE/cockpit/signagecast" /opt/signagecast.neu/cockpit/   # für die Rückkehr
chown -R root:root /opt/signagecast.neu && chmod -R a+rX,go-w /opt/signagecast.neu
chmod 755 /opt/signagecast.neu/render/tv-render.sh /opt/signagecast.neu/werkzeug/aktualisieren.sh \
  /opt/signagecast.neu/werkzeug/startpasswort.sh /opt/signagecast.neu/werkzeug/deinstallieren.sh
# Stand vor dem Update (seit 0.85): Programm und Daten vollständig sichern, bevor sich etwas ändert – „Stand vor dem
# Update wiederherstellen“ und die automatische Rückkehr holen genau ihn zurück (werkzeug/stand.py, die letzten zwei).
# Bei einer Neuinstallation gibt es nichts zu sichern. Scheitert die Sicherung (z. B. zu wenig Platz): kein Update.
install -d -m 700 -o root -g root /var/lib/signagecast-aktualisierung
install -m 600 "$QUELLE/werkzeug/stand.py" /var/lib/signagecast-aktualisierung/stand.py   # auch für die Reparatur beim Start
[ -n "$CHROOT" ] || python3 -I "$QUELLE/werkzeug/stand.py" reparieren "${SC_STAENDE:-/var/lib/signagecast-aktualisierung/staende}" || true
if [ -z "$CHROOT" ] && [ -f /opt/signagecast/VERSION ] && [ -f /etc/signagecast/einstellungen.json ]; then
  echo "== Stand vor dem Update"
  systemctl stop signagecast 2>/dev/null || true
  trap '[ $? = 0 ] || systemctl start signagecast 2>/dev/null || true' EXIT   # Abbruch: Dienst nie gestoppt lassen (Audit D8)
  if ! python3 -I "$QUELLE/werkzeug/stand.py" anlegen "${SC_STAENDE:-/var/lib/signagecast-aktualisierung/staende}" \
       "$(cat /opt/signagecast/VERSION)" --programm /opt/signagecast --liste-nach /var/lib/signagecast/staende.json; then
    echo "Stand vor dem Update ließ sich nicht sichern – Update abgebrochen, die bisherige Version läuft weiter"
    rm -rf /opt/signagecast.neu
    systemctl start signagecast 2>/dev/null || true
    exit 1
  fi
fi
# Vorige Version zusätzlich als Ordner (die automatische Rückkehr von Versionen bis 0.84 braucht ihn beim Update hierher)
rm -rf /opt/signagecast.vorher /opt/signagecast.alt; [ -d /opt/signagecast ] && mv /opt/signagecast /opt/signagecast.vorher
mv /opt/signagecast.neu /opt/signagecast
# MCP-Schnittstelle (seit 0.39): ein KI-Assistent startet sie per SSH – ssh <benutzer>@<host> signagecast-mcp
printf '#!/bin/sh\nexec python3 /opt/signagecast/app/mcp.py "$@"\n' > /usr/local/bin/signagecast-mcp && chmod 755 /usr/local/bin/signagecast-mcp
# Startfassung mit einem Pfad "tv"; der Datendienst schreibt danach die Pfade aller Fernseher hinein
SICHER="python3 -I $QUELLE/werkzeug/sicher_schreiben.py"      # seit 0.86: kein Link im Ordner des Dienstes wird verfolgt
if ! $SICHER lesen /etc/signagecast/mediamtx.yml >/dev/null || $SICHER lesen /etc/signagecast/mediamtx.yml | grep -q "runOnDemand: /usr/local/bin\|{ABSCHALTEN}"; then
  sed "s#{PFADE}#  tv:\n    runOnDemand: /opt/signagecast/render/tv-render.sh#" /opt/signagecast/render/mediamtx.yml | $SICHER schreiben /etc/signagecast/mediamtx.yml 600
fi
$SICHER rechte /etc/signagecast/mediamtx.yml 600

echo "== Cockpit-Erweiterung"
rm -rf /usr/share/cockpit/signagecast && cp -r "$QUELLE/cockpit/signagecast" /usr/share/cockpit/signagecast
chmod -R a+rX /usr/share/cockpit/signagecast
systemctl enable $JETZT cockpit.socket >/dev/null 2>&1
if [ -n "$CHROOT" ]; then
  # Kompakt-Image: Benutzer ohne Passwort – das Startpasswort entsteht beim ersten Start des Geräts (kompakt.py)
  id tvadmin >/dev/null 2>&1 || useradd -m -s /bin/bash tvadmin
elif ! id tvadmin >/dev/null 2>&1; then
  useradd -m -s /bin/bash tvadmin
  # Nie ein bekanntes Passwort für ein Linux-Konto, das sich über Cockpit anmelden kann (seit 0.62 überall zufällig;
  # ohne Doppeldeutiges wie 0/O, 1/l/I, damit man es vom Bildschirm abtippen kann)
  [ -n "${SC_PASSWORT_DATEI:-}" ] && [ -f "$SC_PASSWORT_DATEI" ] && SC_PASSWORT=$(cat "$SC_PASSWORT_DATEI") && rm -f "$SC_PASSWORT_DATEI"
  STARTPW=${SC_PASSWORT:-$(head -c 256 /dev/urandom | tr -dc 'A-HJ-NP-Za-km-z2-9' | head -c 14)}
  [ ${#STARTPW} -ge 8 ] || { echo "SC_PASSWORT ist zu kurz (mindestens 8 Zeichen)."; exit 1; }
  printf 'tvadmin:%s\n' "$STARTPW" | chpasswd
  if [ -z "${SC_PASSWORT:-}" ]; then
    # zum Nachlesen (nur root), bis das Passwort geändert ist; der Abdruck im Schatten erkennt die Änderung
    ( umask 077; printf '%s\n' "$STARTPW" > /root/signagecast-startpasswort
      getent shadow tvadmin | cut -d: -f2 | sha256sum | cut -d' ' -f1 > /root/.signagecast-startpasswort.abdruck )
  fi
  NEUER_ADMIN=1
fi
usermod -aG systemd-journal tvadmin
# Eigene Verwaltung (seit 0.75, https://<IP>:19090): Neuinstallation = Zugang tvadmin mit demselben Startpasswort.
# Bestehende Installationen bekommen keinen Zugang – dort bleibt alles wie bisher, bis man unter Einstellungen › Konten &
# Zugang selbst einen anlegt. Das Passwort geht über stdin, nie über die Befehlszeile (Prozessliste).
# Gibt es schon Zugänge? Seit 0.79 stehen sie in der Datenbank (verwaltung.json nur bis zur Übernahme) – darum fragen
# wir das Modul selbst, nicht nach der Datei.
konten_da() {
  runuser -u signagecast -- env SC_EINSTELLUNGEN=/etc/signagecast/einstellungen.json SC_DATEN=/var/lib/signagecast \
    python3 -c 'import sys; sys.path.insert(0, "/opt/signagecast/app"); import konten; sys.exit(0 if konten.vorhanden() else 1)' 2>/dev/null
}
if [ -z "$CHROOT" ] && [ -n "${NEUER_ADMIN:-}" ] && ! konten_da; then
  printf '%s' "$STARTPW" | runuser -u signagecast -- env SC_EINSTELLUNGEN=/etc/signagecast/einstellungen.json \
    python3 -c 'import sys; sys.path.insert(0, "/opt/signagecast/app"); import konten; konten.anlegen("tvadmin", sys.stdin.read())'
fi
# Installations-ISO (seit 0.81.1): tvadmin hat der Debian-Installer angelegt; sein Passwort gilt auch auf 19090 – der
# Installer hat dafür nur Salz und Hash hinterlegt (SC_ZUGANG_DATEI, nur root). Datei danach immer löschen.
if [ -n "${SC_ZUGANG_DATEI:-}" ] && [ -f "$SC_ZUGANG_DATEI" ]; then
  if ! konten_da; then
    runuser -u signagecast -- env SC_EINSTELLUNGEN=/etc/signagecast/einstellungen.json \
      python3 -c 'import json, sys; sys.path.insert(0, "/opt/signagecast/app"); import konten; konten.anlegen_mit_hash(json.load(sys.stdin))' \
      < "$SC_ZUGANG_DATEI" || echo "Zugang tvadmin für 19090 nicht angelegt – unter Einstellungen › Konten & Zugang nachholen."
  fi
  rm -f "$SC_ZUGANG_DATEI"
fi

echo "== Dienste"
install -m 644 /opt/signagecast/render/signagecast.service /etc/systemd/system/signagecast.service
# Updates aus der Verwaltung: Anfrage-Datei -> root-Skript mit festen Aktionen (kein sudo, kein polkit)
install -m 644 /opt/signagecast/render/signagecast-aktualisieren.service /etc/systemd/system/signagecast-aktualisieren.service
install -m 644 /opt/signagecast/render/signagecast-aktualisieren.path /etc/systemd/system/signagecast-aktualisieren.path
# Startpasswort-Datei löschen, sobald tvadmin ein eigenes Passwort hat (seit 0.62; beobachtet /etc/shadow)
install -m 644 /opt/signagecast/render/signagecast-startpasswort.service /etc/systemd/system/signagecast-startpasswort.service
install -m 644 /opt/signagecast/render/signagecast-startpasswort.path /etc/systemd/system/signagecast-startpasswort.path
# MediaMTX nur neu starten, wenn sich seine Dienstdatei geändert hat – sonst läuft der Stream am Fernseher weiter
# (Änderungen an tv-render.sh wirken beim nächsten Start der Kette, die Pfade schreibt der Datendienst)
MTX_NEU=1; cmp -s /opt/signagecast/render/signagecast-mediamtx.service /etc/systemd/system/signagecast-mediamtx.service && MTX_NEU=""
install -m 644 /opt/signagecast/render/signagecast-mediamtx.service /etc/systemd/system/signagecast-mediamtx.service
# Bild per HDMI auf diesem Rechner (seit 0.52): nur auf einem echten Rechner, eingeschaltet mit SC_HDMI=1 (das
# Installations-ISO setzt es) und danach gemerkt. Ob und welchen Kanal er zeigt, steuert die Verwaltung („Geräte“).
HDMI=${SC_HDMI:-}
[ -z "$HDMI" ] && [ -f /etc/signagecast/hdmi ] && HDMI=1
if [ "$HDMI" = 1 ] && [ "$UMGEBUNG" = none ]; then
  echo "== Bild per HDMI"
  apt-get install -y -qq --no-install-recommends cage seatd fonts-noto-color-emoji >/dev/null
  # seatd vergibt den Bildschirm an cage – an die Gruppe video, in der der Dienst läuft
  mkdir -p /etc/systemd/system/seatd.service.d
  printf '[Service]\nExecStart=\nExecStart=%s -g video\n' "$(command -v seatd)" > /etc/systemd/system/seatd.service.d/signagecast.conf
  install -m 644 /opt/signagecast/render/signagecast-hdmi.service /etc/systemd/system/signagecast-hdmi.service
  [ -f /etc/signagecast/hdmi ] && [ ! -L /etc/signagecast/hdmi ] || printf '' | $SICHER schreiben /etc/signagecast/hdmi 644
fi
# USB-Datenträger als Speicherort (seit 0.87): nur direkt auf einem Rechner (ISO, Kompakt-Image, Debian) – in LXC und
# Docker bindet der Host ein. Root-Helfer mit festem Ablauf (werkzeug/usb.py): Wunschliste der Verwaltung (Path-Unit),
# An-/Abstecken (udev) und alle 5 Minuten nachprüfen (Timer); eingebunden mit nosuid,nodev,noexec,nosymfollow.
if [ "$UMGEBUNG" = none ]; then
  for u in signagecast-usb.service signagecast-usb.path signagecast-usb.timer; do
    install -m 644 "/opt/signagecast/render/$u" "/etc/systemd/system/$u"
  done
  install -m 644 /opt/signagecast/render/90-signagecast-usb.rules /etc/udev/rules.d/90-signagecast-usb.rules
  [ -n "$CHROOT" ] || udevadm control --reload >/dev/null 2>&1 || true
fi
# Kompakt-Image für den Pi (seit 0.86, Marke legt kompakt/bauen.sh an): Start (Modell, Datenpartition, A/B), Wächter
# (Startbildschirm am HDMI, Hotspot, Passwort-Datei) und Bestätigung einer neuen Systempartition; dazu Vorrang für die
# Anzeige und „Streammodus aus“ als Standard (MediaMTX startet nur mit der Marke stream-an)
if [ -f /usr/lib/signagecast-kompakt/kompakt ]; then
  echo "== Kompakt-Image"
  # seit 0.98 (Inselbetrieb): QR-Codes am Fernseher; fehlt das Paket, steht dort nur Klarschrift
  command -v qrencode >/dev/null || apt-get install -y -qq --no-install-recommends qrencode >/dev/null || true
  for u in signagecast-kompakt-start.service signagecast-kompakt.service signagecast-kompakt-ab.service; do
    install -m 644 "/opt/signagecast/kompakt/$u" "/etc/systemd/system/$u"
  done
  for d in signagecast signagecast-hdmi signagecast-mediamtx; do
    mkdir -p "/etc/systemd/system/$d.service.d"
    install -m 644 "/opt/signagecast/kompakt/$d.conf" "/etc/systemd/system/$d.service.d/kompakt.conf"
  done
  systemctl enable signagecast-kompakt-start.service signagecast-kompakt.service signagecast-kompakt-ab.service >/dev/null 2>&1
fi
systemctl daemon-reload
systemctl enable signagecast signagecast-mediamtx >/dev/null 2>&1
systemctl enable $JETZT signagecast-aktualisieren.path >/dev/null 2>&1
if [ -f /etc/systemd/system/signagecast-usb.service ]; then
  systemctl enable signagecast-usb.service >/dev/null 2>&1
  systemctl enable $JETZT signagecast-usb.path signagecast-usb.timer >/dev/null 2>&1
fi
if [ -n "$CHROOT" ]; then
  # nichts starten – das System läuft gerade nicht (Bau des Images bzw. freie Systempartition)
  [ -f /etc/systemd/system/signagecast-hdmi.service ] && systemctl enable seatd signagecast-hdmi >/dev/null 2>&1
  echo "Fertig (Version $(cat /opt/signagecast/VERSION), ohne Start)."
  exit 0
fi
if [ -f /root/signagecast-startpasswort ]; then
  systemctl enable --now signagecast-startpasswort.path >/dev/null 2>&1
  systemctl start signagecast-startpasswort.service || true     # schon geändert (z. B. vor dem Update)? dann gleich weg
else
  systemctl disable --now signagecast-startpasswort.path >/dev/null 2>&1 || true
fi
systemctl restart signagecast
if [ -n "$MTX_NEU" ]; then systemctl restart signagecast-mediamtx; else systemctl is-active -q signagecast-mediamtx || systemctl start signagecast-mediamtx; fi
if [ -f /etc/signagecast/hdmi ] && [ -f /etc/systemd/system/signagecast-hdmi.service ]; then
  systemctl enable seatd signagecast-hdmi >/dev/null 2>&1
  systemctl restart seatd signagecast-hdmi
fi

if [ -n "${SC_SICHERUNG:-}" ]; then
  # Sicherung einer anderen Instanz übernehmen (Passwort nur über die Umgebung, nie als Argument)
  echo "== Sicherung einspielen: $SC_SICHERUNG"
  for _ in 1 2 3 4 5 6 7 8 9 10; do curl -s -o /dev/null http://127.0.0.1:8080/daten.json && break; sleep 1; done
  python3 -I - "$SC_SICHERUNG" <<'PY'
import base64, json, os, sys, urllib.request
pfad = sys.argv[1]
roh = open(pfad, "rb").read()
if pfad.endswith(".json"):
    ziel, daten = "/api/sicherung", json.loads(roh)
else:
    ziel, daten = "/api/sicherung/zip", {"daten": base64.b64encode(roh).decode(), "passwort": os.environ.get("SC_SICHERUNG_PASSWORT", ""), "strikes": True}
anf = urllib.request.Request("http://127.0.0.1:8080" + ziel, data=json.dumps(daten).encode(),
                             headers={"X-SignageCast": "1", "Content-Type": "application/json"})
r = json.load(urllib.request.urlopen(anf, timeout=300))
print("   eingespielt" if r.get("ok") else "   Fehler: " + str(r.get("fehler")))
sys.exit(0 if r.get("ok") else 1)
PY
  PROFIL=""                               # Sicherung ersetzt die Startliste
fi
if [ -n "$PROFIL" ]; then
  echo "== Profil einspielen: $PROFIL"
  for _ in 1 2 3 4 5 6 7 8 9 10; do curl -s -o /dev/null http://127.0.0.1:8080/daten.json && break; sleep 1; done
  curl -sSf -H "X-SignageCast: 1" -H "Content-Type: application/json" --data-binary "@$PROFIL" http://127.0.0.1:8080/api/sicherung
  echo
fi

IP=$(hostname -I | awk '{print $1}')
echo
echo "Fertig (Version $(cat /opt/signagecast/VERSION))."
[ -n "${UMZUG:-}" ] && echo "  Alte Installation „TV-Stream“ übernommen. Der frühere Systembenutzer „tv“ wird nicht mehr gebraucht."
if konten_da; then   # seit 0.76: mit Zugang ist 19090 die Verwaltung, Cockpit zeigt den Weg dorthin
  echo "  Verwaltung:  https://$IP:19090  (Zugang$([ -n "${NEUER_ADMIN:-}" ] && echo " tvadmin"))"
  echo "  System:      https://$IP:9090   (Cockpit, Benutzer tvadmin$([ -n "${COCKPIT_DA:-}" ] && echo " oder dein Cockpit-Benutzer") – zeigt den Weg zur Verwaltung und die Zugänge)"
else
  echo "  Verwaltung:  https://$IP:9090   (Benutzer tvadmin$([ -n "${COCKPIT_DA:-}" ] && echo " – oder dein Cockpit-Benutzer; SignageCast ist ein neuer Menüpunkt"))"
fi
if [ -n "${NEUER_ADMIN:-}" ]; then
  if [ -n "${SC_PASSWORT:-}" ]; then echo "  Passwort für tvadmin: das vorgegebene (SC_PASSWORT)."
  else echo "  Startpasswort für tvadmin: $STARTPW"
       echo "  (nachlesen: cat /root/signagecast-startpasswort – bitte nach dem ersten Anmelden ändern: Zugang in der Verwaltung unter Einstellungen → Konten & Zugang, Cockpit mit passwd tvadmin)"; fi
fi
echo "  Stream (TV): http://$IP:$PORT/tv   (weitere Fernseher: http://$IP:$PORT/<kennung>)"
echo "  Danach in der Verwaltung unter „Einstellungen → Home Assistant“ Home Assistant einrichten (Anleitung steht dort)."
