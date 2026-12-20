#!/bin/sh
# SignageCast – Bootbild einrichten (seit 0.94). Läuft IM chroot des Images, Ordner player/bootbild liegt unter $Q.
#   einrichten.sh player   Pi-Player und PC-Player: Plymouth bis der Agent übernimmt, Logo-Videos für den Agenten
#   einrichten.sh kompakt  Kompakt-Image: Plymouth bis der Startbildschirm übernimmt
#   einrichten.sh server   installierter Server (ISO): Plymouth wie bei Debian üblich bis zur Anmeldung (Adresse)
# Plymouth läuft nur im System, nicht in der Initramfs (siehe unten); die Kernel-Zeile braucht „splash“.
set -eu
ART=$1
Q=$(cd "$(dirname "$0")" && pwd)
export DEBIAN_FRONTEND=noninteractive
# Plymouth NICHT in die Initramfs: sein Hook zieht ~30 MB (Grafiktreiber, Firmware) hinein, die der Bootloader zusätzlich
# laden muss (gemessen am PC-Player: Startzeit +2,4 s). Plymouth startet stattdessen aus dem System
# (plymouth-start.service, sehr früh) – das Logo kommt knapp später, die Startzeit bleibt. Gleichnamige Dateien unter
# /etc/initramfs-tools haben Vorrang vor denen des Pakets; vor der Installation anlegen, denn schon sie baut die Initramfs.
for d in hooks scripts/init-premount scripts/init-bottom scripts/panic; do
  install -d "/etc/initramfs-tools/$d"
  printf '#!/bin/sh\n# SignageCast: Plymouth startet aus dem System, nicht aus der Initramfs (player/bootbild/einrichten.sh)\n[ "$1" = prereqs ] && exit 0\nexit 0\n' \
    > "/etc/initramfs-tools/$d/plymouth"
  chmod 755 "/etc/initramfs-tools/$d/plymouth"
done
if [ "$ART" = server ]; then
  apt-get install -y -q --no-install-recommends plymouth
else
  apt-get install -y -q --no-install-recommends plymouth plymouth-label    # Text nur für die Fehlerseite nach Frist
fi
T=/usr/share/plymouth/themes/signagecast
install -d "$T"
install -m 644 "$Q"/plymouth/* "$T"/
plymouth-set-default-theme signagecast
if [ "$ART" != server ]; then
  # Das Bootbild bleibt stehen, bis der Agent bzw. der Startbildschirm übernimmt (plymouth quit [--retain-splash]);
  # Debians „quit“ beim Erreichen von multi-user hinterließe sonst bis dahin Schwarz.
  systemctl mask plymouth-quit.service plymouth-quit-wait.service
  install -d /usr/lib/signagecast-bootbild
  install -m 755 "$Q/bootfrist.sh" /usr/lib/signagecast-bootbild/bootfrist.sh
  sed "s/ ART\$/ $ART/" "$Q/signagecast-bootfrist.service" > /etc/systemd/system/signagecast-bootfrist.service
  install -m 644 "$Q/signagecast-bootfrist.timer" /etc/systemd/system/
  systemctl enable signagecast-bootfrist.timer
fi
if [ "$ART" = player ]; then
  install -d /usr/share/signagecast-player/bootbild
  install -m 644 "$Q/status.mp4" "$Q/einrichtung.mp4" /usr/share/signagecast-player/bootbild/
fi
