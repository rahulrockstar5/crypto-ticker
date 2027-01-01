#!/bin/sh
# Turns on the 3.5" 480x320 GPIO screen (ILI9486 + XPT2046). Run:  sh setup-lcd.sh
set -e
CFG=/boot/firmware/config.txt
[ -f "$CFG" ] || CFG=/boot/config.txt
if grep -q '^dtoverlay=piscreen' "$CFG"; then
    echo "Screen overlay is already in $CFG"
else
    sudo cp "$CFG" "$CFG.backup"
    printf '\n[all]\ndtparam=spi=on\ndtoverlay=piscreen,speed=16000000,rotate=0\n' | sudo tee -a "$CFG" >/dev/null
    echo "Added to $CFG"
fi
echo "Now run: sudo reboot"
