#!/bin/sh
# Run on the Pi (Raspberry Pi OS with desktop):  sh install.sh
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
sudo apt-get update
sudo apt-get install -y python3-pygame fonts-dejavu-core
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/crypto-ticker.desktop" <<END
[Desktop Entry]
Type=Application
Name=Crypto Ticker
Exec=python3 "$DIR/ticker.py"
END
echo "Done. Reboot, or run now: python3 \"$DIR/ticker.py\""
echo "Change coins from your phone: http://$(hostname -I | awk '{print $1}'):8080"
