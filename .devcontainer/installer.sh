#!/usr/bin/env bash
# Réinstalle les outils du projet à la création du codespace. Peut être relancé sans risque.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "→ FFmpeg et bibliothèques nécessaires au Chrome de Remotion"
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y ffmpeg \
  libnss3 libdbus-1-3 libatk1.0-0t64 libatk-bridge2.0-0t64 libasound2t64 \
  libxrandr2 libxkbcommon0 libxfixes3 libxcomposite1 libxdamage1 libgbm1 \
  libcups2t64 libcairo2 libpango-1.0-0 libgl1 libglib2.0-0t64

echo "→ Remotion"
npm ci
npx remotion browser ensure

echo "→ Python (OpenCV, librosa, scenedetect)"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

# Dossiers de médias : exclus de Git, donc absents d'un nouveau codespace.
mkdir -p rushs inspirations exports analyse temp

echo "✓ Outils prêts"
