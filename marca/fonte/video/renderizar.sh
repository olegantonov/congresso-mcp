#!/bin/sh
# Refaz os dois vídeos e as duas capas em ../saida. Precisa de ffmpeg e de um Python com Playwright e Chromium.
cd "$(dirname "$0")" || exit 1
mkdir -p ../saida
PY=${PY:-python3}
for f in h v; do
  [ $f = h ] && n=congresso-aberto-1920x1080 || n=congresso-aberto-1080x1350
  $PY render.py quadro $f ../saida/$n-capa.png 3.5 && $PY render.py video $f ../saida/$n.mp4 || exit 1
done
echo PRONTO
