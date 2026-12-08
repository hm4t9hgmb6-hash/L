#!/usr/bin/env bash
# Assemble les sous-images rendues par render.js (mode frames) en vidéo 60 i/s avec flou de
# mouvement, puis ajoute le son.
#   tools/encode.sh DOSSIER_SOUS_IMAGES AUDIO.wav SORTIE.mp4 [crf=14] [sous-images=16]
# - tmix moyenne les N sous-images de chaque image (obturateur 0,75) ; on garde une image sur N.
#   16 sous-images : le flou reste continu même sur les mouvements les plus rapides.
# - Conversion RVB → YUV en matrice BT.709 (sinon ffmpeg prend BT.601 et l'orange dérive),
#   balisage sRGB pour un rendu fidèle dans les navigateurs et sur Mac.
# - Exactement autant d'images que la boucle en compte (960 pour 16 s) : la vidéo boucle sans à-coup.
set -euo pipefail
src=$1; audio=$2; out=$3; crf=${4:-14}; sub=${5:-16}
frames=$(( $(find "$src" -maxdepth 1 -name 's_*.png' | wc -l) / sub ))
dur=$(awk -v f="$frames" 'BEGIN { printf "%.3f", f / 60 }')
echo "$frames images, $dur s"
ffmpeg -v error -y -framerate $((60 * sub)) -i "$src/s_%05d.png" -i "$audio" \
  -filter_complex "[0:v]tmix=frames=$sub,select='eq(mod(n\,$sub)\,$((sub - 1)))',setpts=N/(60*TB),scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]" \
  -map "[v]" -map 1:a -r 60 -frames:v "$frames" \
  -c:v libx264 -preset slow -crf "$crf" -profile:v high -tune animation \
  -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 \
  -c:a aac -b:a 256k -t "$dur" -movflags +faststart "$out"
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames,width,height,r_frame_rate -of csv=p=0 "$out"
