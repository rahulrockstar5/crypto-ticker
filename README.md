# Pi Crypto Ticker

Live crypto prices on a Raspberry Pi with a 3.5" screen. Change coins, colours and layout from your phone.

![Layouts (sample prices)](preview.png)

## What you need
- Raspberry Pi 3B (tested). Other models may work.
- 3.5" 480x320 GPIO screen (ILI9486 + XPT2046 touch), or any HDMI screen
- microSD card, power supply and Wi-Fi

## Setup

**1. Flash the card.** In Raspberry Pi Imager, choose **Raspberry Pi OS Lite (32-bit)**. Set a username, password and Wi-Fi, and turn on SSH.

**2. Attach the screen and power on.** Then log in from your computer:

```bash
ssh <user>@<pi-ip>
```

**3. Install:**

```bash
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/rahulrockstar5/crypto-ticker.git
cd crypto-ticker
sh install-lite.sh
sh setup-lcd.sh     # only for the 3.5" GPIO screen, skip for HDMI
sudo reboot
```

Using Pi OS **with desktop**? Run `sh install.sh` instead of `sh install-lite.sh`.

## Use it
Open `http://<pi-ip>:8080` on a phone on the same Wi-Fi. Tap the screen to skip to the next coin.

> The settings page has no password. Use it only on a Wi-Fi network you trust.

## Problems
| Problem | Fix |
|---|---|
| White screen | Check that `/boot/firmware/config.txt` says `piscreen` without `,drm` |
| Black screen | Run `sh setup-lcd.sh`, then reboot |
| Upside down | Change the rotation on the settings page |
| Red OFFLINE bar | Check the Pi's internet connection |

Errors: `journalctl -t python3 -n 20`

## Credits
Prices from Binance's public market data. Logos from [cryptocurrency-icons](https://github.com/spothq/cryptocurrency-icons).
