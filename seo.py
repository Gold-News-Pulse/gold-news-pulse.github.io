"""Writes YouTube titles, descriptions, tags and caption files for the reels and the long video.

  python seo.py   -> Documents/GoldNewsPulse-Videos/youtube_metadata.json and SEO.txt
"""
import json
import sys
from datetime import datetime

import reels as R

ROOT = R.OUT.parent
LINK = f"https://{R.SITE}"
DISCLAIMER = ("For education only. Not financial advice. Past reactions do not guarantee future moves. "
              "Narration uses a computer voice. Data: COMEX gold futures (Yahoo Finance), FRED/ALFRED, ForexFactory, "
              "Google News, GDELT, Federal Reserve.")
BASE_TAGS = ["gold price", "gold", "xauusd", "gold forecast", "gold analysis", "gold trading", "gold news",
             "us economic news", "forex", "fed interest rates", "us dollar"]


def fit_tags(tags, limit=480):  # YouTube allows 500 characters of tags
    out, n = [], 0
    for t in dict.fromkeys(tags):
        if n + len(t) + 2 > limit:
            break
        out.append(t)
        n += len(t) + 2
    return out


def main():
    D = R.load()
    m = R.load()["m"]
    day = f"{D['now']:%#d %b %Y}"
    stats = sorted(D["stats"], key=lambda r: -r["avg_abs_move"])
    big = max((r for r in D["rel"] if r["gold_1d"] is not None), key=lambda r: abs(r["gold_1d"]))
    videos = []

    long_dir = ROOT / "long"
    long_mp4 = sorted(long_dir.glob("how_us_news_moves_gold_*.mp4"))
    if long_mp4:
        mp4 = long_mp4[-1]
        chapters = (long_dir / "chapters.txt").read_text(encoding="utf-8").strip()
        desc = "\n".join([
            "Which US economic news really moves the gold price, and in which direction? We tested 10 major US releases "
            "(NFP, unemployment, CPI, core CPI, PPI, retail sales, core PCE, GDP, jobless claims and Fed rate decisions) "
            "against 5 years of gold price data.",
            "",
            f"Gold today: {R.money(m['price'])} ({R.pct(m['change_ytd'])} this year). Our market score: {m['score']:+.0f} ({m['label']}).",
            f"Biggest move on a news day: {R.pct(big['gold_1d'])} on {R.short(big['name'])} day "
            f"({datetime.strptime(big['release_date'], '%Y-%m-%d'):%#d %b %Y}).",
            "",
            "You'll learn:",
            "• How much gold usually moves on each US release day",
            "• What gold did after stronger and weaker than normal data",
            "• Why strong US data is often bad for gold (dollar and interest rates)",
            "• How our 5-signal gold market score works",
            "",
            "CHAPTERS",
            chapters,
            "",
            f"📊 Live gold dashboard, updated every 3 hours: {LINK}",
            "",
            DISCLAIMER,
            "",
            "#gold #xauusd #goldprice",
        ])
        videos.append({
            "file": str(mp4), "thumbnail": str(mp4.with_name(mp4.stem + "_thumbnail.png")), "captions": str(mp4.with_suffix(".srt")),
            "kind": "long",
            "title": f"Gold {'Fell' if big['gold_1d'] < 0 else 'Jumped'} {R.pct(big['gold_1d']).lstrip('-+')} in ONE Day: Which US News Really Moves Gold? (NFP, CPI, Fed Tested)",
            "description": desc,
            "tags": fit_tags(BASE_TAGS + ["what moves gold", "nfp gold", "cpi gold", "gold and inflation", "non farm payrolls",
                                          "how news affects gold", "gold price prediction", "fomc gold", "ppi", "core pce",
                                          "jobless claims", "gold explained", f"gold {D['now']:%Y}", "trading news"]),
            "category": "Education", "language": "English", "made_for_kids": False,
        })

    reel_meta = {
        "today": (f"Gold just hit {R.money(m['price'])}: why the market says {m['label'].lower()} 🟡 #shorts",
                  f"Gold today ({day}): {R.money(m['price'])}, {R.pct(m['change_ytd'])} this year. Our 5-signal market score "
                  f"reads {m['score']:+.0f}, but the latest headlines tell a different story."),
        "movers": ("Which US news moves gold the most? 5 years of data 📊 #shorts",
                   f"We ranked 10 US news releases by how much they move gold. {R.short(stats[0]['name'])} and "
                   f"{R.short(stats[1]['name'])} lead, and the biggest move came on {R.short(big['name'])} day: {R.pct(big['gold_1d'])}."),
        "year": ("Gold's last 12 months in 30 seconds 📈 #shorts",
                 f"Gold's year in one chart: from {R.money(D['gold'][0]['close'])} to a high of "
                 f"{R.money(max(r['close'] for r in D['gold']))}, now {R.money(m['price'])}. Plus the biggest US news days."),
    }
    for mp4 in sorted(R.OUT.glob("gold_*.mp4")):
        key = mp4.stem.split("_")[1]
        if key not in reel_meta:
            continue
        title, lead = reel_meta[key]
        videos.append({
            "file": str(mp4), "thumbnail": None, "captions": str(mp4.with_suffix(".srt")), "kind": "short",
            "title": title,
            "description": "\n".join([lead, "", f"📊 Live gold dashboard: {LINK}", "Full 18-minute breakdown on the channel.", "",
                                      DISCLAIMER, "", "#gold #xauusd #shorts"]),
            "tags": fit_tags(BASE_TAGS + ["shorts", "gold shorts", "gold today", "gold price today", "nfp", "cpi"]),
            "category": "Education", "language": "English", "made_for_kids": False,
        })

    (ROOT / "youtube_metadata.json").write_text(json.dumps(videos, indent=2, ensure_ascii=False), encoding="utf-8")
    txt = []
    for v in videos:
        txt += [f"FILE: {v['file']}", f"TITLE: {v['title']}", "DESCRIPTION:", v["description"], "",
                "TAGS: " + ", ".join(v["tags"]), f"CAPTIONS: {v['captions']}",
                f"THUMBNAIL: {v['thumbnail'] or '(pick a frame in YouTube)'}", "Category: Education · Not made for kids", "", "=" * 60, ""]
    (ROOT / "SEO.txt").write_text("\n".join(txt), encoding="utf-8")
    print(f"{len(videos)} videos -> {ROOT / 'youtube_metadata.json'}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
