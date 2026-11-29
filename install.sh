#!/bin/sh
# ==========================================================
#  online4tech-web-control - direct installer for Enigma2
#  Downloads the plugin files straight from GitHub (no .ipk needed).
#  Run on the receiver (Telnet / SSH):
#  wget -qO- https://raw.githubusercontent.com/online4tech/Online4Tech-WebPanel-c/main/install.sh | sh
# ==========================================================
BASE_URL="${BASE_URL:-https://raw.githubusercontent.com/online4tech/Online4Tech-WebPanel-c/main/Online4TechWebControl}"
PLUGIN_ROOT="${PLUGIN_ROOT:-/usr/lib/enigma2/python/Plugins/Extensions}"
CONF_DIR="${CONF_DIR:-/etc/o4t_panel}"
DIR="$PLUGIN_ROOT/Online4TechWebControl"
TMP="/tmp/o4t_install.$$"
FILES="__init__.py plugin.py panel_server.py iptv_tools.py index.html library.json plugin.png"

fetch() {
    wget -q -O "$2" "$1" 2>/dev/null && [ -s "$2" ] && return 0
    wget -q --no-check-certificate -O "$2" "$1" 2>/dev/null && [ -s "$2" ] && return 0
    curl -fsSL -k -o "$2" "$1" 2>/dev/null && [ -s "$2" ] && return 0
    return 1
}

echo "=================================================="
echo "        Installing online4tech-web-control        "
echo "=================================================="

if ! command -v python3 >/dev/null 2>&1; then
    echo "[ERROR] python3 not found on this receiver."
    exit 1
fi

rm -rf "$TMP"; mkdir -p "$TMP"
for f in $FILES; do
    echo "[*] downloading $f"
    if ! fetch "$BASE_URL/$f" "$TMP/$f"; then
        echo "[ERROR] could not download: $BASE_URL/$f"
        echo "        - check the receiver internet / DNS"
        echo "        - check the GitHub repo is PUBLIC and the files are uploaded"
        rm -rf "$TMP"
        exit 1
    fi
done
if ! grep -q "PluginDescriptor" "$TMP/plugin.py"; then
    echo "[ERROR] downloaded plugin.py is not valid"
    rm -rf "$TMP"
    exit 1
fi

pkill -f panel_server.py 2>/dev/null
# remove the old package name if it was installed
command -v opkg >/dev/null 2>&1 && opkg remove enigma2-plugin-extensions-online4techpanel >/dev/null 2>&1
rm -rf "$PLUGIN_ROOT/Online4TechPanel"

rm -rf "$DIR"; mkdir -p "$DIR"
cp "$TMP"/* "$DIR"/
chmod 755 "$DIR/panel_server.py"
rm -rf "$TMP"

mkdir -p "$CONF_DIR"
[ -f "$CONF_DIR/autostart" ] || touch "$CONF_DIR/autostart"

if ! python3 -c "import http.server, json, subprocess" 2>/dev/null; then
    echo "[!] Missing Python modules. Run: opkg install python3-netserver python3-json python3-shell"
fi

IP=$(ifconfig 2>/dev/null | grep 'inet ' | grep -v '127.0.0.1' | awk '{print $2}' | cut -d: -f2 | head -n 1)
echo "=================================================="
echo " Installed OK"
echo " 1) Plugins > online4tech-web-control > press GREEN"
echo " 2) Browse to: http://${IP:-RECEIVER_IP}:9090"
echo "    (the PIN is shown on the plugin screen)"
echo "=================================================="

if [ -z "$NO_RESTART" ]; then
    echo "Restarting the GUI in 3 seconds..."
    sleep 3
    killall -9 enigma2 2>/dev/null || { init 4; sleep 3; init 3; }
fi
exit 0
