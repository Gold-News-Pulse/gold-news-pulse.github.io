"""Makes the long-form YouTube video (16:9, about 20 minutes): "How US news moves gold".

  python video_long.py             -> Documents/GoldNewsPulse-Videos/long/*.mp4 + .srt + thumbnail
  python video_long.py --preview   -> one still per scene, no video (quick layout check)

Uses the same data, voice and drawing helpers as reels.py.
"""
import sys
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

import reels as R
from reels import (DOWN, GOLD, GREY, UP, WHITE, F, center, ease, fade, mix, money, pct, say_pct, short, wrap)

OUT = Path.home() / "Documents" / "GoldNewsPulse-Videos" / "long"
LW, LH = 1920, 1080
BRAND = "How US news moves gold"

ABOUT = {
    "NFP": ("Non-Farm Payrolls counts how many jobs US employers added last month, leaving out farm work. "
            "It is published on the first Friday of most months, at 8:30 in the morning New York time, "
            "together with the unemployment rate.", "Monthly, first Friday", "More jobs than normal counts as strong."),
    "UNEMP": ("The unemployment rate is the share of people who want a job but cannot find one. "
              "It comes out in the same monthly jobs report as payrolls.", "Monthly, with payrolls",
              "Here a lower rate counts as strong."),
    "CPI": ("The Consumer Price Index measures how fast the prices that households pay are rising. "
            "It is the headline inflation number, released around the middle of each month.", "Monthly, mid-month",
            "Higher inflation than normal counts as strong, because it points to higher interest rates."),
    "CORE_CPI": ("Core CPI is the same inflation measure without food and energy, which jump around a lot. "
                 "Markets and the Federal Reserve watch it closely, because it shows the underlying trend.",
                 "Monthly, with CPI", "Higher core inflation counts as strong."),
    "PPI": ("The Producer Price Index measures the prices that businesses get for their goods and services. "
            "It is an early hint of where consumer inflation may go next.", "Monthly, mid-month",
            "Higher producer inflation counts as strong."),
    "RETAIL": ("Retail sales tracks how much Americans spend in shops and online. "
               "It is a quick read on consumer demand, the biggest part of the US economy.", "Monthly, mid-month",
               "Stronger spending counts as strong."),
    "CORE_PCE": ("Core PCE is the Federal Reserve's own favourite inflation gauge, again without food and energy. "
                 "It comes out near the end of each month.", "Monthly, end of month",
                 "Higher core PCE counts as strong."),
    "GDP": ("Gross Domestic Product measures the size of the whole US economy. "
            "The growth rate for each quarter is shown at an annual pace.", "Quarterly, first estimate",
            "Faster growth counts as strong."),
    "CLAIMS": ("Initial jobless claims counts new applications for unemployment benefits. "
               "It comes out every Thursday, so it is the most frequent read on the job market.", "Weekly, Thursdays",
               "Here fewer claims count as strong."),
    "FOMC": ("The FOMC is the Federal Reserve committee that sets US interest rates. It meets eight times a year. "
             "Our data only counts the meetings where the rate actually changed.", "8 meetings a year",
             "A rate hike counts as strong for the dollar."),
}
RELIABILITY = {"strong": "That is the clearest pattern in our whole data set.",
               "moderate": "That is a moderate pattern: real, but with plenty of exceptions.",
               "weak": "That is only a weak pattern, so do not lean on it too much.",
               "no clear link": "In plain words, there is no clear link between the surprise and gold's direction. "
                                "It moves gold, but not in a predictable way."}


# ---------- landscape drawing helpers ----------
def title(d, t, text, sub=None):
    center(d, 120, text, F["h1"], GOLD, fade(t, 0), width=1700)
    if sub:
        center(d, 235, sub, F["body"], GREY, fade(t, 0.2), width=1700)


def paragraph(d, t, text, y, start=0.4, width=1500, f=None, color=WHITE):
    return center(d, y, text, f or F["body"], color, fade(t, start, 0.8), width=width, gap=1.35)


def big_stats(d, t, items, y=430, start=0.3, step=0.4):
    n = len(items)
    for i, (value, label, color) in enumerate(items):
        a = fade(t, start + i * step, 0.6)
        cx = LW * (i + 0.5) / n
        d.text((cx - F["big"].getlength(value) / 2, y), value, font=F["big"], fill=mix(color, a))
        yy = y + 170
        for line in wrap(label, F["small"], LW / n - 60):
            d.text((cx - F["small"].getlength(line) / 2, yy), line, font=F["small"], fill=mix(GREY, a))
            yy += 48


def columns(d, t, items, box, fmt=lambda v: f"{v:+.1f}%", label_every=1, dur=None):
    """Bars up/down from a zero line. items: [(label, value)]"""
    x0, y0, x1, y1 = box
    vmax = max(abs(v) for _, v in items) or 1
    zero = (y0 + y1) / 2
    half = (y1 - y0) / 2 - 50
    n = len(items)
    slot = (x1 - x0) / n
    d.line([(x0, zero), (x1, zero)], fill=(90, 90, 100), width=3)
    for i, (label, v) in enumerate(items):
        a = fade(t, 0.3 + i * 0.08, 0.5)
        h = half * abs(v) / vmax * a
        c = UP if v >= 0 else DOWN
        bx0, bx1 = x0 + i * slot + slot * 0.18, x0 + (i + 1) * slot - slot * 0.18
        if h > 1:
            d.rounded_rectangle([bx0, zero - h if v >= 0 else zero, bx1, zero if v >= 0 else zero + h], 8, fill=mix(c, a))
        val = fmt(v)
        f = F["small"]
        vy = zero - h - 50 if v >= 0 else zero + h + 6
        d.text(((bx0 + bx1) / 2 - f.getlength(val) / 2, vy), val, font=f, fill=mix(c, a))
        if i % label_every == 0:
            ly = y1 + 10
            d.text(((bx0 + bx1) / 2 - f.getlength(label) / 2, ly), label, font=f, fill=mix(GREY, a))


def hbars(d, t, items, y0, fmt, color=None, maxv=None, label_w=520, h=56, gap=22, start=0.3, step=0.15, x0=160):
    maxv = maxv or max(abs(v) for _, v in items) or 1
    for i, (name, v) in enumerate(items):
        a = fade(t, start + i * step, 0.6)
        y = y0 + i * (h + gap)
        d.text((x0, y + 2), name, font=F["body"], fill=mix(WHITE, a))
        full = (LW - x0 - label_w - 300) * abs(v) / maxv
        c = color or (UP if v >= 0 else DOWN)
        bx = x0 + label_w
        if full * a > 2:
            d.rounded_rectangle([bx, y, bx + full * a, y + h], 12, fill=mix(c, a))
        d.text((bx + full * a + 18, y + 2), fmt(v), font=F["bodyb"], fill=mix(c, a))


def card(text1, text2=None, text3=None):
    def draw(d, t, dur):
        center(d, 330, text1, F["big"], GOLD, fade(t, 0), width=1700)
        if text2:
            center(d, 520, text2, F["h2"], WHITE, fade(t, 0.4), width=1600)
        if text3:
            center(d, 660, text3, F["body"], GREY, fade(t, 0.8), width=1500)
    return draw


# ---------- the story ----------
def build(D):
    m, parts, stats, rel = D["m"], D["parts"], D["stats"], D["rel"]
    by_event = {s["event"]: s for s in stats}
    gold = D["gold"]
    now = D["now"]
    scenes, chapters = [], []

    def chapter(name):
        chapters.append((len(scenes), name))

    def add(text, draw, settle=3.5):
        scenes.append((text, draw, settle))

    ytd, score = m["change_ytd"], m["score"]
    bull = sum(r["direction"] == "bullish" for r in D["recent"])
    bear = sum(r["direction"] == "bearish" for r in D["recent"])
    ranked = sorted(stats, key=lambda r: -r["avg_abs_move"])

    # ---- 0. intro
    chapter("Intro")
    add(f"Gold is at {money(m['price'])} an ounce, {'down' if ytd < 0 else 'up'} {say_pct(ytd)} this year. "
        "Every week, a handful of US economic reports can push it up or down in minutes. "
        "In this video we use five years of data to answer one question: which US news really moves gold, and which way?",
        card("How US news moves gold", f"Gold today: {money(m['price'])}  ({pct(ytd)} this year)",
             "5 years of releases · every number from real data"))
    add("Here is the plan. First, where gold stands today. Then its last twelve months. "
        "Then how our market score works. After that, the big part: ten US news releases, one by one, "
        "with how much each moves gold and what it did after strong and weak numbers. "
        "We finish with this week's calendar and the main lessons.",
        lambda d, t, dur: (title(d, t, "In this video"),
                           [center(d, 300 + i * 95, x, F["h2"], WHITE, fade(t, 0.3 + i * 0.35), width=1700) for i, x in enumerate(
                               ["1  Gold today", "2  The last 12 months", "3  How the market score works",
                                "4  Ten US news releases, one by one", "5  This week and the lessons"])]), 4.5)
    add("A quick note on method. For every release, we compare gold's closing price on the day before with its close on the "
        "release day. That is COMEX gold futures. A daily move also includes everything else that happened that day, "
        "so treat these numbers as statistics, not signals. And none of this is financial advice.",
        card("How we measure", "Gold's close before the release → close on release day",
             "Daily moves include other news too · statistics, not signals · not financial advice"))

    # ---- 1. today
    chapter("Gold today")

    def gauge_scene(d, t, dur):
        title(d, t, "Our market score", "from −100 (bearish for gold) to +100 (bullish)")
        x0, x1, y = 260, LW - 260, 620
        seg = (x1 - x0) / 5
        cols = [DOWN, (220, 140, 90), GREY, (150, 200, 120), UP]
        for i, c in enumerate(cols):
            d.rounded_rectangle([x0 + i * seg + 4, y, x0 + (i + 1) * seg - 4, y + 50], 12, fill=mix(c, 0.75))
        v = score * ease(t / 1.6)
        mx = x0 + (x1 - x0) * (v + 100) / 200
        d.polygon([(mx - 30, y - 50), (mx + 30, y - 50), (mx, y - 6)], fill=WHITE)
        center(d, 380, f"{v:+.0f}", F["huge"], WHITE, fade(t, 0.1))
        center(d, 720, m["label"], F["h1"], DOWN if score < 0 else UP if score > 0 else GREY, fade(t, 1.4))

    add(f"Gold closed at {money(m['price'])} on {datetime.strptime(m['as_of'], '%Y-%m-%d').strftime('%#d %B %Y')}. "
        f"That is {say_pct(m['change_20d'])} {'lower' if m['change_20d'] < 0 else 'higher'} than four weeks ago, "
        f"{say_pct(ytd)} {'down' if ytd < 0 else 'up'} this year, and {say_pct(m['change_1y'])} "
        f"{'down' if m['change_1y'] < 0 else 'up'} over twelve months.",
        lambda d, t, dur: (title(d, t, "Gold today"),
                           big_stats(d, t, [(money(m["price"]), "price per ounce", WHITE),
                                            (pct(m["change_20d"]), "last 4 weeks", UP if m["change_20d"] >= 0 else DOWN),
                                            (pct(ytd), "this year", UP if ytd >= 0 else DOWN),
                                            (pct(m["change_1y"]), "12 months", UP if m["change_1y"] >= 0 else DOWN)])))
    add(f"Our market score sums up five signals. Right now it reads "
        f"{'minus ' if score < 0 else 'plus ' if score > 0 else ''}{abs(score):.0f}, which is {R.mood(score)}.",
        gauge_scene)
    turning = (bull > bear and score < 0) or (bear > bull and score > 0)
    add((f"But the headlines tell a different story. In the last 24 hours we found {bull} news headlines that read bullish for gold, "
         f"and {bear} that read bearish. When the market and the news disagree like this, it is worth watching closely."
         if turning else f"In the last 24 hours we found {bull} headlines that read bullish for gold, and {bear} bearish."),
        lambda d, t, dur: (title(d, t, "Headlines in the last 24 hours"),
                           big_stats(d, t, [(str(bull), "bullish for gold", UP), (str(bear), "bearish for gold", DOWN)], y=400),
                           center(d, 760, "News vs market: they disagree" if turning else "", F["h2"], WHITE, fade(t, 1.2))))

    # ---- 2. year
    chapter("Gold's last 12 months")
    pts = [(r["date"], r["close"]) for r in gold]
    n = len(pts)
    pk = max(range(n), key=lambda i: pts[i][1])
    lo = min(range(n), key=lambda i: pts[i][1])
    start, end = pts[0][1], pts[-1][1]
    nd = lambda s: datetime.strptime(s, "%Y-%m-%d").strftime("%#d %B")
    box = (200, 330, LW - 120, 930)

    def year_draw(frac_from, frac_to, marks_fn):
        def draw(d, t, dur):
            frac = frac_from + (frac_to - frac_from) * ease(t / (dur * 0.8))
            i = max(1, int(n * frac) - 1)
            title(d, t, f"Gold: {money(pts[i][1])}", datetime.strptime(pts[i][0], "%Y-%m-%d").strftime("%#d %B %Y"))
            R.line_chart(d, pts, frac, box, marks=marks_fn(t, dur))
        return draw

    add(f"Let's rewind twelve months. On {nd(pts[0][0])} {pts[0][0][:4]}, gold was at {money(start)}. "
        f"It then climbed fast, to a high of {money(pts[pk][1])} on {nd(pts[pk][0])}.",
        year_draw(0.02, (pk + 1) / n, lambda t, dur: [(pk, f"High {money(pts[pk][1])}", UP, fade(t, dur * 0.8))]), None)
    add(f"From that peak it slid. The low of the year was {money(pts[lo][1])} on {nd(pts[lo][0])}, "
        f"and today it sits at {money(end)}, {say_pct((end / pts[pk][1] - 1) * 100)} below the high.",
        year_draw((pk + 1) / n, 1, lambda t, dur: [(pk, f"High {money(pts[pk][1])}", UP, 1),
                                                  (lo, f"Low {money(pts[lo][1])}", DOWN, fade(t, dur * 0.8))]), None)
    months = OrderedDict()
    for dte, c in pts:
        months[dte[:7]] = c
    keys = list(months)
    mret = [(datetime.strptime(k, "%Y-%m").strftime("%b"), (months[k] / months[keys[i - 1]] - 1) * 100)
            for i, k in enumerate(keys) if i > 0]
    best = max(mret, key=lambda x: x[1])
    worst = min(mret, key=lambda x: x[1])
    ups = sum(v > 0 for _, v in mret)
    add(f"Month by month, gold rose in {ups} of the last {len(mret)} months. The best month was {best[0]}, "
        f"up {say_pct(best[1])}. The worst was {worst[0]}, down {say_pct(worst[1])}. "
        "The last bar is the current month so far.",
        lambda d, t, dur: (title(d, t, "Gold's monthly change"), columns(d, t, mret, (160, 330, LW - 160, 900))), 4.0)

    # ---- 3. score
    chapter("How the market score works")
    add("Before we get to the news, here is the basic idea. Gold pays no interest. So when US interest rates rise, "
        "holding gold costs more in missed interest, and it tends to fall. Gold is also priced in dollars, "
        "so a stronger dollar makes it more expensive for buyers abroad. "
        "Strong US data usually pushes both the dollar and interest rates up. That is why strong numbers are often bad for gold, "
        "and weak numbers often good for it.",
        lambda d, t, dur: (title(d, t, "Why US news matters for gold"),
                           [center(d, 330 + i * 120, x, F["h2"], c, fade(t, 0.4 + i * 1.6), width=1700) for i, (x, c) in enumerate(
                               [("Gold pays no interest", WHITE), ("Higher US rates → gold less attractive", DOWN),
                                ("Stronger dollar → gold dearer abroad", DOWN), ("Strong US data → often bad for gold", GOLD),
                                ("Weak US data → often good for gold", UP)])]), 8.0)
    pmap = {p["key"]: p for p in parts}
    expl = {
        "trend": (f"First, the trend, worth up to 30 points. We check if gold is above its average price of the last 50 days, "
                  f"now {money(m['sma50'])}, and of the last 200 days, now {money(m['sma200'])}. "
                  f"At {money(m['price'])}, gold is {'above' if m['price'] > m['sma50'] else 'below'} the first and "
                  f"{'above' if m['price'] > m['sma200'] else 'below'} the second.",
                  [(money(m["price"]), "price", WHITE), (money(m["sma50"]), "50-day average", GREY),
                   (money(m["sma200"]), "200-day average", GREY)]),
        "momentum": (f"Second, momentum, worth up to 20 points. Over the last 20 trading days gold moved {pct(m['change_20d'])}.",
                     [(pct(m["change_20d"]), "gold, last 20 days", UP if m["change_20d"] >= 0 else DOWN)]),
        "dollar": (f"Third, the US dollar index, worth up to 20 points. A weaker dollar helps gold. "
                   f"Over 20 days the dollar moved {pct(m['dxy_20d'])}.",
                   [(pct(m["dxy_20d"]), "US dollar index, 20 days", DOWN if m["dxy_20d"] > 0 else UP)]),
        "yields": (f"Fourth, the ten-year US Treasury yield, also up to 20 points. Falling yields help gold. "
                   f"It changed by {m['y10_change_20d']:+.2f} percentage points in 20 days.",
                   [(f"{m['y10_change_20d']:+.2f} pts", "10-year yield, 20 days", DOWN if m["y10_change_20d"] > 0 else UP)]),
        "data": ("Fifth, recent US data, up to 20 points. We take every release of the last 30 days, see how far it was from normal, "
                 "and weigh it by how gold has usually reacted to that release.", []),
    }
    for key, (text, stats_items) in expl.items():
        p = pmap.get(key)
        if not p:
            continue
        side = "pulling gold down" if p["points"] < 0 else "pushing gold up" if p["points"] > 0 else "neutral"
        say = text + f" Score: {'minus ' if p['points'] < 0 else ''}{abs(p['points']):.0f} out of {p['max']}, {side}."

        def draw(d, t, dur, p=p, stats_items=stats_items, key=key):
            title(d, t, R.SIGNAL.get(key, key), f"up to {p['max']} points")
            if stats_items:
                big_stats(d, t, stats_items, y=330)
            x0, x1, y = 360, LW - 360, 760
            mid = (x0 + x1) / 2
            d.rounded_rectangle([x0, y, x1, y + 60], 16, fill=(40, 40, 48))
            a = ease((t - 1.0) / 1.0)
            w = (x1 - mid) * p["points"] / p["max"] * a
            c = UP if p["points"] >= 0 else DOWN
            if abs(w) > 2:
                d.rounded_rectangle([min(mid, mid + w), y, max(mid, mid + w), y + 60], 16, fill=c)
            d.line([(mid, y - 20), (mid, y + 80)], fill=WHITE, width=4)
            center(d, 860, f"{p['points']:+.0f} of {p['max']}", F["h2"], c, fade(t, 1.6))
        add(say, draw, 3.5)
    add(f"Add the five together and you get today's score of {score:+.0f}. Now, the main part: the news itself.",
        lambda d, t, dur: (title(d, t, "Five signals, one score"),
                           hbars(d, t, [(R.SIGNAL.get(p["key"], p["key"]), p["points"]) for p in parts], 330,
                                 fmt=lambda v: f"{v:+.0f}", maxv=30),
                           center(d, 780, f"Total: {score:+.0f}", F["h1"], DOWN if score < 0 else UP, fade(t, 1.5))))

    # ---- 4. ten releases
    chapter("Which US news moves gold most")
    add(f"Here are all ten releases, ranked by how much gold usually moves on the day, in either direction. "
        f"{short(ranked[0]['name'])} and {short(ranked[1]['name'])} lead, at about {ranked[0]['avg_abs_move']:.1f} percent. "
        f"The Fed's rate decisions come last here, because our data only includes meetings where rates changed, and markets "
        "usually see those coming. Now let's go through them one by one, starting from the top.",
        lambda d, t, dur: (title(d, t, "Average gold move on release day", "last 5 years, up or down"),
                           hbars(d, t, [(short(r["name"]), r["avg_abs_move"]) for r in ranked], 330,
                                 fmt=lambda v: f"{v:.2f}%", color=GOLD, h=46, gap=12, step=0.12)), 3.5)

    for rank_i, s in enumerate(ranked, 1):
        ev = s["event"]
        about, when, strong_rule = ABOUT.get(ev, ("", "", ""))
        nm = short(s["name"])
        chapter(f"{rank_i}. {nm}")
        hist = [r for r in rel if r["event"] == ev and r["gold_1d"] is not None]
        hist.sort(key=lambda r: r["release_date"])
        biggest = max(hist, key=lambda r: abs(r["gold_1d"])) if hist else None
        add(f"Number {rank_i}: {nm}. {about} {strong_rule}",
            lambda d, t, dur, nm=nm, about=about, when=when, rank_i=rank_i: (
                center(d, 150, f"#{rank_i}", F["h2"], GREY, fade(t, 0)),
                center(d, 250, nm, F["big"], GOLD, fade(t, 0.1), width=1700),
                paragraph(d, t, about, 480, 0.6, 1500),
                center(d, 880, when, F["h2"], WHITE, fade(t, 1.2))), 4.0)
        ly = s["last_year_avg_abs"]
        trend = ("bigger" if ly and ly > s["avg_abs_move"] * 1.1 else "smaller" if ly and ly < s["avg_abs_move"] * 0.9 else "about the same")
        say2 = (f"We have {s['n']} releases of {nm} in five years. On a typical release day gold moved {s['avg_abs_move']:.2f} percent, "
                f"up or down. Over the last twelve months the moves were {trend}, at {ly:.2f} percent. ") if ly else \
               (f"We have {s['n']} releases of {nm} in five years. On a typical release day gold moved {s['avg_abs_move']:.2f} percent. ")
        if biggest:
            say2 += (f"The biggest move came on {datetime.strptime(biggest['release_date'], '%Y-%m-%d').strftime('%#d %B %Y')}: "
                     f"gold {'up' if biggest['gold_1d'] >= 0 else 'down'} {abs(biggest['gold_1d']):.1f} percent.")
        add(say2, lambda d, t, dur, s=s, nm=nm, biggest=biggest: (
            title(d, t, nm, "how much gold moves on release day"),
            big_stats(d, t, [(str(s["n"]), "releases in 5 years", WHITE), (f"{s['avg_abs_move']:.2f}%", "usual move, 5 years", GOLD),
                             (f"{s['last_year_avg_abs']:.2f}%" if s["last_year_avg_abs"] else "–", "usual move, last 12 months", GOLD),
                             (pct(biggest["gold_1d"]) if biggest else "–",
                              "biggest day" + (f", {datetime.strptime(biggest['release_date'], '%Y-%m-%d').strftime('%b %Y')}" if biggest else ""),
                              UP if biggest and biggest["gold_1d"] >= 0 else DOWN)], y=420)), 3.5)
        bp, mp = s["beat_p_down"], s["miss_p_up"]
        say3 = ""
        if s["beat_n"]:
            say3 += (f"When {nm} came in stronger than normal, which happened {s['beat_n']} times, gold fell on the day "
                     f"{bp:.0f} percent of the time, with an average move of {s['beat_avg']:+.2f} percent. ")
        if s["miss_n"]:
            say3 += (f"When it came in weaker than normal, {s['miss_n']} times, gold rose {mp:.0f} percent of the time, "
                     f"average {s['miss_avg']:+.2f} percent. ")
        say3 += RELIABILITY.get(s["reliability"], "")
        if s["beat_n"] and s["beat_n"] < 5:
            say3 += f" Keep in mind that {s['beat_n']} strong readings is a very small sample."

        def sw(d, t, dur, s=s, nm=nm):
            title(d, t, f"{nm}: strong vs weak data", "what gold did on the day")
            for i, (head, n_, p_, avg, verb, c) in enumerate([
                    ("Stronger than normal", s["beat_n"], s["beat_p_down"], s["beat_avg"], "gold fell", DOWN),
                    ("Weaker than normal", s["miss_n"], s["miss_p_up"], s["miss_avg"], "gold rose", UP)]):
                a = fade(t, 0.4 + i * 1.2, 0.6)
                cx = LW * (0.27 + 0.46 * i)
                for yy, txt, f, col in [(340, head, F["h2"], WHITE),
                                        (430, f"{p_:.0f}%" if n_ else "–", F["huge"], c),
                                        (650, f"of the time {verb}", F["body"], c),
                                        (730, f"{n_} times · average {avg:+.2f}%" if n_ else "no cases", F["small"], GREY)]:
                    d.text((cx - f.getlength(txt) / 2, yy), txt, font=f, fill=mix(col, a))
            center(d, 850, f"Pattern: {s['reliability']}", F["h2"], GOLD, fade(t, 2.2))
        add(say3, sw, 3.5)
        last = hist[-12:]
        if last:
            ups = sum(r["gold_1d"] > 0 for r in last)
            lr = last[-1]
            fmt_label = "%d %b" if ev == "CLAIMS" else "%b %y"
            items = [(datetime.strptime(r["release_date"], "%Y-%m-%d").strftime(fmt_label).lstrip("0"), r["gold_1d"]) for r in last]
            twin = {"NFP": "UNEMP", "UNEMP": "NFP"}.get(ev)
            same = (" These are the same days as the unemployment rate, because both come out in one report."
                    if ev == "NFP" else " These are the same days as payrolls, because both come out in one report."
                    if ev == "UNEMP" else "") if twin and any(c[1].endswith(short(by_event[twin]["name"])) for c in chapters[:-1]) else ""
            add(f"Here are the last {len(last)} releases. Gold rose on {ups} of those days and fell on {len(last) - ups}. "
                f"The most recent one was on {datetime.strptime(lr['release_date'], '%Y-%m-%d').strftime('%#d %B %Y')}, "
                f"when gold {'rose' if lr['gold_1d'] >= 0 else 'fell'} {abs(lr['gold_1d']):.1f} percent.{same}",
                lambda d, t, dur, items=items, nm=nm: (title(d, t, f"{nm}: the last {len(items)} releases", "gold's move on each release day"),
                                                     columns(d, t, items, (140, 330, LW - 140, 880))), 3.0)

    # ---- 5. this week + news
    chapter("This week and the news mood")
    wk = D["week"]

    def week_draw(d, t, dur):
        title(d, t, "This week's US calendar", "Pakistan time · forecast and previous reading")
        hdr = [("When", 120), ("News", 520), ("Impact", 1180), ("Forecast", 1400), ("Previous", 1630)]
        for txt, x in hdr:
            d.text((x, 320), txt, font=F["small"], fill=GOLD)
        for i, r in enumerate(wk[:9]):
            a = fade(t, 0.3 + i * 0.2, 0.5)
            y = 380 + i * 64
            c = WHITE if r["impact"] == "High" else GREY
            for txt, x in [(r["when_pkt"], 120), (r["title"][:34], 520), (r["impact"], 1180),
                           (r["forecast"] or "–", 1400), (r["previous"] or "–", 1630)]:
                d.text((x, y), str(txt), font=F["small"], fill=mix(c, a))

    highs = [r["title"] for r in wk if r["impact"] == "High"]
    add(f"Here is this week's US calendar, in Pakistan time. There were {len(wk)} releases, "
        f"{len(highs)} of them high impact: {R.listing(highs)}." if highs else
        f"Here is this week's US calendar, in Pakistan time, with {len(wk)} releases.", week_draw, 3.0)
    from collections import Counter
    week_news = [r for r in R.rows("news") if r.get("relevant")]
    cats = Counter(r["category"] for r in week_news if r["category"] != "Other").most_common(6)
    dirs = Counter(r["direction"] for r in week_news)
    add(f"And here is what the news has been about over the last few days. We tracked {len(week_news)} headlines related to gold. "
        f"{dirs.get('bullish', 0)} read bullish, {dirs.get('bearish', 0)} bearish, and the rest neutral. "
        f"The biggest themes were {R.listing([c for c, _ in cats[:3]]).lower()}.",
        lambda d, t, dur: (title(d, t, "What the news is about", f"{len(week_news)} gold-related headlines"),
                           hbars(d, t, [(c, v) for c, v in cats], 330, fmt=lambda v: f"{v:.0f}", color=GOLD, h=56, gap=26)), 3.5)

    # ---- 6. lessons
    chapter("Key lessons")
    sure = max((r for r in stats if (r["beat_n"] or 0) >= 8), key=lambda r: (r["beat_p_down"] + r["miss_p_up"]) / 2)
    add(f"So, what did we learn? One: the monthly jobs report and inflation numbers move gold the most, about one percent on a typical day. "
        f"Two: the direction is much less reliable than the size. The clearest pattern is {short(sure['name'])}: "
        f"after strong readings gold fell {sure['beat_p_down']:.0f} percent of the time, and after weak readings it rose "
        f"{sure['miss_p_up']:.0f} percent of the time. Three: many famous releases, like payrolls, move gold a lot but in no clear direction. "
        "So expect volatility on those days, rather than betting on a direction.",
        lambda d, t, dur: (title(d, t, "Three lessons"),
                           [center(d, 340 + i * 160, x, F["h2"], c, fade(t, 0.5 + i * 3.0), width=1700) for i, (x, c) in enumerate(
                               [("1. Jobs and inflation reports move gold most (~1% a day)", WHITE),
                                (f"2. Direction is less reliable than size; best: {short(sure['name'])}", GOLD),
                                ("3. Big releases = expect volatility, not a sure direction", WHITE)])]), 10.0)
    add("Our website updates these numbers every three hours, with live headlines and this week's calendar. "
        "The link is in the description. If this helped, like the video and subscribe for the daily gold pulse. "
        "Remember, this is education, not financial advice. Thanks for watching.",
        card("Thanks for watching", R.SITE, "Live data every 3 hours · subscribe for the daily gold pulse · not financial advice"))
    return scenes, chapters


def thumbnail(D, path):
    img = Image.new("RGB", (1280, 720), (14, 14, 18))
    d = ImageDraw.Draw(img)
    for y in range(720):
        d.line([(0, y), (1280, y)], fill=(14 + y // 30, 14 + y // 40, 18))
    f1, f2, f3 = R.font(118), R.font(150), R.font(54)
    d.text((60, 60), "WHAT MOVES", font=f1, fill=(245, 245, 245))
    d.text((60, 190), "GOLD?", font=f2, fill=GOLD)
    stats = sorted(D["stats"], key=lambda r: -r["avg_abs_move"])
    big = max((r for r in D["rel"] if r["gold_1d"] is not None), key=lambda r: abs(r["gold_1d"]))
    d.text((60, 400), "10 US news releases", font=f3, fill=(245, 245, 245))
    d.text((60, 470), "5 years of data", font=f3, fill=(170, 170, 178))
    d.rounded_rectangle([760, 380, 1220, 640], 30, fill=(235, 90, 80))
    t1 = pct(big["gold_1d"])
    d.text((990 - R.font(130).getlength(t1) / 2, 400), t1, font=R.font(130), fill=(255, 255, 255))
    t2 = f"on {short(big['name'])} day"
    d.text((990 - R.font(46).getlength(t2) / 2, 560), t2, font=R.font(46), fill=(255, 255, 255))
    img.save(path)


def main():
    voice = None if "--no-voice" in sys.argv else ("Microsoft Zira Desktop" if "--zira" in sys.argv else "Microsoft David Desktop")
    R.set_canvas(LW, LH, 960)
    D = R.load()
    scenes, chapters = build(D)
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = f"{D['now']:%Y-%m-%d}"
    if "--preview" in sys.argv:
        R.BASE = R.base_image()
        prev = OUT / "preview"
        prev.mkdir(exist_ok=True)
        for i, (text, draw, *_ ) in enumerate(scenes):
            img = R.BASE.copy()
            d = ImageDraw.Draw(img)
            R.chrome(d, 10, 100, BRAND)
            dur = max(4, len(text) / 15)
            draw(d, dur * 0.95, dur)
            img.resize((960, 540)).save(prev / f"{i:02d}.png")
        words = sum(len(s[0].split()) for s in scenes)
        print(f"{len(scenes)} scenes, {words} words (~{words / 150:.0f} min)")
        return
    out = OUT / f"how_us_news_moves_gold_{stamp}.mp4"
    timing = R.render_video(scenes, out, BRAND, voice, burn=False, settle=3.5, cover_at=3.0)
    thumbnail(D, out.with_name(out.stem + "_thumbnail.png"))
    marks = [(R.stamp(timing[i][0], srt=False), name) for i, name in chapters]
    marks[0] = ("0:00", marks[0][1])
    (OUT / "chapters.txt").write_text("\n".join(f"{a} {b}" for a, b in marks), encoding="utf-8")
    print("\n".join(f"{a} {b}" for a, b in marks))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
