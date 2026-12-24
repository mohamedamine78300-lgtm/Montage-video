#!/usr/bin/env bash
# Export Master 1080p : 1920x1080 (ou 1080x1920 si la composition est verticale), H.264 CRF 16 preset slow, bt709, nom unique, miniature et contrôle final.
# UHD=1 devant la commande : export 4K (3840x2160 ou 2160x3840), bien plus long et plus lourd.
# CONCURRENCE=2 : deux images à la fois, à réserver au 1080p.
# Usage : bash outils/exporter.sh <Composition> <nom> [seconde_miniature] [options remotion...]
set -euo pipefail
cd "$(dirname "$0")/.."
comp="${1:?composition}"; nom="${2:?nom}"; vignette="${3:-1}"; shift $(( $# < 3 ? $# : 3 ))
if [ "${UHD:-0}" = 1 ]; then echelle=2; grand=3840; petit=2160; else echelle=1; grand=1920; petit=1080; fi
mkdir -p exports
base="exports/${nom}"; i=2
while [ -e "$base.mp4" ] || [ -e "$base.jpg" ]; do base="exports/${nom}_v$i"; i=$((i + 1)); done
# 1) images rendues par tronçons quasi sans perte ; 2) encodage final « slow » une fois Chrome fermé.
# Les deux à la fois saturent la mémoire en 4K (x264 slow garde ~50 images en attente).
# En cas d'échec, les tronçons finis restent sur le disque : relancer avec REPRISE=<dossier affiché>.
d="${REPRISE:-$(mktemp -d)}"
trap 'c=$?; if ((c)); then echo "échec ; reprendre avec REPRISE=$d" >&2; else rm -rf "$d"; fi' EXIT
rm -rf "$d/site"
npx remotion bundle --out-dir "$d/site" --log=error
total=$(npx remotion compositions "$d/site" | awk -v c="$comp" '$1 == c { print $4 }')
[[ "$total" =~ ^[0-9]+$ ]] || { echo "composition introuvable : $comp" >&2; exit 1; }
pas=60; : > "$d/liste.txt"
for ((de = 0; de < total; de += pas)); do
  a=$((de + pas - 1)); ((a < total)) || a=$((total - 1)); t="$d/$(printf %06d "$de").mp4"
  # nom définitif donné seulement à un tronçon complet : un fichier présent est donc réutilisable
  for essai in 1 2 3; do
    [ -e "$t" ] && break
    # une seule image à la fois par défaut : à deux en 4K, Chrome manque de mémoire sous 16 Go
    npx remotion render "$d/site" "$comp" "$d/encours.mp4" --frames="$de-$a" --muted --concurrency=${CONCURRENCE:-1} --codec=h264 --scale=$echelle --crf=5 --x264-preset=ultrafast \
      --pixel-format=yuv420p --color-space=bt709 --image-format=jpeg --jpeg-quality=98 --gl=swangle --log=error "$@" 2> "$d/erreurs.txt" && mv "$d/encours.mp4" "$t" && break
    grep -m1 Error "$d/erreurs.txt" | cut -c1-200 >&2 || true
    ((essai < 3)) || { echo "tronçon $de-$a : trois échecs" >&2; exit 1; }
    echo "tronçon $de-$a : nouvel essai"
  done
  echo "file '$t'" >> "$d/liste.txt"; echo "$(date +%T) images $((a + 1))/$total"
done
npx remotion render "$d/site" "$comp" "$d/son.wav" --codec=wav --log=error "$@"
echo "$(date +%T) encodage final"
ffmpeg -v error -nostdin -n -f concat -safe 0 -i "$d/liste.txt" -i "$d/son.wav" -map 0:v -map 1:a -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p \
  -colorspace bt709 -color_trc bt709 -color_primaries bt709 -color_range tv -c:a aac -b:a 320k -movflags +faststart "$base.mp4"
[ "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$base.mp4")" = "$total" ] || { echo "images manquantes dans $base.mp4" >&2; exit 1; }
infos=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,color_space,color_transfer,color_primaries -of default=nw=1 "$base.mp4")
for attendu in codec_name=h264 color_space=bt709 color_transfer=bt709 color_primaries=bt709; do
  grep -qx "$attendu" <<< "$infos" || { echo "export non conforme : $attendu attendu, obtenu :" >&2; echo "$infos" >&2; exit 1; }
done
grep -qx "width=$grand" <<< "$infos" && grep -qx "height=$petit" <<< "$infos" || { grep -qx "width=$petit" <<< "$infos" && grep -qx "height=$grand" <<< "$infos"; } ||
  { echo "export non conforme : ${grand}x$petit attendu, obtenu :" >&2; echo "$infos" >&2; exit 1; }
ffmpeg -v error -nostdin -n -ss "$vignette" -i "$base.mp4" -frames:v 1 -q:v 2 "$base.jpg"
echo "✓ $base.mp4 ($(du -h "$base.mp4" | cut -f1)) et $base.jpg"
