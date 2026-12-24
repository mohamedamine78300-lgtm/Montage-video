#!/usr/bin/env bash
# Crée des copies de travail H.264 1080p 30 i/s de rushs/ dans temp/rushs/ (originaux intacts).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p temp/rushs
convertir() {
  local src="$1" nom out tmp
  nom=$(basename "$src"); out="temp/rushs/${nom%.*}.mp4"; tmp="temp/rushs/.${nom%.*}.$$.tmp.mp4"
  if [ "$out" -nt "$src" ]; then echo "déjà prêt : $out"; return; fi
  ffmpeg -v error -nostdin -y -i "$src" -map 0:v:0 -map '0:a:0?' \
    -vf "scale='if(gt(iw,ih),-2,1080)':'if(gt(iw,ih),1080,-2)',fps=30,format=yuv420p" \
    -c:v libx264 -preset veryfast -crf 18 -g 30 -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$tmp" \
    || { rm -f "$tmp"; echo "échec : $src" >&2; return 1; }
  mv "$tmp" "$out"; echo "prêt : $out"
}
export -f convertir
find rushs -maxdepth 1 -type f \( -iname '*.mp4' -o -iname '*.mov' -o -iname '*.m4v' \) -print0 |
  xargs -0 -r -P 2 -I{} bash -euo pipefail -c 'convertir "$1"' _ {}
