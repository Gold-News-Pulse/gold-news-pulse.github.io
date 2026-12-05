"""Bold, high-contrast YouTube thumbnails (1280x720) for the two long videos.

  python thumbs_long.py -> overwrites the *_thumbnail.png files in Documents/GoldNewsPulse-Videos/long_cot
"""
import json

from PIL import Image, ImageDraw, ImageFilter

import reels as R

W, H = 1280, 720
GOLD = (255, 196, 40)
WHITE = (255, 255, 255)
RED = (235, 55, 55)
GREEN = (40, 200, 110)
DATA = R.DATA
OUT = R.OUT.parent / "long_cot"


def money(v):
    return f"${v:,.0f}"


def base(pts, color):
    """Dark radial background with a faint glowing price line behind the text."""
    img = Image.new("RGB", (W, H), (8, 8, 12))
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    for r in range(520, 0, -20):  # warm spotlight on the right
        c = int(70 * (1 - r / 520))
        g.ellipse([900 - r, 330 - r, 900 + r, 330 + r], fill=(c, int(c * 0.7), 0))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(60)), 0.9)
    lo, hi = min(pts), max(pts)
    xy = [(i / (len(pts) - 1) * W, 640 - (p - lo) / (hi - lo) * 420) for i, p in enumerate(pts)]
    line = Image.new("RGB", (W, H), (0, 0, 0))
    ImageDraw.Draw(line).line(xy, fill=color, width=14)
    img = Image.composite(Image.new("RGB", (W, H), color), img,
                          line.convert("L").filter(ImageFilter.GaussianBlur(10)).point(lambda v: v * 0.35))
    ImageDraw.Draw(img).line(xy, fill=tuple(int(c * 0.55) for c in color), width=4)
    return img


def outlined(d, xy, text, f, fill, stroke=10):
    d.text(xy, text, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))


def arrow(d, x, y, up, color, s=1.0):
    if up:
        pts = [(x, y + 120 * s), (x + 70 * s, y), (x + 140 * s, y + 120 * s), (x + 100 * s, y + 120 * s),
               (x + 100 * s, y + 230 * s), (x + 40 * s, y + 230 * s), (x + 40 * s, y + 120 * s)]
    else:
        pts = [(x, y + 110 * s), (x + 70 * s, y + 230 * s), (x + 140 * s, y + 110 * s), (x + 100 * s, y + 110 * s),
               (x + 100 * s, y), (x + 40 * s, y), (x + 40 * s, y + 110 * s)]
    d.polygon(pts, fill=color, outline=(0, 0, 0), width=6)


def badge(d, x, y, text, bg, fg=WHITE, size=44):
    f = R.font(size)
    w = f.getlength(text)
    d.rounded_rectangle([x, y, x + w + 44, y + size + 30], 14, fill=bg, outline=(0, 0, 0), width=4)
    d.text((x + 22, y + 10), text, font=f, fill=fg)


def thumb_cot():
    rows = json.loads((DATA / "cot.json").read_text(encoding="utf-8"))["rows"]
    S = json.loads((DATA / "cot_summary.json").read_text(encoding="utf-8"))["latest"]
    img = base([r["gold"] for r in rows if r.get("gold")], GOLD)
    d = ImageDraw.Draw(img)
    badge(d, 50, 40, "COT REPORT", RED)
    outlined(d, (50, 150), "WHO REALLY", R.font(100), WHITE)
    outlined(d, (50, 270), "MOVES", R.font(150), GOLD, 12)
    outlined(d, (50, 420), "GOLD?", R.font(150), GOLD, 12)
    badge(d, 50, 615, "19 YEARS TESTED", (20, 20, 24), GOLD, 40)
    # hedge fund long vs short bars
    x0, y0 = 880, 400
    long_, short = S["mm_long"], S["mm_short"]
    for i, (lab, v, c) in enumerate([("LONG", long_, GREEN), ("SHORT", short, RED)]):
        h = 230 * v / long_
        d.rectangle([x0 + i * 170, y0 + 200 - h, x0 + i * 170 + 130, y0 + 200], fill=c, outline=(0, 0, 0), width=5)
        f = R.font(40)
        outlined(d, (x0 + i * 170 + 65 - f.getlength(lab) / 2, y0 + 210), lab, f, WHITE, 5)
    arrow(d, 1110, 345, False, RED, 0.5)
    outlined(d, (1035, 470), f"{S['mm_net_change']:+,}", R.font(40), RED, 6)
    outlined(d, (880, 300), "HEDGE FUNDS", R.font(46), WHITE, 7)
    return img


def thumb_2027():
    O = json.loads((DATA / "outlook.json").read_text(encoding="utf-8"))
    sc = {s["name"]: s["price"] for s in O["scenarios"]}
    rows = json.loads((DATA / "cot.json").read_text(encoding="utf-8"))["rows"]
    img = base([r["gold"] for r in rows if r.get("gold")], GOLD)
    d = ImageDraw.Draw(img)
    badge(d, 50, 40, "7 BANKS REVEAL", RED)
    outlined(d, (50, 120), "GOLD", R.font(190), WHITE, 12)
    outlined(d, (50, 330), "2027", R.font(230), GOLD, 14)
    # bull / bear boxes
    for i, (lab, v, c, up) in enumerate([("BOOM", sc["Bull"], GREEN, True), ("CRASH", sc["Bear"], RED, False)]):
        y = 90 + i * 310
        d.rounded_rectangle([700, y, 1230, y + 270], 28, fill=c, outline=(0, 0, 0), width=8)
        arrow(d, 730, y + 25, up, WHITE, 0.95)
        outlined(d, (900, y + 30), lab, R.font(70), WHITE, 6)
        outlined(d, (900, y + 125), money(v) + "?", R.font(92), WHITE, 7)
    return img


def main():
    for stem, fn in [("cot_report_gold", thumb_cot), ("gold_2027_outlook", thumb_2027)]:
        p = next(OUT.glob(f"{stem}_*_thumbnail.png"))
        fn().save(p)
        print(p)


if __name__ == "__main__":
    main()
