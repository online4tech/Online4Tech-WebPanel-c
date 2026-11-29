#!/bin/sh
# ==========================================================
#  online4tech-web-control - one-line installer for Enigma2
#  Run on the receiver (Telnet / SSH):
#  wget -qO- https://raw.githubusercontent.com/online4tech/Online4Tech-WebPanel/main/install.sh | sh
# ==========================================================
IPK_URL="https://raw.githubusercontent.com/online4tech/Online4Tech-WebPanel/main/enigma2-plugin-extensions-online4tech-web-control_1.5_all.ipk"
TMP="/tmp/o4t_web_control.ipk"

echo "=================================================="
echo "     Installing online4tech-web-control ...       "
echo "=================================================="

pkill -f panel_server.py 2>/dev/null
# remove the previous name of this plugin if installed
opkg remove enigma2-plugin-extensions-online4techpanel >/dev/null 2>&1

wget -O "$TMP" "$IPK_URL" || { echo "Download failed - check internet / link"; exit 1; }
opkg install --force-reinstall "$TMP" || { echo "Install failed"; rm -f "$TMP"; exit 1; }
rm -f "$TMP"

IP=$(ifconfig 2>/dev/null | grep 'inet ' | grep -v '127.0.0.1' | awk '{print $2}' | cut -d: -f2 | head -n 1)
echo "=================================================="
echo "Installed OK. Restarting the GUI in 3 seconds..."
echo "Then: Plugins > online4tech-web-control > press GREEN"
echo "Browse to: http://${IP:-RECEIVER_IP}:9090"
echo "(the PIN is shown on the plugin screen)"
echo "=================================================="
sleep 3
init 4; sleep 3; init 3
exit 0
