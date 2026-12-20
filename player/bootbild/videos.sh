#!/bin/sh
# SignageCast – Logo-Videos für den Agenten (seit 0.94) aus den Bildern des Bootbilds bauen – beim Bau der Player-Images
# auf der Baumaschine (ffmpeg nur dort, nicht im Produkt; Videos liegen nie im Repo).
#   status.mp4       Logo wie im Bootbild (Mitte bei 45 % der Höhe) – der Agent schreibt den Zustand klein darunter
#   einrichtung.mp4  kleines Logo oben – die Mitte bleibt frei für Kopplungscode und Hinweise
# Schleife: 125 Bilder (5 s, 25 fps), der Lichtstreifen ist bei Bild 0 und 125 ganz außerhalb – nahtlos mit loop-file.
#   videos.sh <ordner mit plymouth/>   – schreibt status.mp4 und einrichtung.mp4 in diesen Ordner
set -eu
Z=$1
P=$Z/plymouth
mache() {   # mache <name> <maßstab> <x> <y>
  ffmpeg -loglevel error -y -f lavfi -i "color=c=0x141415:s=1920x1080:r=25" -i "$P/logo.png" \
    -framerate 25 -start_number 0 -i "$P/glanz-%03d.png" -filter_complex \
    "[1]scale=iw*$2:ih*$2:flags=lanczos[l];[2]scale=iw*$2:ih*$2:flags=lanczos[g];[0][l]overlay=$3:$4[a];[a][g]overlay=$3:$4:shortest=1,format=yuv420p" \
    -frames:v 125 -c:v libx264 -preset veryslow -tune stillimage -crf 20 -g 125 -movflags +faststart "$Z/$1.mp4"
}
# Lage wie werkzeug/logo/logo_bauen.py (Bild hat 12 px Rand für den Schatten): Logo 1032×216 bei (444, 378)
mache status 1 444 378
mache einrichtung 0.5 702 65
