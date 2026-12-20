#!/bin/sh
# SignageCast – Bootbild einrichten (seit 0.94). Läuft IM chroot des Images, Ordner player/bootbild liegt unter $Q.
#   einrichten.sh player   Pi-Player und PC-Player: Plymouth bis der Agent übernimmt, Logo-Videos für den Agenten
#   einrichten.sh kompakt  Kompakt-Image: Plymouth bis der Startbildschirm übernimmt
#   einrichten.sh server   installierter Server (ISO): Plymouth wie bei Debian üblich bis zur Anmeldung (Adresse)
# Danach muss das Image sein initramfs neu bauen (update-initramfs), die Kernel-Zeile braucht „splash“.
set -eu
ART=$1
Q=$(cd "$(dirname "$0")" && pwd)
export DEBIAN_FRONTEND=noninteractive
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
