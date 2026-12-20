#!/bin/sh
# SignageCast – letzter Schritt im Debian-Installer (preseed/late_command, Installations-ISO seit 0.52):
# fragt „Bild per HDMI?“ und legt das Programm für den ersten Start ab. SignageCast selbst installiert sich erst beim
# ersten Start (signagecast-ersteinrichtung.service) – im Installer läuft kein systemd, das Skript braucht ihn.
set -e
Q=/cdrom/signagecast
# shellcheck source=/dev/null
. /usr/share/debconf/confmodule
debconf-loadtemplate signagecast "$Q/vorlagen"
db_fset signagecast/hdmi seen false
db_input critical signagecast/hdmi || true
db_go || true
db_get signagecast/hdmi
HDMI=0
[ "$RET" = true ] && HDMI=1

Z=/target/opt/signagecast-installation
mkdir -p "$Z"
tar -xzf "$Q/signagecast.tar.gz" -C "$Z"
echo "SC_HDMI_START=$HDMI" > "$Z/antworten"
# Zugang tvadmin auf 19090 mit dem Passwort aus dem Installer (seit 0.81.1): nur der Hash kommt auf die Platte
if [ -s /tmp/signagecast-passwort ]; then
  ( umask 077
    chroot /target python3 -I /opt/signagecast-installation/iso/zugang-hash.py < /tmp/signagecast-passwort > "$Z/zugang" ) || rm -f "$Z/zugang"
fi
rm -f /tmp/signagecast-passwort
cp "$Z/iso/signagecast-ersteinrichtung.service" /target/etc/systemd/system/
mkdir -p /target/etc/systemd/system/multi-user.target.wants
ln -sf /etc/systemd/system/signagecast-ersteinrichtung.service /target/etc/systemd/system/multi-user.target.wants/
# Anmeldebildschirm (Konsole): Adresse der Verwaltung – \4 setzt agetty durch die IPv4-Adresse
mkdir -p /target/etc/issue.d
printf 'SignageCast – Verwaltung / admin:  https://\\4:19090   (tvadmin)\n\n' > /target/etc/issue.d/signagecast.issue
# Bootbild (seit 0.94): Logo statt Startmeldungen bis zur Anmeldung (dort steht die Adresse der Verwaltung).
# GRUB versteckt wie beim PC-Player – Esc zeigt das Menü, Esc während des Logos die Startmeldungen.
# Ein Fehler hier darf die Installation nie abbrechen (set -e): dann startet der Server wie bisher mit Meldungen.
if in-target sh /opt/signagecast-installation/player/bootbild/einrichten.sh server; then
  sed -i -e 's/^GRUB_CMDLINE_LINUX_DEFAULT=.*/GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"/' -e 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=1/' \
    /target/etc/default/grub
  grep -q '^GRUB_TIMEOUT_STYLE=' /target/etc/default/grub || echo 'GRUB_TIMEOUT_STYLE=hidden' >> /target/etc/default/grub
  in-target update-grub || true
  in-target update-initramfs -u -k all || true
fi
