#!/bin/sh
# Run on the Pi with Raspberry Pi OS Lite, as your normal user (not root):  sh install-lite.sh
set -e
[ "$(id -u)" -ne 0 ] || { echo "Run without sudo."; exit 1; }
DIR="$(cd "$(dirname "$0")" && pwd)"
sudo apt-get update
sudo apt-get install -y --no-install-recommends python3-pygame fonts-dejavu-core libgl1-mesa-dri libegl1 libgles2 libgbm1
sudo usermod -aG video,render,input,tty "$(id -un)"
sudo tee /etc/systemd/system/crypto-ticker.service >/dev/null <<END
[Unit]
Description=Crypto Ticker
After=systemd-user-sessions.service network.target
Conflicts=getty@tty1.service
After=getty@tty1.service

[Service]
User=$(id -un)
PAMName=login
TTYPath=/dev/tty1
StandardInput=tty
StandardOutput=journal
StandardError=journal
Environment=SDL_VIDEODRIVER=kmsdrm
ExecStart=/usr/bin/python3 "$DIR/ticker.py"
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
END
sudo systemctl daemon-reload
sudo systemctl enable crypto-ticker
echo "Done. Now run: sudo reboot"
echo "Change coins from your phone: http://$(hostname -I | awk '{print $1}'):8080"
