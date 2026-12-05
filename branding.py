"""Channel branding: profile picture (800x800) and banner (2560x1440, text inside the 1546x423 safe area)."""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path.home() / "Documents" / "GoldNewsPulse-Videos" / "branding"
FD = "C:/Windows/Fonts/"
GOLD, GOLD2, DARK = (232, 185, 68), (255, 220, 120), (16, 16, 20)


def font(size, bold=True):
    return ImageFont.truetype(FD + ("segoeuib.ttf" if bold else "segoeui.ttf"), size)


def pulse_points(x0, x1, ymid, amp):
    # flat, small blip, big spike up, dip, flat: a heartbeat line
    shape = [(0, 0), (0.30, 0), (0.36, -0.15), (0.42, 0), (0.48, 0), (0.54, -1.0), (0.60, 0.75), (0.66, 0), (0.72, -0.2),
             (0.78, 0), (1.0, 0)]
    return [(x0 + (x1 - x0) * a, ymid + amp * b) for a, b in shape]


def avatar():
    S = 1600  # draw at 2x, then downscale for smooth edges
    img = Image.new("RGB", (S, S), DARK)
    d = ImageDraw.Draw(img)
    for r in range(S // 2, 0, -4):  # soft radial glow
        a = (1 - r / (S / 2)) ** 2
        d.ellipse([S / 2 - r, S / 2 - r, S / 2 + r, S / 2 + r], fill=tuple(int(DARK[i] + (60, 45, 14)[i] * a) for i in range(3)))
    d.ellipse([140, 140, S - 140, S - 140], outline=GOLD, width=56)
    d.ellipse([230, 230, S - 230, S - 230], outline=(120, 92, 30), width=10)
    glow = Image.new("RGB", (S, S), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    pts = pulse_points(250, S - 250, S / 2 + 40, 430)
    g.line(pts, fill=GOLD2, width=90, joint="curve")
    img = Image.composite(img, img, Image.new("L", (S, S), 255))
    img.paste(Image.blend(img, glow.filter(ImageFilter.GaussianBlur(40)), 0.35), (0, 0))
    d = ImageDraw.Draw(img)
    d.line(pts, fill=GOLD, width=70, joint="curve")
    d.ellipse([pts[5][0] - 50, pts[5][1] - 50, pts[5][0] + 50, pts[5][1] + 50], fill=GOLD2)
    img.resize((800, 800), Image.LANCZOS).save(OUT / "profile_picture.png")


def banner():
    W, H = 2560, 1440
    img = Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(img)
    for y in range(H):
        a = abs(y - H / 2) / (H / 2)
        d.line([(0, y), (W, y)], fill=tuple(int((34, 28, 16)[i] * (1 - a) + DARK[i] * a) for i in range(3)))
    random.seed(7)  # faint candles across the whole banner
    price = 0.0
    for i in range(110):
        x = 20 + i * 23.5
        o = price
        price += random.gauss(0.15, 1.0)
        c = price
        hi, lo = max(o, c) + abs(random.gauss(0, 0.6)), min(o, c) - abs(random.gauss(0, 0.6))
        k = lambda v: H / 2 + 230 - v * 18
        col = (34, 66, 50) if c >= o else (78, 40, 36)
        d.line([(x + 6, k(hi)), (x + 6, k(lo))], fill=col, width=3)
        d.rectangle([x, k(max(o, c)), x + 12, k(min(o, c)) + 2], fill=col)
    # safe area 1546x423 centred
    sx0, sy0 = (W - 1546) / 2, (H - 423) / 2
    panel = Image.new("L", (W, H), 0)
    ImageDraw.Draw(panel).rounded_rectangle([sx0 - 30, sy0 - 10, sx0 + 1576, sy0 + 433], 60, fill=200)
    img.paste(Image.new("RGB", (W, H), DARK), (0, 0), panel.filter(ImageFilter.GaussianBlur(30)))
    d = ImageDraw.Draw(img)
    av = Image.open(OUT / "profile_picture.png").resize((300, 300), Image.LANCZOS)
    mask = Image.new("L", (300, 300), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 299, 299], fill=255)
    img.paste(av, (int(sx0 + 20), int(sy0 + 62)), mask)
    d.text((sx0 + 370, sy0 + 78), "GOLD NEWS PULSE", font=font(108), fill=GOLD)
    d.text((sx0 + 374, sy0 + 225), "How US news moves the gold price", font=font(60, False), fill=(245, 245, 245))
    d.text((sx0 + 376, sy0 + 315), "NFP · CPI · Fed · Daily gold data", font=font(46), fill=(170, 170, 178))
    img.save(OUT / "banner.png")
    preview = img.copy()  # how it looks on desktop/TV with the safe area marked
    ImageDraw.Draw(preview).rectangle([sx0, sy0, sx0 + 1546, sy0 + 423], outline=(255, 0, 0), width=4)
    preview.resize((1280, 720)).save(OUT / "banner_safe_area_preview.png")


OUT.mkdir(parents=True, exist_ok=True)
avatar()
banner()
print(OUT)
