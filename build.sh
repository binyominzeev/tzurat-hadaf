#!/usr/bin/env bash
# Egy parancs: letöltés -> illesztés -> mérés/tördelés -> PDF.   Használat: ./build.sh [config.yaml]
set -euo pipefail
cd "$(dirname "$0")"
CONFIG="${1:-config.live.yaml}"
OUTPUT="${2:-out}"
mkdir -p "$OUTPUT"

echo "==> 1/2 Adatok letöltése és illesztése ($CONFIG)"
python3 pilot.py "$CONFIG" --out "$OUTPUT"

echo "==> 2/2 Tördelés és PDF"
python3 layout.py "$CONFIG" --out "$OUTPUT"

BAD=$(awk -F, 'NR>1 && $2=="inherited"' "$OUTPUT/matches.csv" | wc -l)
echo "Örökölt (nem illesztett) Abudraham-szegmens: $BAD  -> nézd át: $OUTPUT/matches.csv"
echo "Kész: $OUTPUT/page.pdf"
