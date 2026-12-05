"""12 storytelling reels on the COT report and the 2027 gold outlook, with suspense sound design.

  python cot.py && python shots.py     (fresh data + website screenshots first)
  python reels_cot.py                  -> Documents/GoldNewsPulse-Videos/reels_cot/*.mp4 (+ .srt, cover .png)
  python reels_cot.py goldman banks    -> only some reels

Every reel ends with the like / share / subscribe card. Scenes are (narration, draw, settle, sound cues).
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

import config
import reels as R
from reels import DOWN, F, GOLD, GREY, UP, WHITE, center, ease, fade, mix, money

OUT = Path.home() / "Documents" / "GoldNewsPulse-Videos" / "reels_cot"
SHOTS = config.OUTPUT_DIR / "shots"
SAY_SITE = "gold news pulse dot github dot io"
RED = (230, 33, 23)


def load():
    g = lambda n: json.loads((R.DATA / f"{n}.json").read_text(encoding="utf-8"))
    return {"s": g("cot_summary"), "o": g("outlook"), "rows": g("cot")["rows"]}


def k(v):
    return f"{int(round(v)):,}"


def say_k(v):
    return f"{int(round(v)):,}".replace(",", ",")


def d_nice(iso):
    return f"{datetime.strptime(iso[:10], '%Y-%m-%d'):%#d %B %Y}"


def W():
    return R.W


# ---------- shared visuals ----------
def big_number(d, t, label, value, color, sub=None, y=460):
    center(d, 300, label, F["h2"], GOLD, fade(t, 0))
    center(d, y, value, F["huge"] if len(value) <= 7 else F["big"], color, fade(t, 0.25))
    if sub:
        center(d, y + 300, sub, F["body"], GREY, fade(t, 0.8))


def cards(d, t, items, y0=420, h=200, step=0.6):
    """items: [(title, line, colour)] stacked cards that slide in one by one."""
    for i, (title, line, c) in enumerate(items):
        a = fade(t, 0.3 + i * step, 0.5)
        if a <= 0:
            continue
        y = y0 + i * (h + 30) + (1 - a) * 60
        d.rounded_rectangle([70, y, W() - 70, y + h], 30, fill=mix((30, 28, 22), a), outline=mix(c, a), width=5)
        d.text((110, y + 28), title, font=F["h2"], fill=mix(c, a))
        for j, ln in enumerate(R.wrap(line, F["small"], W() - 220)[:2]):
            d.text((110, y + 108 + j * 46), ln, font=F["small"], fill=mix(WHITE, a))


def meter(d, t, value, y=760, lo_label="0  bearish", hi_label="100  bullish"):
    x0, x1 = 100, W() - 100
    zones = [(0, 20, DOWN), (20, 40, (210, 140, 90)), (40, 60, GREY), (60, 80, (150, 200, 120)), (80, 100, UP)]
    for a_, b_, c in zones:
        d.rounded_rectangle([x0 + (x1 - x0) * a_ / 100 + 4, y, x0 + (x1 - x0) * b_ / 100 - 4, y + 56], 14, fill=mix(c, 0.8))
    v = value * ease(t / 1.6)
    mx = x0 + (x1 - x0) * v / 100
    d.polygon([(mx - 32, y - 56), (mx + 32, y - 56), (mx, y - 6)], fill=WHITE)
    d.text((x0, y + 76), lo_label, font=F["small"], fill=DOWN)
    d.text((x1 - F["small"].getlength(hi_label), y + 76), hi_label, font=F["small"], fill=UP)
    return v


def range_bar(d, t, lo, hi, now, y=760, fmt=k, color=GOLD):
    x0, x1 = 120, W() - 120
    d.rounded_rectangle([x0, y, x1, y + 40], 20, fill=(55, 52, 45))
    p = (now - lo) / (hi - lo)
    mx = x0 + (x1 - x0) * p * ease(t / 1.4)
    d.rounded_rectangle([x0, y, max(x0 + 40, mx), y + 40], 20, fill=color)
    d.ellipse([mx - 34, y - 14, mx + 34, y + 54], fill=WHITE)
    d.text((x0, y + 70), fmt(lo), font=F["small"], fill=GREY)
    d.text((x1 - F["small"].getlength(fmt(hi)), y + 70), fmt(hi), font=F["small"], fill=GREY)
    lab = fmt(now)
    d.text((min(max(mx - F["bodyb"].getlength(lab) / 2, 60), W() - 60 - F["bodyb"].getlength(lab)), y - 110), lab,
           font=F["bodyb"], fill=mix(WHITE, fade(t, 0.8)))


_shot_cache = {}


def shot(name, width=900):
    if name not in _shot_cache:
        im = Image.open(SHOTS / f"{name}.png").convert("RGB")
        im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 36, fill=255)
        _shot_cache[name] = (im, mask)
    return _shot_cache[name]


def phone(d, t, dur, name, step=None, title=None, y0=330, max_h=1060):
    """A website screenshot in a phone frame; tall shots scroll slowly. Optional step badge and title."""
    im, mask = shot(name)
    a = fade(t, 0.1, 0.5)
    if title:
        center(d, 200 if step else 210, title, F["h2"], GOLD, fade(t, 0))
    h = min(max_h, im.height)
    off = 0 if im.height <= max_h else int((im.height - max_h) * ease(max(0, t - 1.2) / max(1, dur - 2.2)))
    x = (W() - im.width) // 2
    y = int(y0 + (1 - a) * 80)
    crop, cmask = im.crop((0, off, im.width, off + h)), mask.crop((0, 0, im.width, h))
    ImageDraw.Draw(cmask).rounded_rectangle([0, 0, im.width - 1, h - 1], 36, fill=255)
    d.rounded_rectangle([x - 14, y - 14, x + im.width + 14, y + h + 14], 46, fill=(8, 8, 10), outline=mix(GOLD, a), width=4)
    if a > 0.05:
        d._image.paste(crop, (x, y), cmask)
    if step:
        r = 58
        cx, cy = x + 10, y - 6
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD)
        d.text((cx - F["h2"].getlength(step) / 2, cy - 40), step, font=F["h2"], fill=(20, 18, 12))


def url_bar(d, t, y=1360):
    a = fade(t, 0.4)
    w = F["bodyb"].getlength(R.SITE) + 100
    x = (W() - w) / 2
    d.rounded_rectangle([x, y, x + w, y + 90], 45, fill=mix((40, 36, 26), a), outline=mix(GOLD, a), width=3)
    d.text((x + 50, y + 14), R.SITE, font=F["bodyb"], fill=mix(WHITE, a))


def cta(d, t, dur):
    center(d, 270, "Found this useful?", F["h1"], GOLD, fade(t, 0))
    for i, (label, fill, fg) in enumerate([("LIKE", (40, 40, 46), WHITE), ("SHARE", (40, 40, 46), WHITE),
                                           ("SUBSCRIBE", RED, WHITE)]):
        a = fade(t, 0.5 + i * 0.55, 0.35)
        if a <= 0:
            continue
        pop = 1 + 0.12 * max(0, 1 - abs(t - (0.75 + i * 0.55)) * 4)
        bw, bh = (560 if label == "SUBSCRIBE" else 460) * pop, 130 * pop
        y = 470 + i * 190
        x0 = (W() - bw) / 2
        d.rounded_rectangle([x0, y, x0 + bw, y + bh], bh / 2, fill=mix(fill, a), outline=mix(GOLD, a) if label != "SUBSCRIBE" else None, width=4)
        tw = F["h2"].getlength(label)
        tx = x0 + (bw - tw) / 2 + 34
        cy = y + bh / 2
        ic = mix(GOLD if label != "SUBSCRIBE" else WHITE, a)
        ix = tx - 70
        if label == "LIKE":  # thumbs-up style: palm + raised thumb
            d.rounded_rectangle([ix, cy - 8, ix + 40, cy + 30], 6, fill=ic)
            d.polygon([(ix + 8, cy - 8), (ix + 22, cy - 38), (ix + 32, cy - 34), (ix + 28, cy - 8)], fill=ic)
        elif label == "SHARE":  # curved arrow
            d.polygon([(ix, cy + 26), (ix + 8, cy - 4), (ix + 24, cy - 12), (ix + 24, cy - 30), (ix + 46, cy - 2),
                       (ix + 24, cy + 24), (ix + 24, cy + 6), (ix + 10, cy + 10)], fill=ic)
        else:  # play triangle
            d.polygon([(ix + 4, cy - 26), (ix + 4, cy + 26), (ix + 44, cy)], fill=ic)
        d.text((tx, y + (bh - 80) / 2), label, font=F["h2"], fill=mix(fg, a))
    if t > 2.3:  # bell rings
        a = fade(t, 2.3)
        cx, cy = W() / 2, 1100
        sw = 10 * __import__("math").sin(t * 25) * max(0, 1 - (t - 2.3))
        d.pieslice([cx - 70 + sw, cy - 70, cx + 70 + sw, cy + 70], 180, 360, fill=mix(GOLD, a))
        d.rectangle([cx - 70 + sw, cy, cx + 70 + sw, cy + 40], fill=mix(GOLD, a))
        d.ellipse([cx - 20 + sw, cy + 40, cx + 20 + sw, cy + 80], fill=mix(GOLD, a))
        center(d, 1200, "Turn on notifications", F["small"], GREY, a)
    url_bar(d, t, 1320)


def cta_scene(topic="the live COT data and bank forecasts"):
    return (f"If this helped you, like, share and subscribe to Gold News Pulse. "
            f"See {topic} free at {SAY_SITE}.", cta, None, {"chime", "quiet"})


# ---------- the reels ----------
def r_cot_explained(D):
    L = D["s"]["latest"]

    def s1(d, t, dur):
        center(d, 330, "Every Friday", F["h2"], GREY, fade(t, 0))
        center(d, 520, "The COT report", F["h1"], GOLD, fade(t, 0.3))
        center(d, 660, "Commitments of Traders", F["bodyb"], WHITE, fade(t, 0.7))
        center(d, 760, "CFTC · US government data", F["body"], GREY, fade(t, 1.1))

    def s2(d, t, dur):
        center(d, 280, "Who is in it?", F["h2"], GOLD, fade(t, 0))
        cards(d, t, [("Managed money", "Hedge funds and trend followers. They chase the trend.", GOLD),
                     ("Commercials", "Miners, refiners and banks. They hedge real gold.", GREY),
                     ("Small traders", "Everyone too small to report on their own.", (150, 150, 170))])

    def s3(d, t, dur):
        center(d, 280, "Hedge funds today", F["h2"], GOLD, fade(t, 0))
        R.bars(d, [("Long", L["mm_long"]), ("Short", L["mm_short"])], t, 520, label_w=240, h=110, gap=60,
               fmt=k, color=None)
        center(d, 900, "contracts of 100 oz", F["body"], GREY, fade(t, 1.2))

    def s4(d, t, dur):
        big_number(d, t, "Net long", k(L["mm_net"] * ease(min(1, t / 1.2))), GOLD,
                   f"≈ {L['mm_net'] * 100 / 1e6:.1f} million ounces")

    def s5(d, t, dur):
        phone(d, t, dur, "cot_stats", title="Live on our site")

    return "cot_explained", "What is the COT report?", [
        ("Every Friday, the US government shows how the biggest traders are betting on gold. It's called the COT report.", s1, 2.0, {"boom"}),
        ("It splits traders into groups. Managed money are hedge funds that chase trends. Commercials are miners, refiners and banks that hedge real gold.", s2, 2.5),
        (f"Right now, hedge funds hold {say_k(L['mm_long'])} long contracts, and only {say_k(L['mm_short'])} short. Each contract is 100 ounces.", s3, 2.5, {"riser"}),
        (f"That is a net bet of {say_k(L['mm_net'])} contracts on gold going up. About {L['mm_net'] * 100 / 1e6:.1f} million ounces.", s4, 1.5, {"boom"}),
        ("You can check these numbers live, every week, in the COT section of our website.", s5, None),
        cta_scene(),
    ]


def r_cot_week(D):
    L = D["s"]["latest"]
    ch = L["mm_net_change"]

    def s1(d, t, dur):
        big_number(d, t, "Hedge funds this week", ("+" if ch >= 0 else "−") + k(abs(ch)), UP if ch >= 0 else DOWN,
                   "contracts " + ("added" if ch >= 0 else "cut"))

    def s2(d, t, dur):
        center(d, 300, f"Net long, {d_nice(L['date'])}", F["h2"], GOLD, fade(t, 0))
        center(d, 520, k(L["mm_net"]), F["huge"], WHITE, fade(t, 0.2))
        center(d, 800, f"from {k(L['mm_net'] - ch)} a week before", F["body"], GREY, fade(t, 0.8))

    def s3(d, t, dur):
        center(d, 300, "Their 3-year range", F["h2"], GOLD, fade(t, 0))
        range_bar(d, t, L["mm_net_3y_min"], L["mm_net_3y_max"], L["mm_net"])

    def s4(d, t, dur):
        center(d, 300, "COT index", F["h2"], GOLD, fade(t, 0))
        v = meter(d, t, L["cot_index"])
        center(d, 460, f"{v:.0f} / 100", F["big"], WHITE, fade(t, 0.1))
        center(d, 960, L["zone"], F["h1"], DOWN if L["cot_index"] < 40 else UP if L["cot_index"] > 60 else GREY, fade(t, 1.4))

    def s5(d, t, dur):
        big_number(d, t, "Gold that Tuesday", money(L["gold"]), WHITE, "COT data is a snapshot of Tuesday")

    word = "cut" if ch < 0 else "added to"
    return "cot_this_week", "Hedge funds and gold this week", [
        (f"Hedge funds just {word} their bets on gold. By how much?", s1, 1.8, {"boom", "riser"}),
        (f"In the week to {d_nice(L['date'])}, their net long {'fell' if ch < 0 else 'rose'} by {say_k(abs(ch))} contracts, to {say_k(L['mm_net'])}.", s2, 1.5),
        (f"Over the last three years, that number has swung between {say_k(L['mm_net_3y_min'])} and {say_k(L['mm_net_3y_max'])}.", s3, 2.0),
        (f"So our COT index reads {L['cot_index']:.0f} out of 100. {L['zone']}: {L['meaning']}", s4, 2.2, {"boom"}),
        (f"Gold closed that Tuesday at {money(L['gold'])}. The report is published every Friday, so it is always three days old.", s5, 1.5),
        cta_scene(),
    ]


def r_cot_index(D):
    L = D["s"]["latest"]

    def s1(d, t, dur):
        center(d, 380, "One number", F["h1"], GOLD, fade(t, 0))
        center(d, 520, "Too bullish?", F["h2"], UP, fade(t, 0.6))
        center(d, 620, "Too bearish?", F["h2"], DOWN, fade(t, 1.0))

    def s2(d, t, dur):
        center(d, 300, "Step 1: 3-year range", F["h2"], GOLD, fade(t, 0))
        range_bar(d, t, L["mm_net_3y_min"], L["mm_net_3y_max"], L["mm_net"])
        center(d, 1000, "hedge funds' net long, contracts", F["small"], GREY, fade(t, 1.0))

    def s3(d, t, dur):
        center(d, 300, "Step 2: scale it 0 to 100", F["h2"], GOLD, fade(t, 0))
        meter(d, t, 100 * ((t / 2.5) % 1) if t < 5 else 50)
        center(d, 560, "0 = most bearish in 3 years", F["body"], DOWN, fade(t, 0.5))
        center(d, 640, "100 = most bullish", F["body"], UP, fade(t, 1.0))

    def s4(d, t, dur):
        center(d, 300, "The zones", F["h2"], GOLD, fade(t, 0))
        cards(d, t, [("Above 80: crowded long", "Funds are all in. Few buyers are left.", UP),
                     ("20 to 80: normal", "No extreme either way.", GREY),
                     ("Below 20: washed out", "Funds have given up on gold.", DOWN)], h=180)

    def s5(d, t, dur):
        center(d, 300, "Today", F["h2"], GOLD, fade(t, 0))
        v = meter(d, t, L["cot_index"])
        center(d, 470, f"{v:.0f}", F["big"], WHITE, fade(t, 0.1))
        center(d, 960, L["zone"], F["h1"], DOWN if L["cot_index"] < 40 else GREY, fade(t, 1.3))

    def s6(d, t, dur):
        phone(d, t, dur, "cot_stats", title="Updated every week")

    return "cot_index", "The COT index explained", [
        ("Is everyone too bullish on gold, or too bearish? One number can tell you.", s1, 1.5, {"riser"}),
        (f"Take the hedge funds' net position, and compare it with its lowest and highest of the last three years.", s2, 2.0),
        ("Then put it on a scale from zero to 100. Zero is the most bearish in three years. 100 is the most bullish.", s3, None, {"tick"}),
        ("Above 80, the trade is crowded long. Below 20, it is washed out.", s4, 2.5),
        (f"Today the COT index for gold reads {L['cot_index']:.0f}. {L['zone']}.", s5, 2.0, {"boom"}),
        ("We calculate it for you every week. Open the COT section on our site.", s6, None),
        cta_scene("today's COT index"),
    ]


def r_cot_myth(D):
    S = D["s"]
    b = {x["zone"].split(" (")[0]: x for x in S["buckets"]}
    crowd, mid, wash = b["Crowded long"], b["Middle"], b["Washed out"]
    years = int(S["since"][:4])

    def s1(d, t, dur):
        center(d, 330, "Trading myth", F["h2"], GREY, fade(t, 0))
        center(d, 500, "\"Everyone is long.", F["h1"], WHITE, fade(t, 0.3))
        center(d, 620, "Time to sell gold.\"", F["h1"], DOWN, fade(t, 0.8))
        center(d, 840, f"We tested it: {S['weeks']:,} weeks", F["body"], GOLD, fade(t, 1.6))

    def s2(d, t, dur):
        big_number(d, t, "After crowded long", f"{crowd['up_13w']:.0f}%", UP, "of the time gold was HIGHER 13 weeks later")

    def s3(d, t, dur):
        center(d, 280, "Gold up 13 weeks later", F["h2"], GOLD, fade(t, 0))
        R.bars(d, [("Crowded", crowd["up_13w"]), ("Normal", mid["up_13w"]), ("Washed out", wash["up_13w"])], t, 480,
               label_w=330, h=100, gap=50, maxv=100, color=GOLD, fmt=lambda v: f"{v:.0f}%")

    def s4(d, t, dur):
        center(d, 280, "Average gain, 26 weeks", F["h2"], GOLD, fade(t, 0))
        R.bars(d, [("Crowded", crowd["avg_26w"]), ("Normal", mid["avg_26w"]), ("Washed out", wash["avg_26w"])], t, 480,
               label_w=330, h=100, gap=50, fmt=lambda v: R.pct(v, True))

    def s5(d, t, dur):
        center(d, 380, "The lesson", F["h2"], GOLD, fade(t, 0))
        for i, ln in enumerate(["In gold, crowded longs", "usually meant a strong trend,", "not the top."]):
            center(d, 540 + i * 110, ln, F["h2"], WHITE, fade(t, 0.4 + i * 0.4))

    return "cot_myth", "Crowded longs: sell signal?", [
        (f"Traders love this rule: when everyone is long gold, sell. We tested it on every week since {years}.", s1, 2.2, {"tick"}),
        (f"When hedge funds were crowded long, gold was higher 13 weeks later {crowd['up_13w']:.0f} percent of the time.", s2, 1.5, {"boom"}),
        (f"In normal weeks it was {mid['up_13w']:.0f} percent. After washed out readings, only {wash['up_13w']:.0f} percent.", s3, 2.0),
        (f"Six months later, gold had gained {crowd['avg_26w']:.1f} percent on average after crowded longs, and {wash['avg_26w']:.1f} percent after washed out readings.", s4, 2.0, {"riser"}),
        ("So in gold, crowded positioning usually meant a strong trend, not a top. Don't sell just because funds are bullish.", s5, 2.0, {"boom"}),
        cta_scene("the full COT study"),
    ]


def r_cot_together(D):
    S = D["s"]
    rows = D["rows"]

    def chart2(d, t, dur):
        center(d, 230, "Gold vs hedge funds", F["h2"], GOLD, fade(t, 0))
        frac = ease(min(1, t / 3))
        R.line_chart(d, [(i, r["gold"]) for i, r in enumerate(rows)], frac, (120, 400, W() - 80, 760))
        R.line_chart(d, [(i, r["mm_net"]) for i, r in enumerate(rows)], frac, (120, 900, W() - 80, 1260), color=(120, 170, 240), fmt=k)
        d.text((120, 330), "Gold", font=F["small"], fill=GOLD)
        d.text((120, 830), "Hedge funds net long", font=F["small"], fill=(120, 170, 240))

    R_money = R.money

    def s1(d, t, dur):
        center(d, 380, "Do hedge funds", F["h1"], WHITE, fade(t, 0))
        center(d, 500, "move gold...", F["h1"], GOLD, fade(t, 0.4))
        center(d, 660, "or follow it?", F["h1"], GREY, fade(t, 1.0))

    def s3(d, t, dur):
        big_number(d, t, "Same week", f"{S['corr_same_week']:.2f}", UP, "correlation: they move together")

    def s4(d, t, dur):
        big_number(d, t, "Next week", f"{S['corr_next_week']:+.2f}", GREY, "almost zero: no forecast power")

    def s5(d, t, dur):
        center(d, 380, "Use COT to", F["h2"], GREY, fade(t, 0))
        center(d, 520, "confirm a trend", F["h1"], UP, fade(t, 0.4))
        center(d, 680, "not to predict", F["h1"], DOWN, fade(t, 0.9))
        center(d, 800, "tomorrow", F["h1"], DOWN, fade(t, 0.9))

    R.money = R_money
    return "cot_together", "Do funds move gold?", [
        ("Do hedge funds move the gold price, or do they just follow it? The answer surprised us.", s1, 2.0, {"riser"}),
        ("Here are five years of gold, and the hedge funds' net position below it. See how they rise and fall together?", chart2, 3.2),
        (f"Week by week, fund buying and gold's move line up strongly. A correlation of {S['corr_same_week']:.2f}.", s3, 1.5, {"boom"}),
        (f"But this week's fund buying tells you almost nothing about next week. The correlation is just {abs(S['corr_next_week']):.2f}.", s4, 1.5, {"boom"}),
        ("Funds move with the price, and the report is three days old. Use it to confirm a trend, not to predict tomorrow.", s5, 2.0),
        cta_scene(),
    ]


def r_commercials(D):
    L = D["s"]["latest"]

    def s1(d, t, dur):
        big_number(d, t, "Commercials' net position", "−" + k(abs(L["comm_net"])), DOWN, "contracts")

    def s2(d, t, dur):
        center(d, 300, "Crash signal?", F["h1"], WHITE, fade(t, 0))
        center(d, 520, "No.", F["huge"], GOLD, fade(t, 0.8))

    def s3(d, t, dur):
        center(d, 280, "Why they are short", F["h2"], GOLD, fade(t, 0))
        cards(d, t, [("Gold miners", "Sell future production now to lock in today's price.", GOLD),
                     ("Refiners", "Hedge the metal sitting in their vaults.", GREY),
                     ("Banks (swap dealers)", "Take the other side of client and fund bets.", (150, 150, 170))])

    def s4(d, t, dur):
        big_number(d, t, "Weeks they were net short", "99.4%", WHITE, "since 2006")

    def s5(d, t, dur):
        center(d, 380, "Mirror image", F["h1"], GOLD, fade(t, 0))
        center(d, 540, "Funds buy → commercials sell", F["bodyb"], WHITE, fade(t, 0.5))
        center(d, 640, "Funds sell → commercials buy", F["bodyb"], WHITE, fade(t, 1.0))
        center(d, 800, "Watch the change, not the sign", F["h2"], UP, fade(t, 1.6))

    return "cot_commercials", "Why banks are always short gold", [
        (f"Banks, miners and refiners hold {say_k(abs(L['comm_net']))} more short contracts than long on gold.", s1, 1.5, {"boom"}),
        ("Is that a crash signal? No. Here is why.", s2, 1.2, {"riser"}),
        ("A gold miner sells its future production to lock in a price. Refiners hedge their metal. Banks take the other side of fund bets.", s3, 2.5),
        ("So commercials have been net short in 99.4 percent of all weeks since 2006.", s4, 1.5, {"boom"}),
        ("Their position mirrors the hedge funds. When funds buy, they sell. So watch the change, not the sign.", s5, 2.0),
        cta_scene(),
    ]


def r_howto(D):
    def s1(d, t, dur):
        phone(d, t, dur, "top", step="1", title="Open our site")
        url_bar(d, t, 1440)

    def s2(d, t, dur):
        phone(d, t, dur, "cot_stats", step="2", title="Read the 5 numbers")

    def s3(d, t, dur):
        phone(d, t, dur, "cot_chart", step="3", title="Check the chart")

    def s4(d, t, dur):
        phone(d, t, dur, "cot_zones", step="4", title="Know the odds")

    def s5(d, t, dur):
        phone(d, t, dur, "cot_steps", step="5", title="Use it the right way")

    return "cot_howto", "How to read the COT report", [
        (f"Here is how to read the COT report for gold in under a minute. Open {SAY_SITE} and tap COT.", s1, None, {"riser"}),
        ("First, five numbers. How many contracts hedge funds hold, how much they changed this week, and the COT index from zero to 100.", s2, None),
        ("Next, the chart. Gold on top, hedge funds' bets below. Green zones are crowded long, red zones are washed out.", s3, None),
        ("Then the odds. This table shows how gold did after each zone, over 19 years of data.", s4, None, {"boom"}),
        ("Finally, the three rules. Read the direction, check the extreme, and never trade it alone.", s5, None),
        cta_scene("the COT dashboard"),
    ]


def r_goldman(D):
    o = D["o"]
    gs = next(b for b in o["banks"] if b["bank"] == "Goldman Sachs")
    up = 100 * (gs["value"] / o["price"] - 1)

    def s1(d, t, dur):
        center(d, 330, "Goldman Sachs", F["h1"], WHITE, fade(t, 0))
        center(d, 480, "cut its gold target", F["h2"], GREY, fade(t, 0.4))
        center(d, 620, "TWICE", F["huge"], DOWN, fade(t, 1.0))

    def step_vals(d, t, dur):
        center(d, 280, "End-2027 target", F["h2"], GOLD, fade(t, 0))
        for i, (v, lab, c) in enumerate([(5400, "Before November", GREY), (4800, "5 November", (220, 150, 90)), (4650, "Mid-November", DOWN)]):
            a = fade(t, 0.4 + i * 1.1, 0.4)
            y = 460 + i * 230
            d.text((140, y), money(v), font=F["big"], fill=mix(c, a))
            d.text((140, y + 140), lab, font=F["small"], fill=mix(GREY, a))
            if i < 2 and a > 0:
                d.text((W() - 260, y + 60), "↓", font=F["big"], fill=mix(DOWN, fade(t, 0.9 + i * 1.1)))

    def s3(d, t, dur):
        center(d, 300, "Why?", F["h1"], GOLD, fade(t, 0))
        for i, ln in enumerate(["The Fed may keep rates high", "That weighs on investor demand", "ETFs could keep selling"]):
            center(d, 480 + i * 110, ln, F["bodyb"], WHITE, fade(t, 0.4 + i * 0.6))

    def s4(d, t, dur):
        big_number(d, t, "Bad case: ETFs sell 300 t", money(4265), DOWN, "Goldman's downside")

    def s5(d, t, dur):
        big_number(d, t, "But from today's " + money(o["price"]), R.pct(up, True), UP, f"still upside to {money(gs['value'])}")

    return "goldman_2027", "Goldman Sachs on gold 2027", [
        ("Goldman Sachs just cut its gold forecast. Not once, but twice.", s1, 1.8, {"boom"}),
        ("Its end of 2027 target went from 5,400 dollars, to 4,800 on November 5th, and then to 4,650.", step_vals, None, {"tick"}),
        ("The reason: the Fed may keep interest rates high, which hurts investor demand, and gold ETFs could keep selling.", s3, 2.2),
        ("In Goldman's bad case, if gold ETFs sell around 300 tonnes, the target drops to about 4,265 dollars.", s4, 1.5, {"boom"}),
        (f"But here is the twist. Even 4,650 is about {up:.0f} percent above today's price of {money(o['price'])}.", s5, 1.5, {"riser"}),
        cta_scene("all 7 bank forecasts"),
    ]


def r_banks(D):
    o = D["o"]
    banks = sorted(o["banks"], key=lambda b: -b["value"])

    def s1(d, t, dur):
        center(d, 340, "Gold in 2027", F["h1"], GOLD, fade(t, 0))
        center(d, 500, "7 big banks", F["h2"], WHITE, fade(t, 0.4))
        center(d, 600, "make their call", F["h2"], WHITE, fade(t, 0.7))

    def s2(d, t, dur):
        center(d, 220, "2027 forecasts (USD/oz)", F["h2"], GOLD, fade(t, 0))
        lo = o["price"] * 0.85
        for i, b in enumerate(banks):
            a = fade(t, 0.3 + i * 0.35, 0.4)
            y = 340 + i * 132
            d.text((60, y + 18), b["bank"], font=F["small"], fill=mix(WHITE, a))
            x0 = 420
            full = (W() - 60 - x0 - 190) * (b["value"] - lo) / (banks[0]["value"] - lo)
            if a > 0:
                d.rounded_rectangle([x0, y, x0 + max(8, full * a), y + 80], 16, fill=mix(GOLD, a))
                d.text((x0 + full * a + 16, y + 14), money(b["value"]), font=F["bodyb"], fill=mix(WHITE, a))
        nx = 420 + (W() - 60 - 420 - 190) * (o["price"] - lo) / (banks[0]["value"] - lo)
        a = fade(t, 3.0)
        d.line([(nx, 320), (nx, 320 + 7 * 132)], fill=mix(WHITE, a), width=4)
        d.text((nx - 60, 1250), "today " + money(o["price"]), font=F["small"], fill=mix(WHITE, a))

    def s3(d, t, dur):
        big_number(d, t, "Middle forecast", money(o["bank_median"]), GOLD, f"{R.pct(o['bank_upside_pct'], True)} from today")

    def s4(d, t, dur):
        center(d, 320, "Highest vs lowest", F["h2"], GOLD, fade(t, 0))
        center(d, 500, f"{money(o['bank_high'])}", F["big"], UP, fade(t, 0.3))
        center(d, 640, banks[0]["bank"], F["body"], GREY, fade(t, 0.5))
        center(d, 820, f"{money(o['bank_low'])}", F["big"], DOWN, fade(t, 1.0))
        center(d, 960, banks[-1]["bank"], F["body"], GREY, fade(t, 1.2))

    def s5(d, t, dur):
        phone(d, t, dur, "bankchart", title="Every target, with dates")

    return "banks_2027", "Bank gold forecasts for 2027", [
        ("Where will gold be in 2027? Seven of the world's biggest banks have made their call.", s1, 1.8, {"riser"}),
        ("Morgan Stanley is the most bullish at 5,250. UBS and JPMorgan say 5,000. HSBC and Bank of America about 4,800. Goldman 4,650. Commerzbank 4,100.", s2, None, {"tick"}),
        (f"The middle forecast is {money(o['bank_median'])}, about {o['bank_upside_pct']:.0f} percent above today's price.", s3, 1.5, {"boom"}),
        ("Every single one is above today's price. But remember, banks were far more bullish a year ago, and gold fell anyway.", s4, 2.0),
        ("We list every target, with the date it was published, on our site.", s5, None),
        cta_scene("all bank forecasts"),
    ]


def r_scenarios(D):
    o = D["o"]
    sc = {s["name"]: s for s in o["scenarios"]}

    def card(name, color):
        s = sc[name]
        ch = 100 * (s["price"] / o["price"] - 1)

        def draw(d, t, dur):
            center(d, 280, f"{name} case · end of 2027", F["h2"], color, fade(t, 0))
            center(d, 470, money(s["price"] * ease(min(1, t / 1.0)) if t < 1 else s["price"]), F["huge"], WHITE, fade(t, 0.1))
            center(d, 740, R.pct(ch, True) + " from today", F["h1"], color, fade(t, 0.7))
            for i, ln in enumerate(R.wrap(s["story"], F["body"], W() - 160)[:4]):
                center(d, 900 + i * 70, ln, F["body"], GREY, fade(t, 1.2))
        return draw, ch

    bear, ch_b = card("Bear", DOWN)
    base, ch_m = card("Base", GOLD)
    bull, ch_u = card("Bull", UP)

    def s1(d, t, dur):
        center(d, 360, "Gold in 2027", F["h1"], GOLD, fade(t, 0))
        center(d, 520, "3 scenarios", F["h2"], WHITE, fade(t, 0.4))
        center(d, 640, f"today {money(o['price'])}", F["body"], GREY, fade(t, 0.8))

    return "gold_2027_scenarios", "Gold 2027: bear, base, bull", [
        (f"Gold is at {money(o['price'])}. Where could it be at the end of 2027? Here are three scenarios.", s1, 1.5, {"riser"}),
        (f"The bear case: {money(sc['Bear']['price'])}. The Fed keeps rates high, the dollar stays strong, and ETFs keep selling.", bear, 2.0, {"boom"}),
        (f"The base case: {money(sc['Base']['price'])}, the middle of seven bank forecasts. Rate cuts return and central banks keep buying.", base, 2.0, {"boom"}),
        (f"The bull case: {money(sc['Bull']['price'])}. Recession fears or a weaker dollar bring investors rushing back.", bull, 2.0, {"boom", "riser"}),
        cta_scene("the 2027 outlook"),
    ]


def r_range(D):
    o = D["o"]
    st = o["stat_range"]

    def s1(d, t, dur):
        center(d, 360, "Where could gold be", F["h1"], WHITE, fade(t, 0))
        center(d, 480, "in one year?", F["h1"], GOLD, fade(t, 0.4))
        center(d, 640, "20 years of data", F["h2"], GREY, fade(t, 0.9))

    def fan(d, t, dur):
        center(d, 260, "One year from now", F["h2"], GOLD, fade(t, 0))
        lo, hi = st["p10"] * 0.95, st["p90"] * 1.03
        x0, x1 = 140, W() - 140
        y = lambda v: 1250 - (1250 - 420) * (v - lo) / (hi - lo)
        a = ease(min(1, t / 1.5))
        mid = W() / 2
        d.polygon([(x0, y(o["price"])), (x1, y(o["price"] + (st["p90"] - o["price"]) * a)),
                   (x1, y(o["price"] + (st["p10"] - o["price"]) * a))], fill=(70, 58, 28))
        d.polygon([(x0, y(o["price"])), (x1, y(o["price"] + (st["p75"] - o["price"]) * a)),
                   (x1, y(o["price"] + (st["p25"] - o["price"]) * a))], fill=(120, 95, 40))
        d.line([(x0, y(o["price"])), (x1, y(o["price"] + (st["p50"] - o["price"]) * a))], fill=GOLD, width=8)
        d.text((x0 - 20, y(o["price"]) + 20), "today " + money(o["price"]), font=F["small"], fill=WHITE)
        for key, c in [("p90", UP), ("p50", GOLD), ("p10", DOWN)]:
            aa = fade(t, 1.6)
            lab = money(st[key])
            d.text((x1 - F["bodyb"].getlength(lab), y(st[key]) - 70), lab, font=F["bodyb"], fill=mix(c, aa))

    def s3(d, t, dur):
        big_number(d, t, "8 times out of 10", f"{money(st['p10'])} – {money(st['p90'])}", WHITE, f"middle {money(st['p50'])}")

    def s4(d, t, dur):
        center(d, 360, "Not a forecast", F["h1"], GOLD, fade(t, 0))
        center(d, 520, "A range of normal", F["h2"], WHITE, fade(t, 0.5))
        center(d, 640, "Gold can always surprise", F["body"], GREY, fade(t, 1.0))

    return "gold_one_year_range", "Gold in one year: the odds", [
        ("Where could gold be one year from now? We asked 20 years of price history.", s1, 1.5, {"riser"}),
        ("We took every one year move gold has made since 2006, and applied it to today's price.", fan, 2.5, {"tick"}),
        (f"Eight times out of ten, gold would end up between {money(st['p10'])} and {money(st['p90'])}. The middle is {money(st['p50'])}.", s3, 1.8, {"boom"}),
        ("That is not a forecast. It is the range of normal. Big news can always push gold outside it.", s4, 1.8),
        cta_scene("the 2027 outlook"),
    ]


def r_history(D):
    ex = {e["date"]: e for e in D["s"]["extremes"]}
    picks = [x for x in ["2015-11-17", "2017-09-12", "2023-10-10", "2024-03-12"] if x in ex]

    def card(e):
        c = UP if e["fwd_13"] >= 0 else DOWN

        def draw(d, t, dur):
            center(d, 280, d_nice(e["date"]), F["h2"], GOLD, fade(t, 0))
            center(d, 420, e["type"], F["h1"], DOWN if e["type"] == "Washed out" else UP, fade(t, 0.2))
            center(d, 560, f"COT index {e['cot_index']:.0f} · gold {money(e['gold'])}", F["body"], GREY, fade(t, 0.5))
            center(d, 740, "13 weeks later", F["h2"], WHITE, fade(t, 1.0))
            center(d, 900, R.pct(e["fwd_13"], True), F["huge"], c, fade(t, 1.4))
        return draw

    def s1(d, t, dur):
        center(d, 360, "When hedge funds", F["h1"], WHITE, fade(t, 0))
        center(d, 480, "gave up on gold", F["h1"], GOLD, fade(t, 0.4))
        center(d, 640, "...and went all in", F["h2"], GREY, fade(t, 1.0))

    def s_end(d, t, dur):
        center(d, 380, "Extremes are a warning", F["h2"], GOLD, fade(t, 0))
        center(d, 500, "not a guarantee", F["h1"], WHITE, fade(t, 0.5))

    scenes = [("Four times hedge funds hit an extreme on gold. Here is what happened next.", s1, 1.5, {"riser"})]
    say = {"Washed out": "hedge funds had given up on gold", "Crowded long": "hedge funds were all in"}
    for x in picks:
        e = ex[x]
        scenes.append((f"{d_nice(e['date'])}. {say[e['type']]}, with a COT index of {e['cot_index']:.0f}. "
                       f"Thirteen weeks later, gold was {'up' if e['fwd_13'] >= 0 else 'down'} {abs(e['fwd_13']):.1f} percent.",
                       card(e), 2.5, {"boom"}))
    scenes.append(("Two worked, two didn't. Extremes are a warning sign, not a guarantee.", s_end, 1.5))
    scenes.append(cta_scene("the COT history chart"))
    return "cot_history", "COT extremes in history", scenes


REELS = {"explained": r_cot_explained, "week": r_cot_week, "index": r_cot_index, "myth": r_cot_myth,
         "together": r_cot_together, "commercials": r_commercials, "howto": r_howto, "goldman": r_goldman,
         "banks": r_banks, "scenarios": r_scenarios, "range": r_range, "history": r_history}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    voice = None if "--no-voice" in sys.argv else "Microsoft David Desktop"
    D = load()
    day = D["o"]["date"]
    R.set_canvas(1080, 1920, 1530)
    made = []
    for key in args or REELS:
        name, brand, scenes = REELS[key](D)
        out = OUT / f"{name}_{day}.mp4"
        R.render_video(scenes, out, brand, voice, sound=True)
        made.append((out, brand, [s[0] for s in scenes]))
    (OUT / "scripts.json").write_text(json.dumps([{"file": str(p), "brand": b, "script": s} for p, b, s in made],
                                                 indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
