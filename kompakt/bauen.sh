#!/bin/sh
# SignageCast Kompakt-Image – Server und Anzeige auf einem Raspberry Pi 4 oder 5 (seit 0.86). Baut aus dem offiziellen
# Raspberry Pi OS Lite (64 bit, mit Prüfsumme) eine Karte mit zwei schreibgeschützten Systempartitionen (A/B) und
# installiert SignageCast mit installieren.sh im chroot (SC_CHROOT=1 – nichts startet, kein Passwort im Image).
# Läuft in GitHub Actions auf ubuntu-24.04-arm (arm64 nativ), als root:
#
#   sudo sh kompakt/bauen.sh <ausgabeordner> <version>
#
# Aufbau (MBR, damit auch ein Pi 3 sie liest und seine Meldung „zu klein“ zeigen kann – kompakt/kompakt.py):
#   p1 FAT SCBOOT 512 MB (autoboot.txt + Startdateien von A)  p2/p3 FAT Boot A/B je 512 MB  p4 erweitert
#   p5 ext4 System A 5 GB (im Image)   p6 System B und p7 Daten legt der erste Start an (das Image bleibt klein).
set -eu
AUS=$1
V=$2
QUELLE=https://downloads.raspberrypi.com/raspios_lite_arm64_latest
HIER=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HIER/.." && pwd)
BOOT_MB=512
ROOT_MB=5120
A=$(mktemp -d)
LOOP=; QLOOP=
aufraeumen() {
  umount -R "$A/root" 2>/dev/null || true
  umount -R "$A/q" 2>/dev/null || true
  [ -n "$LOOP" ] && losetup -d "$LOOP" 2>/dev/null || true
  [ -n "$QLOOP" ] && losetup -d "$QLOOP" 2>/dev/null || true
  rm -rf "$A"
}
trap aufraeumen EXIT

echo "== Raspberry Pi OS Lite laden"
URL=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$QUELLE")
echo "   $URL"
curl -fsSL -o "$A/os.img.xz" "$URL"
SUMME=$(curl -fsSL "$URL.sha256" | awk '{print $1}')
echo "$SUMME  $A/os.img.xz" | sha256sum -c -
xz -d "$A/os.img.xz"
QLOOP=$(losetup -fP --show -r "$A/os.img")
mkdir -p "$A/q/root" "$A/q/boot"
mount -o ro "${QLOOP}p2" "$A/q/root"
mount -o ro "${QLOOP}p1" "$A/q/boot"

echo "== Karte anlegen (MBR: SCBOOT, Boot A, Boot B, erweitert: System A)"
IMG=$A/kompakt.img
GROESSE=$((1 + 3 * BOOT_MB + 1 + ROOT_MB + 2))
truncate -s "${GROESSE}M" "$IMG"
KENNUNG=$(od -An -N4 -tx4 /dev/urandom | tr -d ' \n')
sfdisk -q "$IMG" <<EOF
label: dos
label-id: 0x$KENNUNG
start=2048, size=${BOOT_MB}MiB, type=c
size=${BOOT_MB}MiB, type=c
size=${BOOT_MB}MiB, type=c
type=5
size=${ROOT_MB}MiB, type=83
EOF
LOOP=$(losetup -fP --show "$IMG")
mkfs.vfat -F 32 -n SCBOOT "${LOOP}p1" >/dev/null
mkfs.vfat -F 32 -n SCBOOT-A "${LOOP}p2" >/dev/null
mkfs.vfat -F 32 -n SCBOOT-B "${LOOP}p3" >/dev/null
mkfs.ext4 -q -L SC-SYSTEM-A "${LOOP}p5"
mkdir "$A/root"
mount "${LOOP}p5" "$A/root"
echo "   System kopieren"
cp -a "$A/q/root/." "$A/root/"
mkdir -p "$A/root/boot/firmware"
mount "${LOOP}p2" "$A/root/boot/firmware"
cp -r "$A/q/boot/." "$A/root/boot/firmware/"
umount "$A/q/boot" "$A/q/root"

echo "== SignageCast einbauen (chroot)"
for d in dev dev/pts proc sys; do mount --bind "/$d" "$A/root/$d"; done
mv "$A/root/etc/resolv.conf" "$A/resolv.conf.orig" 2>/dev/null || true
cp -L /etc/resolv.conf "$A/root/etc/resolv.conf"
# Datenpartition gibt es erst am Gerät: der Inhalt von /var/lib/signagecast entsteht hier in einem eigenen Ordner und
# wird zur Vorlage, aus der der erste Start die Datenpartition füllt. /etc/signagecast zeigt in die Datenpartition.
mkdir -p "$A/daten/config" "$A/root/var/lib/signagecast"
mount --bind "$A/daten" "$A/root/var/lib/signagecast"
rm -rf "$A/root/etc/signagecast"
ln -s /var/lib/signagecast/config "$A/root/etc/signagecast"
install -d "$A/root/usr/lib/signagecast-kompakt"
echo "$V" > "$A/root/usr/lib/signagecast-kompakt/kompakt"      # Marke: dies ist das Kompakt-Image
install -m 644 "$REPO/profile/start.json" "$A/root/usr/lib/signagecast-kompakt/start.json"
mkdir -p "$A/root/tmp/sc"
(cd "$REPO" && git archive --format=tar HEAD 2>/dev/null || tar -cf - --exclude=.git .) | tar -xf - -C "$A/root/tmp/sc"
chroot "$A/root" /bin/sh -eu <<'CHROOT'
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
# Kompakt-Image: Partitionen (parted, dosfstools, e2fsprogs), Schreibschutz (overlayroot), Hostname im Heimnetz (avahi),
# WLAN/Hotspot (NetworkManager, iw, rfkill; seit 0.98 Inselbetrieb: nftables, qrencode), Vorrang für die Anzeige (util-linux: taskset, ionice, prlimit)
apt-get install -y -q --no-install-recommends overlayroot parted dosfstools e2fsprogs avahi-daemon libnss-mdns iw rfkill \
  network-manager nftables qrencode util-linux python3 ca-certificates curl minisign
cd /tmp/sc && SC_CHROOT=1 SC_HDMI=1 sh installieren.sh
# Bootbild (seit 0.94): Logo vom Kernel bis zum Startbildschirm – Plymouth und Frist
sh /tmp/sc/player/bootbild/einrichten.sh kompakt
cd / && rm -rf /tmp/sc
# Bild per HDMI gleich beim ersten Start (wie beim Installations-ISO mit „Ja“): Gerät „Dieser Rechner (HDMI)“
touch /var/lib/signagecast/hdmi-start && chown signagecast:signagecast /var/lib/signagecast/hdmi-start
# Streammodus aus (Kompakt-Image): MediaMTX startet nur mit der Marke stream-an – sie fehlt
rm -f /var/lib/signagecast/stream-an
update-initramfs -u -k all
apt-get clean
rm -rf /var/lib/apt/lists/*
# erster Start ohne Dialoge und ohne Vergrößern der Systempartition (die Datenpartition legt kompakt.py an)
systemctl mask userconfig.service >/dev/null 2>&1 || true
systemctl disable getty@tty1.service >/dev/null 2>&1 || true
systemctl disable sshd.service ssh.service >/dev/null 2>&1 || true
[ -d /etc/cloud ] && touch /etc/cloud/cloud-init.disabled
systemctl disable signagecast-startpasswort.path >/dev/null 2>&1 || true   # erledigt kompakt.py (Passwort am HDMI)
# keine Auslagerungsdatei: das System liegt schreibgeschützt, Änderungen im RAM – eine Datei dort kostete RAM
systemctl disable dphys-swapfile.service >/dev/null 2>&1 || true
# nichts vergrößern: System A hat feste Größe, Auslagerung nur als zram im RAM
systemctl mask systemd-growfs-root.service rpi-resize-swap-file.service >/dev/null 2>&1 || true
systemctl enable avahi-daemon NetworkManager >/dev/null 2>&1 || true
mkdir -p /var/lib/NetworkManager
printf '[main]\nNetworkingEnabled=true\nWirelessEnabled=true\nWWANEnabled=true\n' > /var/lib/NetworkManager/NetworkManager.state
mkdir -p /etc/systemd/journald.conf.d /etc/systemd/system.conf.d
printf '[Journal]\nStorage=volatile\nRuntimeMaxUse=32M\n' > /etc/systemd/journald.conf.d/signagecast.conf
printf '[Manager]\nRuntimeWatchdogSec=15\n' > /etc/systemd/system.conf.d/signagecast.conf
echo signagecast > /etc/hostname
sed -i 's/^127\.0\.1\.1.*/127.0.1.1\tsignagecast/' /etc/hosts
: > /etc/machine-id
CHROOT
rm -f "$A/root/etc/resolv.conf"
mv "$A/resolv.conf.orig" "$A/root/etc/resolv.conf" 2>/dev/null || true
umount "$A/root/var/lib/signagecast"
mkdir -p "$A/root/usr/lib/signagecast-kompakt/daten-vorlage"
cp -a "$A/daten/." "$A/root/usr/lib/signagecast-kompakt/daten-vorlage/"
chown --reference="$A/root/usr/lib/signagecast-kompakt/daten-vorlage/config" "$A/root/usr/lib/signagecast-kompakt/daten-vorlage"
# Geheimnisse dürfen nie im Image liegen (sie entstehen am Gerät): Startpasswort, Zugänge, Schlüssel
for f in root/signagecast-startpasswort usr/lib/signagecast-kompakt/daten-vorlage/signagecast.db \
         usr/lib/signagecast-kompakt/daten-vorlage/config/verwaltung.json; do
  [ ! -e "$A/root/$f" ] || { echo "Geheimnis im Image: $f"; exit 1; }
done
# Wurzel ohne „ro“: overlayroot hängt System A selbst schreibgeschützt ein; „ro“ hier machte auch die RAM-Schicht
# darüber schreibgeschützt (systemd-remount-fs)
cat > "$A/root/etc/fstab" <<EOF
proc            /proc           proc    defaults          0       0
PARTUUID=$KENNUNG-05  /               ext4    defaults,noatime  0       1
PARTUUID=$KENNUNG-02  /boot/firmware  vfat    defaults,ro       0       2
EOF

echo "== Boot-Partitionen"
B=$A/root/boot/firmware
# eigene Befehlszeile: Wurzel = System A, schreibgeschützt (overlayroot), ohne Vergrößern beim ersten Start
printf 'console=serial0,115200 console=tty1 root=PARTUUID=%s-05 rootfstype=ext4 fsck.repair=yes rootwait overlayroot=tmpfs quiet splash plymouth.ignore-serial-consoles loglevel=3 logo.nologo vt.global_cursor_default=0 consoleblank=0\n' "$KENNUNG" > "$B/cmdline.txt"
printf '\n[all]\n# SignageCast Kompakt-Image\ndisable_splash=1\n' >> "$B/config.txt"
echo "   Boot A belegt: $(du -sm "$B" | cut -f1) MB von $BOOT_MB"
# Paketliste für die SBOM
dpkg-query --admindir="$A/root/var/lib/dpkg" -W -f '${Package}\t${Version}\t${Architecture}\t${source:Package}\n' > "$A/pakete.tsv"
echo "   $(wc -l < "$A/pakete.tsv") Pakete, System A belegt: $(du -sxm "$A/root" | cut -f1) MB von $ROOT_MB"
mkdir -p "$A/p1"
mount "${LOOP}p1" "$A/p1"
cp -r "$B/." "$A/p1/"                     # Startdateien von A auch in p1 (Pi 3, alte Pi-4-Bootloader ohne autoboot.txt)
# welche Seite startet (Pi 4/5): fest A (p2), zur Probe B (p3) – dasselbe Format schreibt kompakt.py bei Updates
printf '# SignageCast Kompakt-Image: welche Seite startet (Pi 4/5, tryboot_a_b) – schreibt kompakt.py\n[all]\ntryboot_a_b=1\nboot_partition=2\n[tryboot]\nboot_partition=3\n' > "$A/p1/autoboot.txt"
cat "$A/p1/autoboot.txt"
sync
umount "$A/p1"
umount -R "$A/root"
e2fsck -fy "${LOOP}p5" >/dev/null || true
zerofree "${LOOP}p5"
losetup -d "$LOOP"; LOOP=
losetup -d "$QLOOP"; QLOOP=

echo "== Packen"
mkdir -p "$AUS"
N=signagecast-kompakt-v$V.img.xz
GROESSE=$(stat -c %s "$IMG")
xz -T0 -6 -c "$IMG" > "$AUS/$N"
SB=signagecast-kompakt-v$V.cdx.json
python3 "$REPO/werkzeug/sbom.py" kompakt --version "$V" --dpkg "$A/pakete.tsv" --basis "$(basename "$URL")" > "$AUS/$SB"
python3 - "$AUS" "$N" "$V" "$GROESSE" "$(basename "$URL")" "$SB" "$KENNUNG" <<'PY'
import hashlib, json, os, sys, time
aus, n, v, groesse, basis, sb, kennung = sys.argv[1:]
h = hashlib.sha256()
with open(os.path.join(aus, n), "rb") as f:
    for teil in iter(lambda: f.read(1 << 20), b""):
        h.update(teil)
meta = {"art": "signagecast-kompakt-image", "version": v, "datei": n, "sha256": h.hexdigest(),
        "xz_groesse": os.path.getsize(os.path.join(aus, n)), "groesse": int(groesse), "basis": basis, "kennung": kennung,
        "erstellt": time.strftime("%Y-%m-%d"), "mindestens_gb": 16,
        "sbom": {"datei": sb, "sha256": hashlib.sha256(open(os.path.join(aus, sb), "rb").read()).hexdigest()}}
json.dump(meta, open(os.path.join(aus, f"signagecast-kompakt-v{v}.json"), "w"), indent=1)
print(json.dumps(meta, indent=1))
PY
