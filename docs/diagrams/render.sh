#!/usr/bin/env bash
# Şemaları PNG (kitapçık için, 200 dpi) ve SVG (ölçeklenebilir) olarak üretir.
# Gerekli: Graphviz (sudo apt install graphviz)
set -euo pipefail
cd "$(dirname "$0")"
for f in *.dot; do
  dot -Tpng -Gdpi=200 "$f" -o "${f%.dot}.png"
  dot -Tsvg "$f" -o "${f%.dot}.svg"
  echo "üretildi: ${f%.dot}.png, ${f%.dot}.svg"
done
