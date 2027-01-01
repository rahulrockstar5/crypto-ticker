#!/usr/bin/env python3
"""Crypto desk ticker for Raspberry Pi. Change coins from your phone: http://<pi-ip>:8080"""
import fcntl, glob, html, json, os, re, struct, sys, threading, time
import urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "config.json")
LOGOS = os.path.join(HERE, "logos")
API = "https://data-api.binance.vision/api/v3/ticker/24hr"   # free, no API key
PORT, W, H = 8080, 480, 320            # drawn at 480x320, scaled to your screen
REFRESH = 3                            # seconds between price updates
SYMBOL = re.compile(r"[A-Z0-9]{1,10}")
NAMES = {"BTC": "Bitcoin", "ETH": "Ethereum", "SOL": "Solana", "BNB": "BNB",
         "XRP": "XRP", "DOGE": "Dogecoin"}

WHITE, INK = (255, 255, 255), (8, 14, 70)
CYAN, GREEN, RED = (120, 220, 255), (20, 160, 90), (215, 40, 80)

lock = threading.Lock()
cfg = {"coins": ["BTC", "ETH", "SOL"], "view": "single", "seconds": 8, "bg": "#0a14be",
       "rotate": 0, "dim": 100, "flash": True, "pause": False, "refresh": REFRESH}
prices, last_ok, wake = {}, 0.0, threading.Event()

def set_theme(color):
    """Background colour from the web page; header and text colours follow it."""
    global BG, BAR, FG, DIM, UP, DOWN
    BG = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    light = 0.299 * BG[0] + 0.587 * BG[1] + 0.114 * BG[2] > 150
    FG = (10, 14, 40) if light else WHITE
    BAR = tuple(int(v * (0.85 if light else 0.45)) for v in BG)
    DIM = tuple(int(b * 0.3 + f * 0.7) for b, f in zip(BG, FG))
    UP, DOWN = ((0, 95, 50), (160, 0, 40)) if light else ((90, 255, 160), (255, 120, 150))

def load_config():
    try:
        with open(CONFIG) as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass

def save_config():
    with open(CONFIG + ".tmp", "w") as f:
        json.dump(cfg, f)
    os.replace(CONFIG + ".tmp", CONFIG)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "pi-ticker"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return r.read()

def fetch(coins):
    pairs = json.dumps([c + "USDT" for c in coins], separators=(",", ":"))
    rows = json.loads(get(API + "?symbols=" + urllib.parse.quote(pairs)))
    return {r["symbol"][:-4]: {k: float(r[k]) for k in
            ("lastPrice", "priceChange", "priceChangePercent", "openPrice", "highPrice", "lowPrice")}
            for r in rows}

def fetch_logo(c):
    path = os.path.join(LOGOS, c.lower() + ".png")
    if os.path.exists(path):
        return
    for url in (f"https://raw.githubusercontent.com/spothq/cryptocurrency-icons/master/128/color/{c.lower()}.png",
                f"https://assets.coincap.io/assets/icons/{c.lower()}@2x.png"):
        try:
            data = get(url)
            if data.startswith(b"\x89PNG"):
                with open(path, "wb") as f:
                    f.write(data)
                return
        except OSError:
            pass

def price_loop():
    global last_ok
    while True:
        wake.clear()
        with lock:
            coins = list(cfg["coins"])
        try:
            new = fetch(coins)
            with lock:
                prices.update(new)
                last_ok = time.time()
        except Exception as e:
            print("price fetch failed:", e, file=sys.stderr)
        for c in coins:
            fetch_logo(c)
        wake.wait(cfg["refresh"])

class Web(BaseHTTPRequestHandler):
    def choices(self, current, options):
        return "".join(f'<option value="{v}"{" selected" if v == current else ""}>{t}</option>' for v, t in options)

    def page(self, msg=""):
        with lock:
            coins, view, secs, bg = " ".join(cfg["coins"]), cfg["view"], cfg["seconds"], cfg["bg"]
        opts = "".join(f'<option value="{v}"{" selected" if v == view else ""}>{t}</option>'
                       for v, t in (("single", "One coin at a time"), ("list", "All in a list")))
        with lock:
            c = dict(cfg)
        rotations = self.choices(c["rotate"], ((0, "Landscape"), (90, "Portrait"), (180, "Landscape, upside down"),
                                               (270, "Portrait, upside down")))
        body = f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Crypto ticker</title><style>body{{font:18px sans-serif;max-width:420px;margin:24px auto;padding:0 16px}}
input,select,button{{font:inherit;width:100%;padding:10px;margin:6px 0 16px;box-sizing:border-box}}</style>
<h2>Crypto ticker</h2><p>{html.escape(msg)}</p>
<form method=post style="display:flex;gap:8px"><button name=act value=prev>&#9664; Previous</button>
<button name=act value=pause>{"Resume" if c["pause"] else "Pause"}</button><button name=act value=next>Next &#9654;</button></form>
<form method=post>
<label>Coins (space separated)</label><input name=coins value="{html.escape(coins)}">
<label>Layout</label><select name=view>{opts}</select>
<label>Seconds per coin</label><input name=seconds type=number min=3 max=120 value="{secs}">
<label>Background colour</label><input name=bg type=color value="{html.escape(bg)}" style="height:56px">
<label>Screen rotation</label><select name=rotate>{rotations}</select>
<label>Screen dimming (% brightness of the picture)</label><input name=dim type=range min=10 max=100 step=5 value="{c["dim"]}">
<label>Flash when price moves</label><select name=flash>{self.choices(int(c["flash"]), ((1, "On"), (0, "Off")))}</select>
<label>Update prices every (seconds)</label><input name=refresh type=number min=2 max=60 value="{c["refresh"]}">
<button>Save</button></form>""".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.page()

    def do_POST(self):
        n = min(int(self.headers.get("Content-Length", 0)), 2000)
        form = urllib.parse.parse_qs(self.rfile.read(n).decode(errors="ignore"))
        act = form.get("act", [""])[0]
        if act == "pause":
            with lock:
                cfg["pause"] = not cfg["pause"]
                save_config()
            return self.page("Paused." if cfg["pause"] else "Resumed.")
        if act in ("next", "prev"):
            steps.append(1 if act == "next" else -1)
            return self.page()
        def number(key, low, high):
            v = form.get(key, [""])[0]
            return max(low, min(high, int(v))) if v.isdigit() else cfg[key]
        coins = list(dict.fromkeys(form.get("coins", [""])[0].upper().replace(",", " ").split()))
        if not 1 <= len(coins) <= 10 or not all(SYMBOL.fullmatch(c) for c in coins):
            return self.page("Enter 1 to 10 symbols, e.g. BTC ETH SOL")
        try:
            fetch(coins)                      # Binance rejects unknown symbols
        except Exception:
            return self.page("Not saved: a symbol isn't on Binance (vs USDT), or there's no internet.")
        view = form.get("view", ["single"])[0]
        secs = form.get("seconds", ["8"])[0]
        bg = form.get("bg", [""])[0]
        with lock:
            rot = number("rotate", 0, 270)
            cfg.update(rotate=rot if rot in (0, 90, 180, 270) else 0, dim=number("dim", 10, 100),
                       refresh=number("refresh", 2, 60), flash=form.get("flash", ["1"])[0] == "1")
            if re.fullmatch(r"#[0-9a-fA-F]{6}", bg):
                cfg["bg"] = bg
            cfg.update(coins=coins, view=view if view in ("single", "list") else "single",
                       seconds=max(3, min(120, int(secs) if secs.isdigit() else 8)))
            save_config()
        wake.set()
        self.page("Saved.")

    def log_message(self, *a):
        pass

def money(v, sign=False, ref=None):
    ref = v if ref is None else ref
    d = 2 if abs(ref) >= 100 else 4 if abs(ref) >= 1 else 6
    return f"{v:+,.{d}f}" if sign else f"{v:,.{d}f}"

fonts, logos = {}, {}

def text(s, size, color, x, y, anchor="topleft", maxw=None):
    while True:
        if size not in fonts:
            fonts[size] = pygame.font.SysFont("dejavusans", size, bold=True)
        img = fonts[size].render(s, True, color)
        if not maxw or img.get_width() <= maxw or size <= 10:
            break
        size -= 2
    screen.blit(img, img.get_rect(**{anchor: (x, y)}))

def logo(c, size, x, y):
    if (c, size) not in logos:
        try:
            img = pygame.image.load(os.path.join(LOGOS, c.lower() + ".png")).convert_alpha()
            logos[c, size] = pygame.transform.smoothscale(img, (size, size))
        except (pygame.error, OSError):
            pygame.draw.circle(screen, DIM, (x + size // 2, y + size // 2), size // 2)
            text(c[0], size // 2, INK, x + size // 2, y + size // 2, "center")
            return
    screen.blit(logos[c, size], (x, y))

def draw_portrait(c, p, flash):
    screen.fill(BG)
    pygame.draw.rect(screen, BAR, (0, 0, W, 96))
    logo(c, 56, 12, 20)
    text(NAMES.get(c, c), 32, FG, 80, 22, maxw=228)
    text(c + "/USDT", 18, DIM, 80, 62)
    if not p:
        return text("Loading...", 32, FG, W // 2, 260, "center")
    box = pygame.Rect(10, 110, W - 20, 100)
    pygame.draw.rect(screen, flash or CYAN, box)
    text("$" + money(p["lastPrice"]), 54, WHITE if flash else INK, *box.center, "center", box.w - 16)
    pygame.draw.rect(screen, GREEN if p["priceChange"] >= 0 else RED, (10, 222, W - 20, 70))
    text(f'{p["priceChangePercent"]:+.2f}%', 32, WHITE, W // 2, 242, "center")
    text(money(p["priceChange"], True, p["lastPrice"]), 20, WHITE, W // 2, 274, "center")
    for i, (label, key) in enumerate((("24h open", "openPrice"), ("24h high", "highPrice"), ("24h low", "lowPrice"))):
        y = 320 + i * 52
        text(label, 22, FG, 14, y)
        text(money(p[key]), 26, FG, W - 14, y - 2, "topright", 180)

def draw_single(c, p, flash):
    if H > W:
        return draw_portrait(c, p, flash)
    screen.fill(BG)
    pygame.draw.rect(screen, BAR, (0, 0, W, 62))
    logo(c, 46, 12, 8)
    text(NAMES.get(c, c), 30, FG, 70, 14, maxw=260)
    text(c + "/USDT", 18, DIM, W - 12, 24, "topright")
    if not p:
        return text("Loading...", 32, FG, W // 2, 180, "center")
    box = pygame.Rect(12, 74, W - 24, 78)
    pygame.draw.rect(screen, flash or CYAN, box)
    text("$" + money(p["lastPrice"]), 58, WHITE if flash else INK, *box.center, "center", box.w - 16)
    up = p["priceChange"] >= 0
    pygame.draw.rect(screen, GREEN if up else RED, (210, 162, 258, 34))
    text(f'{money(p["priceChange"], True, p["lastPrice"])}  ({p["priceChangePercent"]:+.2f}%)', 22, WHITE, 460, 179, "midright", 244)
    text("24h change", 22, FG, 16, 167)
    for i, (label, key) in enumerate((("24h open", "openPrice"), ("24h high", "highPrice"), ("24h low", "lowPrice"))):
        y = 208 + i * 36
        text(label, 22, FG, 16, y)
        text(money(p[key]), 26, FG, 460, y - 2, "topright")

def draw_list(coins, snap):
    screen.fill(BG)
    rows = coins[:5]
    h = H // len(rows)
    for i, c in enumerate(rows):
        y, p = i * h, snap.get(c)
        size = min(56, h - 14)
        logo(c, size, 10, y + (h - size) // 2)
        text(c, 30, FG, 78, y + h // 2, "midleft", 100)
        if p:
            text("$" + money(p["lastPrice"]), 38, FG, W - 12, y + h * 0.38, "midright", W - 170)
            col = UP if p["priceChangePercent"] >= 0 else DOWN
            text(f'{p["priceChangePercent"]:+.2f}%', 20, col, W - 12, y + h * 0.76, "midright")
        pygame.draw.line(screen, BAR, (0, y + h - 1), (W, y + h - 1), 2)

SYSFS, DEV = "/sys/class/graphics", "/dev"

def read(path):
    with open(path) as f:
        return f.read().strip()

class SpiScreen:
    """The 3.5" GPIO LCD: write pixels straight to its framebuffer."""
    def __init__(self, sys_dir):
        self.size = tuple(map(int, read(sys_dir + "/virtual_size").split(",")))
        self.stride, self.bpp = int(read(sys_dir + "/stride")), int(read(sys_dir + "/bits_per_pixel"))
        masks = (0xF800, 0x07E0, 0x001F, 0) if self.bpp == 16 else (0xFF0000, 0xFF00, 0xFF, 0)
        self.out = pygame.Surface(self.size, 0, self.bpp, masks)
        self.fb = open(os.path.join(DEV, os.path.basename(sys_dir)), "r+b", buffering=0)
        self.last = None

    @staticmethod
    def find():
        for d in sorted(glob.glob(SYSFS + "/fb[0-9]*")):
            if "ili9" in read(d + "/name").lower():
                return d

    def show(self, frame):
        if self.size[1] > self.size[0]:                    # panel is in portrait mode
            frame = pygame.transform.rotate(frame, 90)
        self.out.blit(pygame.transform.smoothscale(frame, self.size), (0, 0))
        raw, pitch, row = self.out.get_buffer().raw, self.out.get_pitch(), self.size[0] * self.bpp // 8
        if raw == self.last:
            return                                         # nothing changed, spare the SPI bus
        self.last = raw
        data = b"".join(raw[y * pitch:y * pitch + row].ljust(self.stride, b"\0") for y in range(self.size[1]))
        self.fb.seek(0)
        self.fb.write(data)

taps = threading.Event()
steps = []                                                 # next/previous from the web page

def touch_loop():
    """A press on the touch panel means next coin."""
    for d in glob.glob("/sys/class/input/event*"):
        try:
            if "ADS7846" not in read(d + "/device/name"):
                continue
            event = struct.Struct("llHHi")
            with open("/dev/input/" + os.path.basename(d), "rb", buffering=0) as f:
                while True:
                    _, _, kind, code, value = event.unpack(f.read(event.size))
                    if (kind, code, value) == (1, 330, 1):   # BTN_TOUCH pressed
                        taps.set()
        except OSError as e:
            print("touch not available:", e, file=sys.stderr)

def main():
    global screen, W, H
    load_config()
    os.makedirs(LOGOS, exist_ok=True)
    threading.Thread(target=price_loop, daemon=True).start()
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", PORT), Web).serve_forever, daemon=True).start()
    windowed = "--window" in sys.argv
    spi = None if windowed else SpiScreen.find()
    if spi:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.init()
    if spi:
        pygame.display.set_mode((1, 1))
        lcd = SpiScreen(spi)
        threading.Thread(target=touch_loop, daemon=True).start()
        try:
            fcntl.ioctl(0, 0x4B3A, 1)      # KDSETMODE graphics: stop the console drawing over us
        except OSError:
            pass                           # not started from the screen's own terminal
    else:
        display = pygame.display.set_mode((W, H) if windowed else (0, 0), 0 if windowed else pygame.FULLSCREEN)
        pygame.mouse.set_visible(windowed)
    screen = pygame.Surface((W, H))
    clock = pygame.time.Clock()
    index, switched, previous, flash, until = 0, time.time(), {}, None, 0
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                return
            if e.type == pygame.MOUSEBUTTONDOWN:          # tap screen = next coin
                index, switched = index + 1, time.time()
        if taps.is_set():
            taps.clear()
            index, switched = index + 1, time.time()
        while steps:
            index, switched = index + steps.pop(0), time.time()
        with lock:
            rotate, dim, pause, flashing = cfg["rotate"], cfg["dim"], cfg["pause"], cfg["flash"]
            coins, view, secs = list(cfg["coins"]), cfg["view"], cfg["seconds"]
            set_theme(cfg["bg"])
            snap, age = dict(prices), time.time() - last_ok
        now = time.time()
        W, H = (320, 480) if rotate in (90, 270) else (480, 320)
        if screen.get_size() != (W, H):
            screen = pygame.Surface((W, H))
        if not pause and now - switched >= secs:
            index, switched = index + 1, now
        c = coins[index % len(coins)]
        price = snap.get(c, {}).get("lastPrice")
        if price and c in previous and price != previous[c]:
            flash, until = (GREEN if price > previous[c] else RED), now + 0.6
        for k, v in snap.items():
            previous[k] = v["lastPrice"]
        if view == "list":
            draw_list(coins, snap)
        else:
            draw_single(c, snap.get(c), flash if flashing and now < until else None)
        if age > 30:                                       # never show stale prices silently
            pygame.draw.rect(screen, RED, (0, H - 22, W, 22))
            text("OFFLINE - prices may be old", 16, WHITE, W // 2, H - 11, "center")
        frame = pygame.transform.rotate(screen, -rotate)
        if dim < 100:
            frame.fill((dim * 255 // 100,) * 3, special_flags=pygame.BLEND_RGB_MULT)
        if spi:
            lcd.show(frame)
        else:
            pygame.transform.smoothscale(frame, display.get_size(), display)
            pygame.display.flip()
        clock.tick(10)

if __name__ == "__main__":
    main()
