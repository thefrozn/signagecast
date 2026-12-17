#!/bin/sh
# SignageCast – Clips des Bausteins „Stimmung“ bauen (seit 0.91, Qualität „Hoch“ seit 0.93). Die Clips liegen NICHT im
# Repo, sondern als eigene Release-Assets (Vorabversionen „stimmung-1“ und „stimmung-2“); app/stimmung.py kennt ihre
# SHA-256. Quelle und Lizenz: docs/LIZENZEN-STIMMUNG.md.
#   sh werkzeug/stimmung_clips.sh <Ordner mit den Pexels-Originalen> <Zielordner>
# Erwartet die Originale als <Pexels-Nummer>.mp4 (Download: https://www.pexels.com/download/video/<Nummer>/).
# Jeder Clip: Ausschnitt, ohne Ton, nahtloser Loop (das Ende blendet über F Sekunden in den Anfang über – der letzte
# Frame geht ohne Sprung in den ersten über), Standbild als JPEG für www/bilder/stimmung/.
#   Standard  <name>.mp4       1920 × 1080, H.264 High@4.0, CRF 22, höchstens 6 Mbit/s, Bildrate des Originals
#   Hoch      <name>-hoch.mp4  3840 × 2160, H.265 Main, 30 fps, höchstens 16 Mbit/s im Schnitt (VBV 15 Mbit/s) – nur wenn der Ausschnitt des
#                              Originals selbst mindestens 3840 × 2160 hat (nie hochrechnen)
# Beide Stufen: gleicher Ausschnitt, gleiche Länge, gleiche Schleife, Keyframe alle 2 s.
set -eu
export LC_ALL=C
QUELLE=$1; ZIEL=$2
mkdir -p "$ZIEL"

# schleife <quelle> <start s> <länge L s> <überblendung F s> <fps> <filter> <breite> <höhe> <ziel> <encoder-optionen…>
schleife() {
  q=$1; s=$2; L=$3; F=$4; fps=$5; vf=$6; b=$7; h=$8; z=$9; shift 9
  ende=$(awk "BEGIN{print $L + $F}")
  nice -n 19 ffmpeg -v error -threads 4 -filter_complex_threads 2 -y -ss "$s" -t "$ende" -i "$q" -an -filter_complex "
    [0:v]${vf}scale=$b:$h:flags=lanczos,fps=$fps,setsar=1,format=yuv420p,split=3[a][b][c];
    [a]trim=$F:$L,setpts=PTS-STARTPTS[mitte];
    [b]trim=$L:$ende,setpts=PTS-STARTPTS,fps=$fps[schwanz];
    [c]trim=0:$F,setpts=PTS-STARTPTS,fps=$fps[kopf];
    [schwanz][kopf]xfade=transition=fade:duration=$F:offset=0[naht];
    [mitte][naht]concat=n=2:v=1[v]" -map "[v]" "$@" -movflags +faststart "$z"
}

# loop <name> <nummer> <start s> <länge L s> <überblendung F s> <fps> <filter vor dem Skalieren> [hoch]
loop() {
  n=$1; id=$2; s=$3; L=$4; F=$5; fps=$6; vf=$7; stufe=${8:-}
  schleife "$QUELLE/$id.mp4" "$s" "$L" "$F" "$fps" "$vf" 1920 1080 "$ZIEL/$n.mp4" \
    -c:v libx264 -profile:v high -level:v 4.0 -preset slow -crf 22 -maxrate 6M -bufsize 12M \
    -g $((fps * 2)) -keyint_min $((fps * 2)) -sc_threshold 0
  ffmpeg -v error -y -ss 1 -i "$ZIEL/$n.mp4" -frames:v 1 -vf scale=1280:720 -q:v 5 "$ZIEL/$n.jpg"
  [ "$stufe" = hoch ] || return 0
  schleife "$QUELLE/$id.mp4" "$s" "$L" "$F" 30 "$vf" 3840 2160 "$ZIEL/$n-hoch.mp4" \
    -r 30 -c:v libx265 -profile:v main -preset slow -crf 24 -tag:v hvc1 \
    -x265-params "log-level=error:pools=4:frame-threads=2:vbv-maxrate=15000:vbv-bufsize=15000:keyint=60:min-keyint=60:scenecut=0"
}

# Feuer (0.91, „stimmung-1“): lagerfeuer nur Full HD, feuerschale nur als Hochkant-Ausschnitt 2160 × 1215 → ohne „Hoch“
loop lagerfeuer  854746   1  16 1.5 24 ""                          # Pixabay (2016, CC0) über Pexels
loop kamin       13270910 1  12 1.5 30 ""                    hoch  # Volodymyr Kostiev, Pexels (4K 60 fps -> 30 fps)
loop feuerschale 29376046 2  16 1.5 24 "crop=2160:1215:0:1500,"    # K (@kelly), Pexels (hochkant -> 16:9 Ausschnitt)
loop kerzen      5555358  1  10 1.5 24 ""                    hoch  # Miguel Á. Padriñán, Pexels (vor dem Verlöschen)
# Weitere Feuer mit 4K (0.93, „stimmung-2“), Originale von Pixabay als pb<Nummer>.mp4
# (Download: https://pixabay.com/videos/<Seite>/ → cdn.pixabay.com/…/<Nummer>…_large.mp4)
loop feuerstelle pb257593 0.5 12 1.5 30 ""                   hoch  # JoshuaWoroniecki, Pixabay
loop feuerrost   pb175974 2  14 1.5 24 ""                    hoch  # Phile-Rain, Pixabay
loop feuerring   pb121239 1  14 1.5 30 ""                    hoch  # terryvalle, Pixabay
# Wasser, Natur, Himmel (0.93, „stimmung-2“), alle Originale 3840 × 2160
loop bachlauf    6701847  2  14 1.5 30 ""                    hoch  # I Am Sorin, Pexels
loop regen       5197762  2  14 1.5 25 ""                    hoch  # Aleks BM, Pexels
loop brandung    4793348  2  14 1.5 30 ""                    hoch  # Ray Raimundo, Pexels
loop aquarium    13192265 2  14 1.5 25 ""                    hoch  # Magda Ehlers, Pexels
loop schneefall  19887145 2  14 1.5 24 ""                    hoch  # Brixiv, Pexels
loop wolken      6772135  0  13 1.5 30 ""                    hoch  # Miguel Á. Padriñán, Pexels (Zeitraffer, 15 s)
loop wiese       8100208  2  14 1.5 30 ""                    hoch  # I Am Sorin, Pexels
loop polarlichter 28492331 1 14 1.5 24 ""                    hoch  # T Honkamies, Pexels (Zeitraffer, 17 s)
(cd "$ZIEL" && sha256sum ./*.mp4 && ls -l ./*.mp4 ./*.jpg)
