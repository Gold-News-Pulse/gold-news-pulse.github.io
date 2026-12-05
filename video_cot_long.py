"""Long-form 16:9 video: "The COT report & gold in 2027" with chapters, captions file and suspense sound design.

  python cot.py && python shots.py       (fresh data + website screenshots)
  python video_cot_long.py               -> Documents/GoldNewsPulse-Videos/long_cot/*.mp4 + .srt + thumbnail + chapters
  python video_cot_long.py --preview     -> one still per scene (layout check)
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

import cot
import reels as R
import video_long as VL
from reels import DOWN, F, GOLD, GREY, UP, WHITE, center, ease, fade, mix, money, pct
from reels_cot import SAY_SITE, shot
from video_long import big_stats, card, hbars, paragraph, title

OUT = Path.home() / "Documents" / "GoldNewsPulse-Videos" / "long_cot"
LW, LH = VL.LW, VL.LH
BLUE = (120, 170, 240)
RED = (230, 33, 23)


def k(v):
    return f"{int(round(v)):,}"


def d_nice(iso):
    return f"{datetime.strptime(iso[:10], '%Y-%m-%d'):%#d %B %Y}"


# ---------- landscape helpers ----------
def meter(d, t, value, y=560, x0=260, x1=LW - 260):
    zones = [(0, 20, DOWN, "Washed out"), (20, 40, (210, 140, 90), ""), (40, 60, GREY, "Neutral"),
             (60, 80, (150, 200, 120), ""), (80, 100, UP, "Crowded long")]
    for a_, b_, c, lab in zones:
        xa, xb = x0 + (x1 - x0) * a_ / 100, x0 + (x1 - x0) * b_ / 100
        d.rounded_rectangle([xa + 4, y, xb - 4, y + 60], 14, fill=mix(c, 0.8))
        if lab:
            d.text(((xa + xb) / 2 - F["small"].getlength(lab) / 2, y + 80), lab, font=F["small"], fill=c)
    for v in (0, 20, 80, 100):
        s = str(v)
        d.text((x0 + (x1 - x0) * v / 100 - F["small"].getlength(s) / 2, y - 60), s, font=F["small"], fill=GREY)
    v = value * ease(t / 1.6)
    mx = x0 + (x1 - x0) * v / 100
    d.polygon([(mx - 34, y - 70), (mx + 34, y - 70), (mx, y - 8)], fill=WHITE)
    return v


def range_bar(d, t, lo, hi, now, y=560, x0=260, x1=LW - 260, fmt=k):
    d.rounded_rectangle([x0, y, x1, y + 44], 22, fill=(55, 52, 45))
    mx = x0 + (x1 - x0) * (now - lo) / (hi - lo) * ease(t / 1.4)
    d.rounded_rectangle([x0, y, max(x0 + 44, mx), y + 44], 22, fill=GOLD)
    d.ellipse([mx - 36, y - 14, mx + 36, y + 58], fill=WHITE)
    d.text((x0, y + 80), "3-year low " + fmt(lo), font=F["small"], fill=GREY)
    lab = "3-year high " + fmt(hi)
    d.text((x1 - F["small"].getlength(lab), y + 80), lab, font=F["small"], fill=GREY)
    lab = "now " + fmt(now)
    d.text((mx - F["bodyb"].getlength(lab) / 2, y - 100), lab, font=F["bodyb"], fill=mix(WHITE, fade(t, 0.8)))


def phone_l(name, head, bullets, step=None):
    """Website screenshot on the left (phone frame, scrolls if tall), explanation on the right."""
    def draw(d, t, dur):
        im, mask = shot(name, width=520)
        a = fade(t, 0.1, 0.5)
        max_h = 860
        h = min(max_h, im.height)
        off = 0 if im.height <= max_h else int((im.height - max_h) * ease(max(0, t - 2) / max(1, dur - 4)))
        x, y = 170, 150 + int((1 - a) * 60)
        crop, cm = im.crop((0, off, im.width, off + h)), mask.crop((0, 0, im.width, h))
        ImageDraw.Draw(cm).rounded_rectangle([0, 0, im.width - 1, h - 1], 36, fill=255)
        d.rounded_rectangle([x - 14, y - 14, x + im.width + 14, y + h + 14], 44, fill=(8, 8, 10), outline=mix(GOLD, a), width=4)
        if a > 0.05:
            d._image.paste(crop, (x, y), cm)
        if step:
            d.ellipse([x - 50, y - 50, x + 50, y + 50], fill=GOLD)
            d.text((x - F["h2"].getlength(step) / 2, y - 40), step, font=F["h2"], fill=(20, 18, 12))
        tx = 860
        d.text((tx, 190), head, font=F["h1"], fill=mix(GOLD, fade(t, 0)))
        yy = 340
        for i, b in enumerate(bullets):
            aa = fade(t, 0.6 + i * 0.7)
            for j, ln in enumerate(R.wrap(b, F["body"], LW - tx - 120)):
                d.text((tx + (0 if j == 0 else 50), yy), ("•  " if j == 0 else "") + ln, font=F["body"], fill=mix(WHITE, aa))
                yy += 64
            yy += 26
        d.rounded_rectangle([tx, 930, tx + F["bodyb"].getlength(R.SITE) + 80, 1010], 40, outline=mix(GOLD, fade(t, 0.3)), width=3)
        d.text((tx + 40, 942), R.SITE, font=F["bodyb"], fill=mix(WHITE, fade(t, 0.3)))
    return draw


def word_stats(d, t, items, y=420, start=0.3, step=0.5):
    """Like big_stats, but for words: smaller headline font so long names fit."""
    n = len(items)
    f = F["h1"] if all(F["h1"].getlength(v) < LW / n - 40 for v, _, _ in items) else F["h2"]
    for i, (value, label, color) in enumerate(items):
        a = fade(t, start + i * step, 0.6)
        cx = LW * (i + 0.5) / n
        d.text((cx - f.getlength(value) / 2, y), value, font=f, fill=mix(color, a))
        yy = y + 130
        for line in R.wrap(label, F["small"], LW / n - 60):
            d.text((cx - F["small"].getlength(line) / 2, yy), line, font=F["small"], fill=mix(GREY, a))
            yy += 48


def table(d, t, head, rows, y0=330, x0=180, widths=None, colors=None):
    widths = widths or [400] * len(head)
    xs = [x0 + sum(widths[:i]) for i in range(len(head))]
    for x, h in zip(xs, head):
        d.text((x, y0), h, font=F["small"], fill=GOLD)
    for r_i, row in enumerate(rows):
        a = fade(t, 0.4 + r_i * 0.45)
        y = y0 + 80 + r_i * 90
        d.line([(x0, y - 16), (x0 + sum(widths), y - 16)], fill=(50, 48, 42), width=2)
        for c_i, (x, v) in enumerate(zip(xs, row)):
            c = (colors[r_i][c_i] if colors else None) or WHITE
            d.text((x, y), str(v), font=F["bodyb"] if c_i == 0 else F["body"], fill=mix(c, a))


def cta_long(d, t, dur):
    center(d, 150, "Thanks for watching", F["h1"], GOLD, fade(t, 0), width=1700)
    for i, (label, fill) in enumerate([("LIKE", (40, 40, 46)), ("SHARE", (40, 40, 46)), ("SUBSCRIBE", RED)]):
        a = fade(t, 0.6 + i * 0.6, 0.35)
        pop = 1 + 0.12 * max(0, 1 - abs(t - (0.85 + i * 0.6)) * 4)
        bw, bh = (520 if label == "SUBSCRIBE" else 400) * pop, 120 * pop
        cx = LW * (i + 1) / 4
        x0, y = cx - bw / 2, 380
        if a > 0:
            d.rounded_rectangle([x0, y, x0 + bw, y + bh], bh / 2, fill=mix(fill, a),
                                outline=mix(GOLD, a) if label != "SUBSCRIBE" else None, width=4)
            d.text((cx - F["h2"].getlength(label) / 2, y + (bh - 80) / 2), label, font=F["h2"], fill=mix(WHITE, a))
    center(d, 620, "Turn on the bell for the weekly COT update", F["body"], GREY, fade(t, 2.4), width=1700)
    w = F["h2"].getlength(R.SITE) + 120
    a = fade(t, 2.8)
    d.rounded_rectangle([(LW - w) / 2, 760, (LW + w) / 2, 880], 60, outline=mix(GOLD, a), width=4)
    center(d, 778, R.SITE, F["h2"], WHITE, a, width=1700)
    center(d, 950, "Education only · not financial advice", F["small"], GREY, a, width=1700)


# ---------- the stories ----------
def load_data():
    S = json.loads((R.DATA / "cot_summary.json").read_text(encoding="utf-8"))
    O = json.loads((R.DATA / "outlook.json").read_text(encoding="utf-8"))
    rows = json.loads((R.DATA / "cot.json").read_text(encoding="utf-8"))["rows"]
    c = cot.build_frame()
    L = S["latest"]
    b = {x["zone"].split(" (")[0]: x for x in S["buckets"]}
    crowd, mid, wash = b["Crowded long"], b["Middle"], b["Washed out"]
    ex = {e["date"]: e for e in S["extremes"]}
    banks = sorted(O["banks"], key=lambda x: -x["value"])
    sc = {s["name"]: s for s in O["scenarios"]}
    st = O["stat_range"]
    mx_d, mn_d = c["mm_net"].idxmax(), c["mm_net"].idxmin()
    comm_short = 100 * (c["comm_net"] < 0).mean()
    mirror = c[c.index >= c.index[-1] - __import__("pandas").DateOffset(years=5)][["comm_net", "mm_net"]].corr().iloc[0, 1]
    return dict(m=R.rows("market")[0], S=S, O=O, rows=rows, c=c, L=L, crowd=crowd, mid=mid, wash=wash, ex=ex, banks=banks, sc=sc, st=st,
                mx_d=mx_d, mn_d=mn_d, comm_short=comm_short, mirror=mirror)


def build_cot(V):
    S, O, rows, c, L, crowd, mid, wash, ex = (V[x] for x in "S O rows c L crowd mid wash ex".split())
    mx_d, mn_d, comm_short, mirror = V["mx_d"], V["mn_d"], V["comm_short"], V["mirror"]
    scenes, chapters = [], []

    def chapter(name):
        chapters.append((len(scenes), name))

    def add(text, draw, settle=3.5, cues=None):
        scenes.append((text, draw, settle, cues))

    # ---- intro
    chapter("Intro")
    add(f"Every Friday, the US government publishes a report that shows exactly how the biggest traders in the world are betting on gold. "
        f"Hedge funds, banks, miners. Right now, hedge funds are cutting their bets, and gold has fallen to {money(O['price'])}. "
        "In this video you will learn how to read that report, and whether it can really predict gold.",
        card("The COT report for gold", "What the biggest traders are doing", f"19 years of data · gold today {money(O['price'])}"),
        3.5, {"boom", "riser"})
    add("Here is the plan. First, what the COT report is, and who is in it. Then what it says today, and the COT index. "
        "Then we test a famous trading rule on nineteen years of data, and the answer may surprise you. "
        "We look at real extremes from history, and why banks are always short. "
        "And finally, I'll show you step by step how to read it yourself on our free website.",
        lambda d, t, dur: (title(d, t, "In this video"),
                           [center(d, 290 + i * 100, x, F["h2"], WHITE, fade(t, 0.3 + i * 0.4), width=1700) for i, x in enumerate(
                               ["1  What the COT report is", "2  What it says today", "3  19 years tested: does it predict gold?",
                                "4  Extremes in history and the commercials", "5  How to read it on our site"])]), 5.0, {"tick"})

    # ---- what is COT
    chapter("What is the COT report?")
    add("COT stands for Commitments of Traders. It is published by the CFTC, the US regulator for futures markets. "
        "Every Tuesday it takes a snapshot of who holds positions in COMEX gold futures, and it publishes the numbers on Friday afternoon. "
        "So the data is always three days old when you see it.",
        card("Commitments of Traders", "CFTC · COMEX gold futures", "Snapshot on Tuesday → published Friday"))
    add("The report splits traders into groups. The most important group is managed money: hedge funds and trend-following funds. "
        "They trade to make a profit, they follow momentum, and they can move in and out fast. "
        "The second group is the commercials: gold producers and merchants, plus swap dealers, which are mostly banks. "
        "They use futures to hedge real metal.",
        lambda d, t, dur: (title(d, t, "Who is in the report"),
                           word_stats(d, t, [("Managed money", "Hedge funds and trend followers. Speculators.", GOLD),
                                            ("Commercials", "Miners, refiners and bank swap dealers. Hedgers.", GREY),
                                            ("Others", "Other big traders, plus small traders below the reporting limit.", BLUE)],
                                     y=400)))
    add("One gold futures contract is 100 troy ounces. So when we say funds hold 100,000 contracts, "
        "that is ten million ounces of gold, worth more than 37 billion dollars at today's price.",
        card("1 contract = 100 oz", "100,000 contracts = 10 million oz", f"≈ ${100_000 * 100 * O['price'] / 1e9:.0f} billion at {money(O['price'])}"))

    # ---- today
    chapter("What the COT report says today")
    add(f"So, what does the latest report say? In the week to {d_nice(L['date'])}, hedge funds held {k(L['mm_long'])} long contracts, "
        f"betting on gold going up, and {k(L['mm_short'])} short contracts, betting on it going down.",
        lambda d, t, dur: (title(d, t, f"Hedge funds · {d_nice(L['date'])}"),
                           hbars(d, t, [("Long", L["mm_long"]), ("Short", L["mm_short"])], 400, k, h=110, gap=80, label_w=300)),
        3.0, {"boom"})
    add(f"Longs minus shorts gives the net position: {k(L['mm_net'])} contracts. That is still a bet on higher gold, "
        f"but it {'fell' if L['mm_net_change'] < 0 else 'rose'} by {k(abs(L['mm_net_change']))} contracts in a single week, and it is about "
        f"{L['mm_net_pct']:.0f} percent of all open contracts.",
        lambda d, t, dur: (title(d, t, "The net position"),
                           big_stats(d, t, [(k(L["mm_net"]), "net long contracts", GOLD),
                                            (("+" if L["mm_net_change"] >= 0 else "−") + k(abs(L["mm_net_change"])), "change this week",
                                             UP if L["mm_net_change"] >= 0 else DOWN),
                                            (f"{L['mm_net_pct']:.0f}%", "of all open contracts", WHITE)])))
    add(f"Is that a lot? Over the last three years, the funds' net long has ranged from {k(L['mm_net_3y_min'])} to {k(L['mm_net_3y_max'])} contracts. "
        f"Today's {k(L['mm_net'])} sits in the lower part of that range. "
        f"For perspective, the biggest net long on record was {k(c['mm_net'].max())} contracts in {mx_d:%B %Y}, "
        f"and in {mn_d:%B %Y} funds were actually net short {k(-c['mm_net'].min())} contracts.",
        lambda d, t, dur: (title(d, t, "Big or small?"), range_bar(d, t, L["mm_net_3y_min"], L["mm_net_3y_max"], L["mm_net"]),
                           center(d, 800, f"Record: +{k(c['mm_net'].max())} ({mx_d:%b %Y}) · lowest: {k(c['mm_net'].min())} ({mn_d:%b %Y})",
                                  F["body"], GREY, fade(t, 2.0), width=1700)))
    add(f"Gold closed that Tuesday at {money(L['gold'])}. Since then it has moved to {money(O['price'])}. "
        "That gap is exactly why you should treat the COT report as a weekly picture of positioning, not a live signal.",
        card(money(L["gold"]), f"Gold on report day ({d_nice(L['date'])})", f"Latest: {money(O['price'])}"))

    # ---- COT index
    chapter("The COT index")
    add("To make the numbers easier to read, traders use the COT index. You take the funds' net position, "
        "and compare it with its lowest and highest level of the last three years. The lowest becomes zero, the highest becomes 100.",
        lambda d, t, dur: (title(d, t, "The COT index", "(net now − 3-year low) ÷ (3-year high − 3-year low) × 100"),
                           meter(d, t, 100 * ((t / 3) % 1) if t < 6 else 50)), None, {"tick"})
    add("Above 80, the trade is called crowded long: funds are about as bullish as they have been in three years. "
        "Below 20 it is washed out: funds have mostly given up on gold.",
        lambda d, t, dur: (title(d, t, "The zones"), meter(d, t, 50),
                           paragraph(d, t, "80+ crowded long  ·  20 to 80 normal  ·  below 20 washed out", 820, f=F["bodyb"])))
    add(f"Today, the COT index for gold reads {L['cot_index']:.0f}. {L['zone']}. {L['meaning']}",
        lambda d, t, dur: (title(d, t, f"Today: {L['cot_index']:.0f} / 100", L["zone"]), meter(d, t, L["cot_index"])),
        3.0, {"boom"})

    # ---- does it predict?
    chapter("19 years tested: does COT predict gold?")
    add("Now the big question. Many traders follow a simple rule: when everyone is long, sell, because there is nobody left to buy. "
        f"We tested that rule on every single week since {S['since'][:4]}. That is {S['weeks']:,} weeks of data.",
        card("\"Everyone is long → sell\"", f"Tested on {S['weeks']:,} weeks since {S['since'][:4]}", "COMEX gold · CFTC disaggregated report"),
        3.5, {"riser"})
    add(f"Here is what we found. After crowded long readings, gold was higher thirteen weeks later {crowd['up_13w']:.0f} percent of the time. "
        f"In normal weeks it was {mid['up_13w']:.0f} percent. And after washed out readings, only {wash['up_13w']:.0f} percent.",
        lambda d, t, dur: (title(d, t, "Gold higher 13 weeks later"),
                           hbars(d, t, [("Crowded long (80+)", crowd["up_13w"]), ("Normal (20-80)", mid["up_13w"]),
                                        ("Washed out (<20)", wash["up_13w"])], 380, lambda v: f"{v:.0f}%", color=GOLD, maxv=100,
                                 h=100, gap=60)), 3.0, {"boom"})
    add(f"The average gains tell the same story. Six months after a crowded long reading, gold was up {crowd['avg_26w']:.1f} percent on average. "
        f"After a washed out reading, just {wash['avg_26w']:.1f} percent.",
        lambda d, t, dur: (title(d, t, "What gold did next (average)"),
                           table(d, t, ["COT zone", "Weeks", "4 weeks", "13 weeks", "26 weeks"],
                                 [[z["zone"], f"{z['weeks']:,}", pct(z["avg_4w"]), pct(z["avg_13w"]), pct(z["avg_26w"])]
                                  for z in (wash, mid, crowd)], widths=[560, 220, 300, 300, 300])))
    add("So in gold, crowded positioning has not been a good sell signal. Strong fund buying usually came with a strong trend, "
        "and trends tend to keep going for a while. That is the opposite of what many trading books say.",
        card("Crowded long ≠ top", "In gold, strong fund buying usually meant a strong trend", "Don't sell just because funds are bullish"),
        3.5, {"boom"})
    add(f"Here is why. Look at five years of gold, and the funds' net position under it. They rise and fall together. "
        f"Week by week, the change in fund positions and gold's move have a correlation of {S['corr_same_week']:.2f}. That is strong.",
        lambda d, t, dur: (title(d, t, "Gold vs hedge funds, 5 years"),
                           R.line_chart(d, [(i, r["gold"]) for i, r in enumerate(rows)], ease(min(1, t / 3)), (200, 300, LW - 120, 590)),
                           R.line_chart(d, [(i, r["mm_net"]) for i, r in enumerate(rows)], ease(min(1, t / 3)), (200, 720, LW - 120, 990),
                                        color=BLUE, fmt=k),
                           d.text((200, 640), "Hedge funds net long", font=F["small"], fill=BLUE)), 4.0)
    add(f"But here is the catch. This week's fund buying tells you almost nothing about next week's gold price. "
        f"That correlation is just {S['corr_next_week']:+.2f}, basically zero. Funds move with the price, not ahead of it. "
        "And remember, the report is already three days old when it comes out.",
        lambda d, t, dur: (title(d, t, "Together, but not ahead"),
                           big_stats(d, t, [(f"{S['corr_same_week']:.2f}", "same week: fund flows and gold move together", UP),
                                            (f"{S['corr_next_week']:+.2f}", "next week: no forecasting power", GREY)])), 3.5, {"boom"})

    # ---- extremes
    chapter("COT extremes in history")
    picks = [x for x in ["2015-11-17", "2017-09-12", "2023-10-10", "2024-03-12"] if x in ex]
    add("Let's look at some real examples, the moments when hedge funds hit an extreme on gold, and what gold did next.",
        lambda d, t, dur: (title(d, t, "When funds hit an extreme"),
                           table(d, t, ["Date", "Zone", "COT index", "Gold", "13 weeks later"],
                                 [[d_nice(ex[x]["date"]), ex[x]["type"], f"{ex[x]['cot_index']:.0f}", money(ex[x]["gold"]),
                                   pct(ex[x]["fwd_13"])] for x in picks],
                                 widths=[540, 400, 260, 260, 300], x0=120,
                                 colors=[[None, None, None, None, UP if ex[x]["fwd_13"] >= 0 else DOWN] for x in picks])), 4.0,
        {"tick"})
    for x in picks:
        e = ex[x]
        word = "had given up on gold" if e["type"] == "Washed out" else "were all in on gold"
        add(f"{d_nice(e['date'])}. Hedge funds {word}, with a COT index of {e['cot_index']:.0f}, and gold at {money(e['gold'])}. "
            f"Thirteen weeks later, gold was {'up' if e['fwd_13'] >= 0 else 'down'} {abs(e['fwd_13']):.1f} percent.",
            card(pct(e["fwd_13"]), f"{e['type']} · {d_nice(e['date'])}", f"COT index {e['cot_index']:.0f} · gold {money(e['gold'])}"),
            3.0, {"boom"})
    add("Two of these worked as a signal, and two did not. That is the honest lesson: extremes are a warning sign, never a guarantee.",
        card("Extremes = warning, not guarantee"))

    # ---- commercials
    chapter("Why banks and miners are always short")
    add(f"Now the other side. Commercials are net short {k(abs(L['comm_net']))} contracts. That sounds scary, but it is normal. "
        "A gold miner sells part of its future production in advance to lock in a price. Refiners hedge the metal in their vaults. "
        "Banks take the other side of the funds' bets.",
        card(f"−{k(abs(L['comm_net']))}", "Commercials' net position (contracts)", "Hedging, not a bet on a crash"), 3.5, {"boom"})
    add(f"In fact, commercials were net short in {comm_short:.1f} percent of all weeks since 2006. And their position is almost a mirror image "
        f"of the hedge funds: a correlation of {mirror:.2f} over five years. So don't read the sign. Watch the change.",
        lambda d, t, dur: (title(d, t, "A mirror image"),
                           big_stats(d, t, [(f"{comm_short:.1f}%", "of weeks commercials were net short", WHITE),
                                            (f"{mirror:.2f}", "correlation with hedge funds (5 years)", DOWN)])))

    # ---- how to use our site
    chapter("How to read the COT report on our website")
    add(f"Now let me show you how to check all of this yourself, every week, for free. Go to {SAY_SITE}. "
        "The top of the page shows gold's price, our market pressure score and the news pulse.",
        phone_l("top", "Open our site", ["Gold price and its change this year", "Market pressure score: 5 signals",
                                         "News pulse: headlines from the last 24 hours"], step="1"), None, {"riser"})
    add("Tap COT in the menu. The first five numbers are the latest report: the funds' net long, this week's change, "
        "the COT index from zero to 100 with its zone, the share of all contracts, and the commercials.",
        phone_l("cot_stats", "Read the 5 numbers", ["Net long: how big the funds' bet is", "Change: are they adding or cutting?",
                                                     "COT index: 0 = most bearish, 100 = most bullish", "Commercials: watch the change"],
                step="2"))
    add("Below that is the chart. Gold on top, the funds' net position below. Green shading marks crowded long weeks, red marks washed out weeks. "
        "On a computer you can point at any week to see the numbers.",
        phone_l("cot_chart", "Check the chart", ["Is fund buying confirming the gold trend?", "Green = crowded long weeks",
                                                 "Red = washed out weeks"], step="3"))
    add("Then the odds table: how gold did 4, 13 and 26 weeks after each zone, over 19 years. "
        "Find today's zone and you know what history says, and how often it was right.",
        phone_l("cot_zones", "Know the odds", ["Find today's COT zone", "See what gold did next, on average",
                                               "And how often gold was higher"], step="4"), 3.5, {"boom"})
    add("And finally the three rules. Read the direction. Check the extreme. And never trade the COT report on its own. "
        "Use it next to the news and the market pressure score. The page updates automatically every Friday after the CFTC release.",
        phone_l("cot_steps", "Use it the right way", ["1. Read the direction", "2. Check the extreme", "3. Never trade it alone"],
                step="5"))

    # ---- lessons + CTA
    chapter("Key lessons")
    add(f"Let's sum up. One: the COT report shows how hedge funds and hedgers are positioned in gold, every Friday. "
        f"Two: today funds are {L['zone'].lower()}, with a COT index of {L['cot_index']:.0f}. "
        "Three: in gold, crowded longs have not been a reliable sell signal. Strong fund buying usually meant a strong trend. "
        "Four: fund flows move with gold, not ahead of it, so use the report to confirm a trend, never on its own.",
        lambda d, t, dur: (title(d, t, "Key lessons"),
                           [paragraph(d, t, x, 270 + i * 165, start=0.4 + i * 0.6, f=F["bodyb"]) for i, x in enumerate(
                               ["COT = weekly picture of who is betting on gold", f"Today: {L['zone'].lower()} (index {L['cot_index']:.0f})",
                                "Crowded long has not been a reliable sell signal", "Use it to confirm a trend, never alone"])]),
        5.0)
    add(f"If this video helped you, please like it, share it with a friend who trades gold, and subscribe to Gold News Pulse. "
        f"Turn on the bell for the weekly COT update. You can check the live COT data every week, free, at {SAY_SITE}. "
        "This is education only, not financial advice. Thanks for watching.",
        cta_long, 4.0, {"chime", "quiet"})
    return scenes, chapters


def build_2027(V):
    S, O, L, banks, sc, st = (V[x] for x in "S O L banks sc st".split())
    gold = R.rows("gold_prices")
    scenes, chapters = [], []

    def chapter(name):
        chapters.append((len(scenes), name))

    def add(text, draw, settle=3.5, cues=None):
        scenes.append((text, draw, settle, cues))

    hi = max(gold, key=lambda r: r["close"])
    chapter("Intro")
    add(f"Gold hit a record of {money(hi['close'])} in {datetime.strptime(hi['date'], '%Y-%m-%d'):%B %Y}. Today it is {money(O['price'])}. "
        "So where will it be in 2027? Seven of the world's biggest banks have just published their forecasts. "
        "In this video we compare all of them, build three scenarios, and show you what to watch.",
        card("Gold in 2027", "7 bank forecasts · 3 scenarios", f"Record {money(hi['close'])} → today {money(O['price'])}"),
        3.5, {"boom", "riser"})
    add("Here is the plan. First, how gold got here. Then what drives gold in 2027. Then every bank forecast, one by one, "
        "including why Goldman Sachs cut its target twice. Then the bear, base and bull cases, the statistics, "
        "and how to follow all of it on our free website.",
        lambda d, t, dur: (title(d, t, "In this video"),
                           [center(d, 290 + i * 100, x, F["h2"], WHITE, fade(t, 0.3 + i * 0.4), width=1700) for i, x in enumerate(
                               ["1  How gold got here", "2  What drives gold in 2027", "3  Seven bank forecasts",
                                "4  Bear, base and bull", "5  What to watch, and where"])]), 5.0, {"tick"})

    chapter("How gold got here")
    first = gold[0]
    add(f"A year ago gold was at {money(first['close'])}. It rallied to a record of {money(hi['close'])} in "
        f"{datetime.strptime(hi['date'], '%Y-%m-%d'):%B}, and since then it has fallen to {money(O['price'])}. "
        f"That is {abs(100 * (O['price'] / hi['close'] - 1)):.0f} percent below the top.",
        lambda d, t, dur: (title(d, t, "Gold, last 12 months"),
                           R.line_chart(d, [(i, r["close"]) for i, r in enumerate(gold)], ease(min(1, t / 3.5)), (200, 300, LW - 120, 950))),
        4.5, {"riser"})
    add(f"Why the fall? Our market pressure score reads {V['m']['score']:+.0f}, {V['m']['label'].lower()}. The trend has turned down, "
        "the dollar and US interest rates have been pushing against gold, and hedge funds have been cutting their bets. "
        f"Their COT index is down at {L['cot_index']:.0f} out of 100.",
        lambda d, t, dur: (title(d, t, "Why gold fell"),
                           big_stats(d, t, [(f"{V['m']['score']:+.0f}", "market pressure score", DOWN),
                                            (f"{L['cot_index']:.0f}/100", "hedge funds' COT index", DOWN),
                                            (pct(V['m']['change_ytd'], 1), "gold this year", DOWN)])), 3.5, {"boom"})

    chapter("What drives gold in 2027")
    add("Four forces will decide 2027. First, the Fed. Higher interest rates make gold, which pays no interest, less attractive. "
        "Second, the US dollar. Gold is priced in dollars, so a strong dollar usually means weaker gold. "
        "Third, central banks, which have been buying gold in record amounts. And fourth, investors, through gold ETFs and futures.",
        lambda d, t, dur: (title(d, t, "4 forces for 2027"),
                           word_stats(d, t, [("Fed", "rates high = bad for gold", GOLD), ("Dollar", "strong dollar = weaker gold", GOLD),
                                            ("Central banks", "steady buyers", GOLD), ("Investors", "ETFs and hedge funds", GOLD)])),
        4.0)

    chapter("Gold in 2027: what the banks expect")
    add(f"Now, the question everyone is asking. Where will gold be in 2027? Gold peaked above 5,300 dollars in January 2026, "
        f"and it has fallen to {money(O['price'])}. Seven big banks have published new forecasts. Here they are.",
        card("Gold in 2027", "What 7 big banks expect", f"Today {money(O['price'])}"), 3.5, {"riser"})
    for i, x in enumerate(banks):
        ch = 100 * (x["value"] / O["price"] - 1)
        lead = ("The most bullish is " if i == 0 else "The most cautious is " if i == len(banks) - 1 else "")
        add(f"{lead}{x['bank']}: {money(x['value'])}, {x['kind'].replace('end-2027', 'by the end of 2027').replace('2027 average', 'as its average for 2027')}. "
            f"That is {abs(ch):.0f} percent {'above' if ch >= 0 else 'below'} today. {x['note']}.",
            card(money(x["value"]), f"{x['bank']} · {x['kind']} · {pct(ch, 1)} from today",
                 f"{x['note']} · reported {d_nice(x['date'])}"), 3.0, {"boom"} if i in (0, len(banks) - 1) else None)
    add("Here they are side by side, against today's price.",
        lambda d, t, dur: (title(d, t, "2027 gold forecasts (USD/oz)", f"today {money(O['price'])}"),
                           hbars(d, t, [(f"{x['bank']} ({x['kind']})", x["value"]) for x in banks], 320, money, color=GOLD,
                                 label_w=700, h=62, gap=26, step=0.4)), 4.5, {"tick"})
    add("Goldman's story is worth a closer look. In early November it cut its end of 2027 target from 5,400 to 4,800 dollars, "
        "and about two weeks later to 4,650. The reason: the Fed may keep interest rates high, which weighs on investor demand. "
        "In its bad case, if gold ETFs sell around 300 tonnes, the target falls to about 4,265.",
        lambda d, t, dur: (title(d, t, "Goldman Sachs cut twice"),
                           big_stats(d, t, [("$5,400", "before November", GREY), ("$4,800", "5 November", (220, 150, 90)),
                                            ("$4,650", "mid-November", DOWN), ("$4,265", "if ETFs sell ~300 t", DOWN)])),
        3.5, {"boom"})
    add(f"The middle of all seven forecasts is {money(O['bank_median'])}, about {O['bank_upside_pct']:.0f} percent above today's price. "
        "Every bank is above today's price. But keep this in mind: a year ago the same banks were even more bullish, and gold still fell. "
        "Bank forecasts are opinions, and they change often.",
        card(money(O["bank_median"]), f"Middle of 7 bank forecasts · {pct(O['bank_upside_pct'], 1)} from today",
             "Banks revise often · forecasts are opinions, not facts"), 3.5, {"boom"})

    # ---- scenarios
    chapter("Gold 2027: bear, base and bull")
    for name, color in (("Bear", DOWN), ("Base", GOLD), ("Bull", UP)):
        s = sc[name]
        add(f"The {name.lower()} case: {money(s['price'])}, {abs(100 * (s['price'] / O['price'] - 1)):.0f} percent "
            f"{'below' if s['price'] < O['price'] else 'above'} today. {s['story']}",
            card(money(s["price"]), f"{name} case · end of 2027 · {pct(100 * (s['price'] / O['price'] - 1), 1)}", s["story"]),
            3.5, {"boom"})
    add(f"We also checked the statistics. If gold moves like it did in any one year since 2006, then a year from now it would sit between "
        f"{money(st['p10'])} and {money(st['p90'])}, eight times out of ten. The middle outcome is {money(st['p50'])}. "
        "That is not a forecast, it is the range of normal.",
        lambda d, t, dur: (title(d, t, "One year from now: the range of normal", "gold's 1-year moves since 2006, applied to today"),
                           big_stats(d, t, [(money(st["p10"]), "1 in 10 years lower", DOWN), (money(st["p50"]), "middle", GOLD),
                                            (money(st["p90"]), "1 in 10 years higher", UP)])), 3.5, {"tick"})

    # ---- what to watch
    chapter("What to watch in 2027")
    add("So what decides which scenario wins? Watch five things. The Fed and interest rates. The US dollar. Central bank gold buying. "
        "Gold ETF flows. And the COT report, to see whether hedge funds are coming back. "
        "All of these are tracked on our site, and the US news calendar shows you when each big release is coming.",
        lambda d, t, dur: (title(d, t, "What to watch in 2027"),
                           [center(d, 280 + i * 110, x, F["h2"], WHITE, fade(t, 0.4 + i * 0.5), width=1700) for i, x in enumerate(
                               ["1  The Fed and interest rates", "2  The US dollar", "3  Central bank buying", "4  Gold ETF flows",
                                "5  The COT report: are funds coming back?"])]), 5.0)

    chapter("Follow it on our website")
    add(f"You can follow all of this on our free website, {SAY_SITE}. Tap 2027 in the menu. "
        "The chart shows every bank target against today's price.",
        phone_l("bankchart", "Every bank target", ["Bars = each bank's 2027 forecast", "Dashed line = today's gold price",
                                                   "Point at a bar for the date and note"], step="1"), None, {"riser"})
    add("Below it are our three scenarios, with the story behind each one, and how far each is from today's price.",
        phone_l("scenarios", "Bear, base, bull", ["Bear: rates stay high, ETFs sell", "Base: the middle bank forecast",
                                                  "Bull: recession fears, weak dollar"], step="2"))
    add("And because forecasts change, the COT section shows you every week whether hedge funds are actually buying gold again. "
        "That is the first sign that a recovery is real.",
        phone_l("cot_stats", "Are funds coming back?", ["COT index rising from low levels", "Net long growing week after week",
                                                         "Confirms or rejects the bull case"], step="3"))

    chapter("Key lessons")
    add(f"Let's sum up. Gold is at {money(O['price'])}, well below its record. Seven big banks see it between {money(O['bank_low'])} "
        f"and {money(O['bank_high'])} in 2027, with a middle of {money(O['bank_median'])}. "
        "Our bear case is lower than today, the bull case much higher. "
        "And the things to watch are the Fed, the dollar, central banks, ETFs, and the COT report.",
        lambda d, t, dur: (title(d, t, "Key lessons"),
                           [paragraph(d, t, x, 270 + i * 165, start=0.4 + i * 0.6, f=F["bodyb"]) for i, x in enumerate(
                               [f"Banks: {money(O['bank_low'])} to {money(O['bank_high'])} in 2027", f"Middle forecast: {money(O['bank_median'])}",
                                f"Our range: bear {money(sc['Bear']['price'])} · bull {money(sc['Bull']['price'])}",
                                "Watch the Fed, the dollar and the COT report"])]), 5.0)
    add(f"If this video helped you, please like it, share it with a friend who follows gold, and subscribe to Gold News Pulse. "
        f"Turn on the bell, and check the live bank forecasts, scenarios and COT data free at {SAY_SITE}. "
        "Bank forecasts are their own views, not ours. This is education only, not financial advice. Thanks for watching.",
        cta_long, 4.0, {"chime", "quiet"})
    return scenes, chapters

def _thumb_base():
    img = Image.new("RGB", (1280, 720), (14, 14, 18))
    d = ImageDraw.Draw(img)
    for y in range(720):
        d.line([(0, y), (1280, y)], fill=(14 + y // 30, 14 + y // 40, 18))
    return img, d


def thumb_cot(path, V):
    img, d = _thumb_base()
    L = V["L"]
    d.text((60, 50), "HEDGE FUNDS", font=R.font(100), fill=(245, 245, 245))
    d.text((60, 165), "vs GOLD", font=R.font(140), fill=GOLD)
    d.text((60, 360), "The COT report explained", font=R.font(50), fill=(245, 245, 245))
    d.text((60, 430), "19 years of data tested", font=R.font(46), fill=(170, 170, 178))
    d.rounded_rectangle([800, 330, 1230, 650], 30, fill=(235, 90, 80))
    t1 = f"{L['cot_index']:.0f}/100"
    d.text((1015 - R.font(110).getlength(t1) / 2, 360), t1, font=R.font(110), fill=(255, 255, 255))
    for i, t2 in enumerate(["COT index", "funds cutting bets"]):
        f = R.font(54 if i == 0 else 34, i == 0)
        d.text((1015 - f.getlength(t2) / 2, 500 + i * 70), t2, font=f, fill=(255, 255, 255))
    img.save(path)


def thumb_2027(path, V):
    img, d = _thumb_base()
    O = V["O"]
    d.text((60, 50), "GOLD IN", font=R.font(110), fill=(245, 245, 245))
    d.text((60, 170), "2027?", font=R.font(170), fill=GOLD)
    d.text((60, 400), "7 big banks' forecasts", font=R.font(50), fill=(245, 245, 245))
    d.text((60, 470), f"Today {money(O['price'])}", font=R.font(46), fill=(170, 170, 178))
    d.rounded_rectangle([780, 330, 1230, 650], 30, fill=(46, 139, 87))
    t1 = money(O["bank_median"])
    d.text((1005 - R.font(110).getlength(t1) / 2, 360), t1, font=R.font(110), fill=(255, 255, 255))
    for i, t2 in enumerate([pct(O["bank_upside_pct"], 0) + "?", "middle bank target"]):
        f = R.font(54 if i == 0 else 34, i == 0)
        d.text((1005 - f.getlength(t2) / 2, 500 + i * 70), t2, font=f, fill=(255, 255, 255))
    img.save(path)


VIDEOS = {"cot": ("cot_report_gold", "COT report for gold", build_cot, thumb_cot),
          "2027": ("gold_2027_outlook", "Gold in 2027", build_2027, thumb_2027)}


def main():
    voice = None if "--no-voice" in sys.argv else "Microsoft David Desktop"
    which = [a for a in sys.argv[1:] if not a.startswith("--")] or list(VIDEOS)
    R.set_canvas(LW, LH, 960)
    V = load_data()
    OUT.mkdir(parents=True, exist_ok=True)
    day = V["O"]["date"]
    for key in which:
        stem, brand, build, thumb = VIDEOS[key]
        scenes, chapters = build(V)
        if "--preview" in sys.argv:
            R.BASE = R.base_image()
            prev = OUT / f"preview_{key}"
            prev.mkdir(exist_ok=True)
            for i, sc in enumerate(scenes):
                img = R.BASE.copy()
                d = ImageDraw.Draw(img)
                R.chrome(d, 10, 100, brand)
                dur = max(4, len(sc[0]) / 15)
                sc[1](d, dur * 0.95, dur)
                img.resize((960, 540)).save(prev / f"{i:02d}.png")
            words = sum(len(s[0].split()) for s in scenes)
            print(f"{key}: {len(scenes)} scenes, {words} words (~{words / 150:.1f} min)")
            continue
        out = OUT / f"{stem}_{day}.mp4"
        timing = R.render_video(scenes, out, brand, voice, burn=False, settle=3.5, cover_at=3.0, sound=True)
        thumb(out.with_name(out.stem + "_thumbnail.png"), V)
        marks = [(R.stamp(timing[i][0], srt=False), name) for i, name in chapters]
        marks[0] = ("0:00", marks[0][1])
        (OUT / f"{stem}_chapters.txt").write_text("\n".join(f"{a} {b}" for a, b in marks), encoding="utf-8")
        print("\n".join(f"{a} {b}" for a, b in marks))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
