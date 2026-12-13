#!/bin/sh
# SignageCast – Clips des Bausteins „Stimmung“ bauen (seit 0.91). Die Clips liegen NICHT im Repo, sondern als eigenes
# Release-Asset (Vorabversion „stimmung-1“); app/stimmung.py kennt ihre SHA-256. Quelle und Lizenz: docs/LIZENZEN-STIMMUNG.md.
#   sh werkzeug/stimmung_clips.sh <Ordner mit den Pexels-Originalen> <Zielordner>
# Erwartet die Originale als <Pexels-Nummer>.mp4 (Download: https://www.pexels.com/download/video/<Nummer>/).
# Jeder Clip: Ausschnitt, Full HD, ohne Ton, H.264 High@4.0, nahtloser Loop (das Ende blendet über F Sekunden in den
# Anfang über – der letzte Frame geht ohne Sprung in den ersten über), Standbild als JPEG für www/bilder/stimmung/.
set -eu
export LC_ALL=C
QUELLE=$1; ZIEL=$2
mkdir -p "$ZIEL"

# loop <name> <nummer> <start s> <länge L s> <überblendung F s> <fps> <filter vor dem Skalieren>
loop() {
  n=$1; id=$2; s=$3; L=$4; F=$5; fps=$6; vf=$7
  ende=$(awk "BEGIN{print $L + $F}")
  ffmpeg -v error -y -ss "$s" -t "$ende" -i "$QUELLE/$id.mp4" -an -filter_complex "
    [0:v]${vf}scale=1920:1080:flags=lanczos,fps=$fps,setsar=1,format=yuv420p,split=3[a][b][c];
    [a]trim=$F:$L,setpts=PTS-STARTPTS[mitte];
    [b]trim=$L:$ende,setpts=PTS-STARTPTS,fps=$fps[schwanz];
    [c]trim=0:$F,setpts=PTS-STARTPTS,fps=$fps[kopf];
    [schwanz][kopf]xfade=transition=fade:duration=$F:offset=0[naht];
    [mitte][naht]concat=n=2:v=1[v]" -map "[v]" \
    -c:v libx264 -profile:v high -level:v 4.0 -preset slow -crf 22 -maxrate 6M -bufsize 12M \
    -g $((fps * 2)) -keyint_min $((fps * 2)) -sc_threshold 0 -movflags +faststart "$ZIEL/$n.mp4"
  ffmpeg -v error -y -ss 1 -i "$ZIEL/$n.mp4" -frames:v 1 -vf scale=1280:720 -q:v 5 "$ZIEL/$n.jpg"
}

loop lagerfeuer  854746   1  16 1.5 24 ""                          # Pixabay (2016, CC0) über Pexels
loop kamin       13270910 1  12 1.5 30 ""                          # Volodymyr Kostiev, Pexels (4K 60 fps -> 30 fps)
loop feuerschale 29376046 2  16 1.5 24 "crop=2160:1215:0:1500,"    # K (@kelly), Pexels (hochkant -> 16:9 Ausschnitt)
loop kerzen      5555358  1  10 1.5 24 ""                          # Miguel Á. Padriñán, Pexels (vor dem Verlöschen)
(cd "$ZIEL" && sha256sum ./*.mp4 && ls -l ./*.mp4 ./*.jpg)
