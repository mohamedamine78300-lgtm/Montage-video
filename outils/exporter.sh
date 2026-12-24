#!/usr/bin/env bash
# Export Master : 1920x1080, H.264 CRF 15, bt709, nom unique, miniature et contrôle final.
# Usage : bash outils/exporter.sh <Composition> <nom> [seconde_miniature] [options remotion...]
set -euo pipefail
cd "$(dirname "$0")/.."
comp="${1:?composition}"; nom="${2:?nom}"; vignette="${3:-1}"; shift $(( $# < 3 ? $# : 3 ))
mkdir -p exports
base="exports/${nom}"; i=2
while [ -e "$base.mp4" ] || [ -e "$base.jpg" ]; do base="exports/${nom}_v$i"; i=$((i + 1)); done
npx remotion render "$comp" "$base.mp4" --codec=h264 --crf=15 --pixel-format=yuv420p --color-space=bt709 \
  --image-format=jpeg --jpeg-quality=95 --audio-bitrate=320k --gl=swangle --log=error "$@"
infos=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,color_space,color_transfer,color_primaries -of default=nw=1 "$base.mp4")
for attendu in codec_name=h264 width=1920 height=1080 color_space=bt709 color_transfer=bt709 color_primaries=bt709; do
  grep -qx "$attendu" <<< "$infos" || { echo "export non conforme : $attendu attendu, obtenu :" >&2; echo "$infos" >&2; exit 1; }
done
ffmpeg -v error -nostdin -n -ss "$vignette" -i "$base.mp4" -frames:v 1 -q:v 2 "$base.jpg"
echo "✓ $base.mp4 ($(du -h "$base.mp4" | cut -f1)) et $base.jpg"
