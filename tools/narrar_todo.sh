#!/bin/bash
# Genera audio con Galadriel + música de fondo + spans de karaoke
# para los slugs que falten. Pasarlos como argumentos.
#
# Uso:
#   tools/narrar_todo.sh <slug1> <slug2> ...
#
# Variables de entorno esperadas (se cargan de .env):
#   ELEVENLABS_API_KEY
# Voz y settings fijos a la configuración «Galadriel del barrio» de leyenda.

set -euo pipefail
cd "$(dirname "$0")/.."

source .env
export ELEVENLABS_API_KEY
export ELEVENLABS_VOICE_ID=9odqbbk7cb3CZRaaUJKp
export ELEVENLABS_STABILITY=0.45
export ELEVENLABS_SIMILARITY=0.75
export ELEVENLABS_STYLE=0.55
export ELEVENLABS_SPEAKER_BOOST=true
export ELEVENLABS_PARA_PAUSE=0.5

MUSIC="/Users/juank4835/Downloads/Leyenda_de_las_Sombras_Antiguas_2026-12-18T191917.mp3"

for slug in "$@"; do
  echo ""
  echo "====== $slug ======"
  rm -rf audio/.gen_work
  python3 tools/generate_audio.py "${slug}.html" "audio/${slug}.raw.mp3" "audio/${slug}.alignment.json"
  python3 tools/mix_music.py "audio/${slug}.raw.mp3" "$MUSIC" "audio/${slug}.mp3"
  rm "audio/${slug}.raw.mp3"
  python3 tools/inject_word_spans.py "${slug}.html"
done

echo ""
echo "LISTO."
