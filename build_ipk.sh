#!/bin/sh
# Rebuilds the .ipk from the files in this repo (run on a PC / Linux / Termux).
set -e
cd "$(dirname "$0")"
chmod 755 CONTROL/postinst CONTROL/prerm 2>/dev/null || true
NAME="enigma2-plugin-extensions-online4tech-web-control"
VER=$(grep '^Version:' CONTROL/control | awk '{print $2}')
W=$(mktemp -d)
mkdir -p "$W/data/usr/lib/enigma2/python/Plugins/Extensions"
cp -r Online4TechWebControl "$W/data/usr/lib/enigma2/python/Plugins/Extensions/"
find "$W" -name "__pycache__" -prune -exec rm -rf {} +
echo "2.0" > "$W/debian-binary"
(cd CONTROL && tar --owner=0 --group=0 -czf "$W/control.tar.gz" ./control ./postinst ./prerm)
(cd "$W/data" && tar --owner=0 --group=0 -czf "$W/data.tar.gz" ./usr)
OUT="$(pwd)/${NAME}_${VER}_all.ipk"
rm -f "$OUT"
(cd "$W" && ar -r "$OUT" debian-binary control.tar.gz data.tar.gz >/dev/null 2>&1)
rm -rf "$W"
echo "Built: $OUT"
