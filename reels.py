"""Makes vertical storytelling reels (YouTube Shorts) from the website's data.

  python reels.py                 -> output/reels/*.mp4 (+ upload notes)
  python reels.py --no-voice      -> captions only, no narration
  python reels.py today movers    -> only some reels

Each reel is 1080x1920, 30 fps, under 60 s. Narration uses the Windows built-in voice.
"""
import json
import re
import subprocess
import sys
import tempfile
import wave
from datetime import datetime, timedelta, timezone
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

import config

DATA = config.SITE_DIR / "data"
OUT = Path.home() / "Documents" / "GoldNewsPulse-Videos" / "reels"
W, H, FPS = 1080, 1920, 30
SITE = config.SITE_URL or "gold-news-pulse.github.io"
SITE = SITE.replace("https://", "").replace("http://", "")

BG1, BG2 = (14, 14, 18), (34, 28, 16)
GOLD, UP, DOWN = (232, 185, 68), (76, 200, 130), (235, 90, 80)
WHITE, GREY, DIM = (245, 245, 245), (170, 170, 178), (70, 70, 80)

FD = "C:/Windows/Fonts/"


def font(size, bold=True):
    return ImageFont.truetype(FD + ("segoeuib.ttf" if bold else "segoeui.ttf"), size)


F = {k: font(s, b) for k, s, b in [("huge", 190, True), ("big", 120, True), ("h1", 84, True), ("h2", 62, True),
                                    ("body", 50, False), ("bodyb", 50, True), ("small", 38, False), ("cap", 54, True)]}


# ---------- helpers ----------
def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def fade(t, start, dur=0.4):
    return ease((t - start) / dur)


def mix(c, a):  # colour faded towards background
    return tuple(int(BG1[i] + (c[i] - BG1[i]) * a) for i in range(3))


def wrap(text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if f.getlength(test) <= width:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def center(d, y, text, f, color, a=1.0, width=940, gap=1.18):
    for line in wrap(text, f, width):
        d.text(((W - f.getlength(line)) / 2, y), line, font=f, fill=mix(color, a))
        y += int(f.size * gap)
    return y


def money(v):
    return f"${v:,.0f}"


def pct(v, sign=True):
    return f"{v:+.1f}%" if sign else f"{abs(v):.1f}%"


def say_pct(v):
    return f"{abs(v):.1f} percent"


def nice_date(s):
    return datetime.strptime(s[:10], "%Y-%m-%d").strftime("%-d %B" if sys.platform != "win32" else "%#d %B")


def base_image():
    img = Image.new("RGB", (W, H), BG1)
    d = ImageDraw.Draw(img)
    for y in range(H):
        a = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(BG1[i] + (BG2[i] - BG1[i]) * a) for i in range(3)))
    return img


BASE = None


# ---------- narration ----------
def tts(text, path, voice):
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SelectVoice('{voice}'); $s.Rate = 1; $s.SetOutputToWaveFile('{path}'); "
          "$s.Speak([Console]::In.ReadToEnd()); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], input=text, text=True, check=True, capture_output=True)
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def join_wavs(parts, durations, out):
    with wave.open(str(parts[0])) as w0:
        params = w0.getparams()
    with wave.open(str(out), "wb") as o:
        o.setparams(params)
        for p, dur in zip(parts, durations):
            with wave.open(str(p)) as w:
                frames = w.readframes(w.getnframes())
            o.writeframes(frames)
            pad = int(dur * params.framerate) - len(frames) // (params.sampwidth * params.nchannels)
            if pad > 0:
                o.writeframes(b"\x00" * pad * params.sampwidth * params.nchannels)


# ---------- common layers ----------
def chrome(d, T, total, brand):
    d.rectangle([0, 0, W, 12], fill=DIM)
    d.rectangle([0, 0, int(W * T / total), 12], fill=GOLD)
    d.text((60, 60), "GOLD NEWS PULSE", font=F["small"], fill=GOLD)
    tw = F["small"].getlength(brand)
    d.text((W - 60 - tw, 60), brand, font=F["small"], fill=GREY)


def caption_box(d, sentence):
    lines = wrap(sentence, F["cap"], W - 180)
    y = CAP_Y - (len(lines) - 1) * 34
    box_h = len(lines) * 66 + 40
    d.rounded_rectangle([60, y - 22, W - 60, y - 22 + box_h], 26, fill=(0, 0, 0))
    for line in lines:
        d.text(((W - F["cap"].getlength(line)) / 2, y), line, font=F["cap"], fill=WHITE)
        y += 66


# ---------- scene drawings ----------
def bars(d, items, t, y0, start=0.3, step=0.25, maxv=None, h=70, gap=34, label_w=380, color=None, fmt=None):
    maxv = maxv or max(abs(v) for _, v in items) or 1
    for i, (name, v) in enumerate(items):
        a = fade(t, start + i * step, 0.6)
        y = y0 + i * (h + gap)
        d.text((60, y + 8), name, font=F["body"], fill=mix(WHITE, a))
        full = (W - 60 - label_w - 60 - 170) * abs(v) / maxv
        c = color or (UP if v >= 0 else DOWN)
        x0 = 60 + label_w
        if full * a > 2:
            d.rounded_rectangle([x0, y, x0 + full * a, y + h], 14, fill=mix(c, a))
        val = fmt(v) if fmt else f"{v:+.0f}"
        d.text((x0 + full * a + 18, y + 8), val, font=F["bodyb"], fill=mix(c, a))


def line_chart(d, pts, frac, box, color=GOLD, marks=(), fmt=None):
    x0, y0, x1, y1 = box
    vals = [p[1] for p in pts]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad
    n = len(pts)

    def xy(i, v):
        return x0 + (x1 - x0) * i / (n - 1), y1 - (y1 - y0) * (v - lo) / (hi - lo)

    for k in range(4):
        gy = y0 + (y1 - y0) * k / 3
        d.line([(x0, gy), (x1, gy)], fill=(45, 45, 52), width=2)
        gv = hi - (hi - lo) * k / 3
        d.text((x0, gy - 44), (fmt or money)(gv), font=F["small"], fill=GREY)
    m = max(2, int(n * frac))
    xy_pts = [xy(i, pts[i][1]) for i in range(m)]
    d.line(xy_pts, fill=color, width=9, joint="curve")
    hx, hy = xy_pts[-1]
    d.ellipse([hx - 16, hy - 16, hx + 16, hy + 16], fill=color)
    for i, label, c, a in marks:
        if i < m and a > 0:
            mx, my = xy(i, pts[i][1])
            d.ellipse([mx - 20, my - 20, mx + 20, my + 20], outline=mix(c, a), width=7)
            tw = F["bodyb"].getlength(label)
            lx = min(max(mx - tw / 2, 40), W - 40 - tw)
            ly = my - 100 if my > y0 + 120 else my + 40
            d.rounded_rectangle([lx - 14, ly - 4, lx + tw + 14, ly + 64], 14, fill=(10, 10, 12))
            d.text((lx, ly), label, font=F["bodyb"], fill=mix(c, a))
    return xy


def gauge(d, score, t, y):
    a = ease(t / 1.6)
    x0, x1 = 100, W - 100
    seg = (x1 - x0) / 5
    cols = [DOWN, (220, 140, 90), GREY, (150, 200, 120), UP]
    for i, c in enumerate(cols):
        d.rounded_rectangle([x0 + i * seg + 4, y, x0 + (i + 1) * seg - 4, y + 50], 12, fill=mix(c, 0.75))
    v = score * a
    mx = x0 + (x1 - x0) * (v + 100) / 200
    d.polygon([(mx - 30, y - 50), (mx + 30, y - 50), (mx, y - 6)], fill=WHITE)
    d.text((x0, y + 70), "Bearish", font=F["small"], fill=DOWN)
    tw = F["small"].getlength("Bullish")
    d.text((x1 - tw, y + 70), "Bullish", font=F["small"], fill=UP)
    return v


# ---------- data ----------
def rows(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["rows"]


def load():
    m = rows("market")[0]
    built = json.loads((DATA / "build.json").read_text())["updated"]
    now = datetime.strptime(built, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    news = [r for r in rows("news") if r.get("relevant")]
    recent = [r for r in news if datetime.strptime(r["published"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
              >= now - timedelta(hours=24)]
    return dict(m=m, parts=rows("sentiment_parts"), stats=rows("event_stats"), week=rows("this_week"),
                gold=rows("gold_prices"), rel=rows("releases"), recent=recent, now=now)


SIGNAL = {"trend": "Trend", "momentum": "Momentum", "dollar": "US dollar", "yields": "US rates", "data": "US data"}
SIGNAL_SAY = {"trend": "the long-term trend", "momentum": "recent momentum", "dollar": "the US dollar",
              "yields": "US interest rates", "data": "recent US data"}


def short(name):
    for a, b in [(" (annualized)", ""), (" (annualised)", ""), ("Unemployment Rate", "Unemployment"), (" m/m", ""), (" q/q", ""), (" y/y", ""), ("Initial Jobless Claims", "Jobless Claims"),
                 ("Non-Farm Payrolls", "Payrolls (NFP)"), ("Rate Decision", "rate decision")]:
        name = name.replace(a, b)
    return name.strip()


def sentence_case(x):
    return x[:1].upper() + x[1:]


def listing(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def mood(score):
    return ("strongly bearish" if score <= -60 else "bearish" if score <= -20 else "mixed" if score < 20
            else "bullish" if score < 60 else "strongly bullish")


# ---------- reels ----------
def reel_today(D):
    m, parts = D["m"], D["parts"]
    bull = sum(r["direction"] == "bullish" for r in D["recent"])
    bear = sum(r["direction"] == "bearish" for r in D["recent"])
    neg = [SIGNAL_SAY[p["key"]] for p in parts if p["points"] < 0]
    pos = [SIGNAL_SAY[p["key"]] for p in parts if p["points"] > 0]
    last = max(D["rel"], key=lambda r: r["release_date"])
    same_day = [r for r in D["rel"] if r["release_date"] == last["release_date"]]
    last = max(same_day, key=lambda r: abs(r["gold_1d"] or 0))
    score = m["score"]
    ytd = m["change_ytd"]
    turning = (bull > bear and score < 0) or (bear > bull and score > 0)

    def s1(d, t, dur):
        center(d, 300, "Gold today", F["h2"], GOLD, fade(t, 0))
        shown = m["price"] * (1 - 0.15 * (1 - ease(t / 1.5)) * (1 if ytd < 0 else -1))
        center(d, 520, money(shown), F["huge"], WHITE, fade(t, 0.1))
        center(d, 780, f"{pct(ytd)} this year", F["h1"], UP if ytd >= 0 else DOWN, fade(t, 0.8))
        center(d, 920, f"{pct(m['change_1y'])} in 12 months", F["h2"], GREY, fade(t, 1.3))

    def s2(d, t, dur):
        center(d, 300, "Our market score", F["h2"], GOLD, fade(t, 0))
        v = gauge(d, score, t, 720)
        center(d, 460, f"{v:+.0f}", F["big"], WHITE, fade(t, 0.1))
        center(d, 920, m["label"], F["h1"], DOWN if score < 0 else UP if score > 0 else GREY, fade(t, 1.4))

    def s3(d, t, dur):
        center(d, 300, "What's behind the score", F["h2"], GOLD, fade(t, 0))
        bars(d, [(SIGNAL.get(p["key"], p["key"]), p["points"]) for p in parts], t, 520, label_w=330)

    def s4(d, t, dur):
        center(d, 300, "Headlines in the last 24 h", F["h2"], GOLD, fade(t, 0))
        for i, (label, n, c) in enumerate([("Bullish", bull, UP), ("Bearish", bear, DOWN)]):
            a = fade(t, 0.3 + i * 0.5)
            cx = W / 4 + i * W / 2
            num = str(int(round(n * ease((t - 0.3 - i * 0.5) / 1.2))))
            d.text((cx - F["huge"].getlength(num) / 2, 520), num, font=F["huge"], fill=mix(c, a))
            d.text((cx - F["h2"].getlength(label) / 2, 760), label, font=F["h2"], fill=mix(c, a))
        if turning:
            center(d, 940, "News vs market: they disagree", F["bodyb"], WHITE, fade(t, 1.6))

    def s5(d, t, dur):
        center(d, 300, "Latest big US news", F["h2"], GOLD, fade(t, 0))
        center(d, 460, short(last["name"]), F["h1"], WHITE, fade(t, 0.2))
        center(d, 600, nice_date(last["release_date"]), F["body"], GREY, fade(t, 0.5))
        g = last["gold_1d"] or 0
        center(d, 760, f"Gold {pct(g)}", F["big"], UP if g >= 0 else DOWN, fade(t, 1.0))
        center(d, 920, "that day", F["h2"], GREY, fade(t, 1.0))

    def cta(d, t, dur):
        center(d, 420, "Updated every 3 hours", F["h1"], GOLD, fade(t, 0))
        center(d, 620, SITE, F["bodyb"], WHITE, fade(t, 0.4))
        center(d, 820, "Follow for the daily gold pulse", F["h2"], WHITE, fade(t, 0.8))
        center(d, 1000, "Not financial advice", F["small"], GREY, fade(t, 1.0))

    turn_line = (f"But the news is turning. In the last 24 hours we counted {bull} headlines bullish for gold, and only {bear} bearish."
                 if turning else f"In the last 24 hours we counted {bull} headlines bullish for gold, and {bear} bearish.")
    sig = (f"{sentence_case(listing(neg))} are all pulling gold down." if neg and not pos else
           f"{sentence_case(listing(neg))} pull gold down, while {listing(pos)} push it up." if neg else
           f"{sentence_case(listing(pos))} are all pushing gold up.")
    return "today", "Gold today", [
        (f"Gold is at {money(m['price'])} an ounce, {'down' if ytd < 0 else 'up'} {say_pct(ytd)} this year. So what is moving it?", s1),
        (f"Our market score reads {"minus " if score < 0 else "plus " if score > 0 else ""}{abs(score):.0f}, on a scale of minus 100 to plus 100. That is {mood(score)}.", s2),
        (sig, s3),
        (turn_line, s4),
        (f"The latest big US release was {short(last['name'])}, on {nice_date(last['release_date'])}. "
         f"Gold {'rose' if (last['gold_1d'] or 0) >= 0 else 'fell'} {say_pct(last['gold_1d'] or 0)} that day.", s5),
        ("Prices and headlines update every three hours on our site. Follow for the daily gold pulse. This is not financial advice.", cta),
    ]


def reel_movers(D):
    st = sorted(D["stats"], key=lambda r: -r["avg_abs_move"])
    top = st[:7]
    sure = max((r for r in st if (r["beat_n"] or 0) >= 8 and r["beat_p_down"] is not None), key=lambda r: r["beat_p_down"])
    big = max((r for r in D["rel"] if r["gold_1d"] is not None), key=lambda r: abs(r["gold_1d"]))

    def s1(d, t, dur):
        center(d, 520, "Which US news moves gold", F["h1"], WHITE, fade(t, 0))
        center(d, 760, "the most?", F["big"], GOLD, fade(t, 0.6))
        center(d, 960, "5 years of data", F["h2"], GREY, fade(t, 1.0))

    def s2(d, t, dur):
        center(d, 260, "Average gold move", F["h2"], GOLD, fade(t, 0))
        center(d, 350, "on release day", F["body"], GREY, fade(t, 0))
        bars(d, [(short(r["name"]), r["avg_abs_move"]) for r in top], t, 470,
             label_w=400, color=GOLD, h=64, gap=30, fmt=lambda v: f"{v:.2f}%")

    def s3(d, t, dur):
        center(d, 300, "Most reliable signal", F["h2"], GOLD, fade(t, 0))
        center(d, 440, f"When {short(sure['name'])} is stronger than normal", F["h2"], WHITE, fade(t, 0.3))
        center(d, 700, f"{sure['beat_p_down']:.0f}%", F["huge"], DOWN, fade(t, 0.8))
        center(d, 930, "of the time gold fell", F["h2"], WHITE, fade(t, 1.1))
        center(d, 1040, f"({sure['beat_n']} times in 5 years)", F["small"], GREY, fade(t, 1.3))

    def s4(d, t, dur):
        center(d, 300, "Biggest news-day move", F["h2"], GOLD, fade(t, 0))
        center(d, 460, short(big["name"]), F["h1"], WHITE, fade(t, 0.3))
        center(d, 600, datetime.strptime(big["release_date"], "%Y-%m-%d").strftime("%#d %B %Y"), F["body"], GREY, fade(t, 0.5))
        center(d, 760, f"Gold {pct(big['gold_1d'])}", F["big"], UP if big["gold_1d"] >= 0 else DOWN, fade(t, 0.9))
        center(d, 920, "that day", F["h2"], GREY, fade(t, 0.9))

    def cta(d, t, dur):
        center(d, 420, "See this week's US news", F["h1"], GOLD, fade(t, 0))
        center(d, 620, SITE, F["bodyb"], WHITE, fade(t, 0.4))
        center(d, 820, "Follow for more gold stats", F["h2"], WHITE, fade(t, 0.8))
        center(d, 1000, "Not financial advice", F["small"], GREY, fade(t, 1.0))

    t1, t2, t3 = top[0], top[1], top[2]
    if {t1["event"], t2["event"]} == {"NFP", "UNEMP"}:  # same monthly jobs report
        rank = (f"The monthly jobs report comes first. Payrolls and the unemployment rate move gold about "
                f"{t1['avg_abs_move']:.1f} percent on release day. Then {short(t3['name'])}.")
    else:
        rank = (f"{short(t1['name'])} comes first, moving gold about {t1['avg_abs_move']:.1f} percent on release day. "
                f"Then {short(t2['name'])}, and {short(t3['name'])}.")
    return "movers", "What moves gold", [
        ("Which US news moves gold the most? We checked five years of data.", s1),
        (rank, s2),
        (f"Stronger US data usually lifts the dollar, which is bad for gold. The most reliable case is {short(sure['name'])}. "
         f"When it beat its normal level, gold fell {sure['beat_p_down']:.0f} percent of the time.", s3),
        (f"The biggest move on a news day came when {short(big['name'])} was released, on "
         f"{datetime.strptime(big['release_date'], '%Y-%m-%d').strftime('%#d %B %Y')}. Gold "
         f"{'jumped' if big['gold_1d'] >= 0 else 'dropped'} {say_pct(big['gold_1d'])} that day.", s4),
        ("See this week's US news and what gold usually does on our site. Follow for more. Not financial advice.", cta),
    ]


def reel_year(D):
    g = D["gold"]
    pts = [(r["date"], r["close"]) for r in g]
    n = len(pts)
    pk = max(range(n), key=lambda i: pts[i][1])
    lo = min(range(n), key=lambda i: pts[i][1])
    start, end = pts[0][1], pts[-1][1]
    idx = {p[0]: i for i, p in enumerate(pts)}
    moves = sorted((r for r in D["rel"] if r["last_12m"] and r["gold_1d"] is not None and r["release_date"] in idx),
                   key=lambda r: -abs(r["gold_1d"]))
    seen, top = set(), []
    for r in moves:
        if r["release_date"] not in seen and r["event"] not in seen:
            seen.update([r["release_date"], r["event"]])
            top.append(r)
        if len(top) == 3:
            break
    box = (80, 500, W - 80, 1110)
    fall = (end / pts[pk][1] - 1) * 100
    nd = lambda s: datetime.strptime(s, "%Y-%m-%d").strftime("%#d %B")
    mon = lambda s: datetime.strptime(s, "%Y-%m-%d").strftime("%b %Y")
    state = {}

    def header(d, t, title, sub=None):
        center(d, 230, title, F["h2"], GOLD, 1)
        if sub:
            center(d, 330, sub, F["h1"], WHITE, fade(t, 0.1))

    def s1(d, t, dur):
        center(d, 480, "Gold's last 12 months", F["h1"], WHITE, fade(t, 0))
        center(d, 640, "in 30 seconds", F["big"], GOLD, fade(t, 0.5))
        center(d, 900, f"Start: {money(start)}  ({mon(pts[0][0])})", F["h2"], GREY, fade(t, 1.0))

    def s2(d, t, dur):
        frac = ((pk + 1) / n) * ease(t / (dur * 0.8))
        i = max(1, int(n * frac) - 1)
        header(d, t, "Gold, $ per ounce", money(pts[i][1]))
        line_chart(d, pts, frac, box, marks=[(pk, f"High {money(pts[pk][1])}", UP, fade(t, dur * 0.8))])

    def s3(d, t, dur):
        f0 = (pk + 1) / n
        frac = f0 + (1 - f0) * ease(t / (dur * 0.8))
        i = max(1, int(n * frac) - 1)
        header(d, t, "Gold, $ per ounce", money(pts[i][1]))
        line_chart(d, pts, frac, box, marks=[(pk, f"High {money(pts[pk][1])}", UP, 1),
                                             (n - 1, f"Now {money(end)}", DOWN if end < pts[pk][1] else UP, fade(t, dur * 0.8))])

    def s4(d, t, dur):
        header(d, t, "Biggest US news days")
        step = dur * 0.8 / max(1, len(top))
        marks = [(idx[r["release_date"]], str(k + 1), UP if r["gold_1d"] >= 0 else DOWN, fade(t, 0.3 + k * step))
                 for k, r in enumerate(top)]
        line_chart(d, pts, 1, box, color=mix(GOLD, 0.45), marks=marks)
        for k, r in enumerate(top):
            a = fade(t, 0.3 + k * step)
            c = UP if r["gold_1d"] >= 0 else DOWN
            y = 1170 + k * 66
            d.text((90, y), f"{k + 1}", font=F["bodyb"], fill=mix(c, a))
            d.text((150, y), f"{short(r['name'])}, {nd(r['release_date'])}", font=F["body"], fill=mix(WHITE, a))
            v = pct(r["gold_1d"])
            d.text((W - 90 - F["bodyb"].getlength(v), y), v, font=F["bodyb"], fill=mix(c, a))

    def cta(d, t, dur):
        center(d, 420, f"{pct((end / start - 1) * 100)} in 12 months", F["h1"], UP if end >= start else DOWN, fade(t, 0))
        center(d, 620, SITE, F["bodyb"], WHITE, fade(t, 0.4))
        center(d, 820, "Follow for the daily gold pulse", F["h2"], WHITE, fade(t, 0.8))
        center(d, 1000, "Not financial advice", F["small"], GREY, fade(t, 1.0))

    news_line = " ".join(
        f"{lead} {short(r['name'])} on {nd(r['release_date'])}: gold {'up' if r['gold_1d'] >= 0 else 'down'} {abs(r['gold_1d']):.1f} percent."
        for lead, r in zip(["The biggest US news day was", "Then", "And"], top))
    return "year", "Gold's year", [
        (f"Here is gold's last twelve months in thirty seconds. It started at {money(start)} an ounce.", s1),
        (f"It climbed to a high of {money(pts[pk][1])} on {nd(pts[pk][0])}.", s2),
        (f"Since then it has {'fallen' if fall < 0 else 'risen'} {say_pct(fall)}, to {money(end)}.", s3),
        (news_line, s4),
        (f"That is {say_pct((end / start - 1) * 100)} {'down' if end < start else 'up'} over the year. "
         "Follow for the daily gold pulse. Not financial advice.", cta),
    ]


REELS = {"today": reel_today, "movers": reel_movers, "year": reel_year}


def set_canvas(w, h, cap_y):
    """Switch between vertical reels and 16:9 long videos."""
    global W, H, CAP_Y, BASE
    W, H, CAP_Y, BASE = w, h, cap_y, None


CAP_Y = 1530


SHOW = {"gold news pulse dot github dot io": SITE}  # spoken form -> how captions show it


def sentence_spans(text, speech):  # [(start, end, sentence)] spread over the spoken length
    for said, shown in SHOW.items():
        text = text.replace(said, shown)
    sentences = [x for x in re.split(r"(?<=[.?!])\s+(?=[A-Z0-9$\"])", text) if x.strip()]
    total, acc, out = sum(len(x) for x in sentences), 0.0, []
    for x in sentences:
        span = speech * len(x) / total
        out.append((acc, acc + span, x))
        acc += span
    return out


def render_video(scenes, out, brand, voice, burn=True, settle=None, cover_at=2.2, sound=False):
    """scenes: [(narration, draw(d, t, dur))]. Writes out.mp4 + .png cover. Returns [(start, dur, speech, text)]."""
    global BASE
    BASE = BASE or base_image()
    tmp = Path(tempfile.mkdtemp())
    durs, speech, wavs = [], [], []
    for i, scene in enumerate(scenes):
        text = scene[0]
        if voice:
            p = tmp / f"s{i}.wav"
            sp = tts(text, p, voice)
            wavs.append(p)
        else:
            sp = len(text) / 15
        speech.append(sp)
        durs.append(max(3.0, sp + 0.7))
    total = sum(durs)
    out.parent.mkdir(parents=True, exist_ok=True)
    silent = tmp / "video.mp4"
    writer = imageio_ffmpeg.write_frames(str(silent), (W, H), fps=FPS, codec="libx264", pix_fmt_out="yuv420p", quality=None,
                                         output_params=["-crf", "18", "-preset", "medium"], macro_block_size=8,
                                         ffmpeg_log_level="error")
    writer.send(None)
    T, cover, timing = 0.0, None, []
    for si, (scene, dur, sp) in enumerate(zip(scenes, durs, speech)):
        text, draw = scene[0], scene[1]
        st = scene[2] if len(scene) > 2 else settle
        spans = sentence_spans(text, sp)
        timing.append((T, dur, sp, text))
        last, last_key = None, None
        for f in range(int(round(dur * FPS))):
            t = f / FPS
            fading = t > dur - 0.25 and si < len(scenes) - 1
            cap = next((x for a0, a1, x in spans if t < a1), spans[-1][2]) if burn else None
            key = (cap, int((T + t) * 4)) if st is not None and t > st and not fading else None
            if key is not None and key == last_key:  # static frame: reuse (progress bar moves 4x a second)
                writer.send(last)
                continue
            img = BASE.copy()
            d = ImageDraw.Draw(img)
            chrome(d, T + t, total, brand)
            draw(d, t, dur)
            if burn:
                caption_box(d, cap)
            if fading:  # quick fade between scenes
                img = Image.blend(img, BASE, (t - (dur - 0.25)) / 0.25 * 0.8)
            if si == 0 and cover is None and t >= cover_at:
                cover = img.copy()
            last, last_key = img.tobytes(), key
            writer.send(last)
        T += dur
        if si % 10 == 9:
            print(f"    scene {si + 1}/{len(scenes)}  {T / 60:.1f} min", flush=True)
    writer.close()
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    if voice and sound:  # narration on top of the synthesised suspense bed and effects
        import sfx
        audio = tmp / "voice.wav"
        join_wavs(wavs, durs, audio)
        starts = [x[0] for x in timing]
        fx = sfx.build(starts, durs, [s[3] if len(s) > 3 else None for s in scenes], tmp / "fx.wav")
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-i", str(fx), "-filter_complex",
                        "[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.6,asplit=2[v][vk];"
                        "[2:a]aformat=channel_layouts=stereo,volume=0.55[f];"
                        "[f][vk]sidechaincompress=threshold=0.05:ratio=6:attack=20:release=400[d];"
                        "[v][d]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-ar", "44100", "-b:a", "192k",
                        "-shortest", str(out)], check=True)
    elif voice:
        audio = tmp / "voice.wav"
        join_wavs(wavs, durs, audio)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-c:v", "copy", "-c:a", "aac",
                        "-ar", "44100", "-ac", "2", "-b:a", "160k", "-shortest", str(out)], check=True)
    else:
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(silent), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                        "-c:v", "copy", "-c:a", "aac", "-shortest", str(out)], check=True)
    (cover or BASE).save(out.with_suffix(".png"))
    write_srt(timing, out.with_suffix(".srt"))
    print(f"  {out.name}  {total / 60:.1f} min")
    return timing


def stamp(sec, srt=True):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s_, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s_:02d},{ms:03d}" if srt else (f"{h}:{m:02d}:{s_:02d}" if h else f"{m}:{s_:02d}")


def write_srt(timing, path):
    lines, k = [], 1
    for start, dur, sp, text in timing:
        for a0, a1, x in sentence_spans(text, sp):
            lines += [str(k), f"{stamp(start + a0)} --> {stamp(start + a1)}", x, ""]
            k += 1
    path.write_text("\n".join(lines), encoding="utf-8")


def render(key, D, voice):
    name, brand, scenes = REELS[key](D)
    out = OUT / f"gold_{name}_{D['now']:%Y-%m-%d}.mp4"
    render_video(scenes, out, brand, voice)
    return out, brand, [s[0] for s in scenes]


TAGS = "#gold #xauusd #goldprice #forex #trading #shorts"


def notes(made):
    lines = ["YouTube upload notes", "=" * 20, ""]
    titles = {"today": "Gold today: what's moving the price? 🟡", "movers": "Which US news moves gold the most? 📊",
              "year": "Gold's last 12 months in 30 seconds 📈"}
    for path, brand, script in made:
        key = path.stem.split("_")[1]
        lines += [f"FILE: {path.name}", f"TITLE: {titles[key]} {TAGS.split()[0]} #shorts", "DESCRIPTION:",
                  " ".join(script), "", f"Live data, updated every 3 hours: https://{SITE}",
                  "Data: COMEX gold futures (Yahoo Finance), FRED/ALFRED, ForexFactory, Google News, GDELT.",
                  "For education only, not financial advice.", "", TAGS, "", "-" * 40, ""]
    p = OUT / "UPLOAD_NOTES.txt"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    voice = None if "--no-voice" in sys.argv else ("Microsoft Zira Desktop" if "--zira" in sys.argv else "Microsoft David Desktop")
    D = load()
    made = [render(k, D, voice) for k in (args or REELS)]
    print("Notes:", notes(made))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
