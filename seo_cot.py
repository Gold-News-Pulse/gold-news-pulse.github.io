"""YouTube titles, descriptions and tags for the 12 COT / 2027 reels and the 2 long videos.

  python seo_cot.py -> Documents/GoldNewsPulse-Videos/youtube_metadata_cot.json and SEO_COT.txt
"""
import json
from pathlib import Path
import sys

import config
import cot
import reels as R

ROOT = R.OUT.parent
LINK = f"https://{R.SITE}"
DATA = Path(__file__).parent / "site" / "data"
DISCLAIMER = ("For education only. Not financial advice. Bank forecasts are the banks' own published views "
              "(as reported, dated), not ours, and they change often. Past patterns do not guarantee future moves. "
              "Narration uses a computer voice. Data: CFTC Commitments of Traders (disaggregated, COMEX gold), "
              "COMEX gold futures via Yahoo Finance.")
COT_TAGS = ["cot report", "commitments of traders", "cot report gold", "gold cot", "cftc", "hedge funds gold",
            "managed money", "gold positioning", "gold price", "gold", "xauusd", "gold analysis", "gold trading",
            "cot index", "smart money gold"]
Y27_TAGS = ["gold 2027", "gold forecast 2027", "gold price prediction 2027", "goldman sachs gold", "gold price forecast",
            "bank gold forecasts", "morgan stanley gold", "jp morgan gold", "ubs gold", "gold outlook", "gold price",
            "gold", "xauusd", "gold analysis", "gold investment"]
HASH_COT = "#gold #cotreport #xauusd"
HASH_27 = "#gold #gold2027 #goldforecast"


def fit_tags(tags, limit=480):
    out, n = [], 0
    for t in dict.fromkeys(tags):
        if n + len(t) + 2 > limit:
            break
        out.append(t)
        n += len(t) + 2
    return out


def money(v):
    return f"${v:,.0f}"


def main():
    S = json.loads((DATA / "cot_summary.json").read_text(encoding="utf-8"))
    O = json.loads((DATA / "outlook.json").read_text(encoding="utf-8"))
    L = S["latest"]
    B = {b["bank"]: b for b in O["banks"]}
    sc = {s["name"]: s for s in O["scenarios"]}
    gs = B["Goldman Sachs"]
    crowd, wash = (next(b for b in S["buckets"] if b["zone"].startswith(z)) for z in ("Crowded", "Washed"))
    day = O["date"]
    price = money(O["price"])
    ix = round(L["cot_index"])
    reel_dir = ROOT / "reels_cot"
    c = cot.build_frame()
    rec_hi, rec_lo = int(c["mm_net"].max()), int(c["mm_net"].min())
    d_hi, d_lo = c["mm_net"].idxmax(), c["mm_net"].idxmin()
    sources = "\n".join(f"• {u}" for u in O.get("sources", []))

    def foot(topic, hashtags, extra=""):
        return "\n".join([
            "",
            f"👉 {topic[0].upper() + topic[1:]} free on our website: {LINK}",
            extra,
            "👍 Like, share and subscribe to Gold News Pulse for the weekly COT update.",
            "",
            DISCLAIMER,
            "",
            hashtags + " #shorts",
        ]).replace("\n\n\n", "\n\n")

    reels = {
        "cot_explained": (
            "The Report That Shows Who REALLY Moves Gold 🕵️ (COT Explained)",
            f"Every Friday the CFTC shows who is betting on gold: hedge funds, commercials and others. "
            f"Hedge funds are net long {L['mm_net']:,} contracts right now.",
            "the live COT data", COT_TAGS + ["what is cot report", "cot report explained"], HASH_COT),
        "cot_this_week": (
            f"🚨 Hedge Funds Just DUMPED {abs(L['mm_net_change']):,} Gold Contracts! What Now?",
            f"Latest COT report ({L['date']}): hedge funds net long {L['mm_net']:,} contracts, "
            f"change {L['mm_net_change']:+,} this week. COT index {ix}/100: {L['zone'].lower()}.",
            "This week's COT numbers", COT_TAGS + ["cot report this week", "gold weekly"], HASH_COT),
        "cot_index": (
            f"Gold's Hedge Fund Gauge Just Hit {ix}/100 ⚠️ (COT Index)",
            "The COT index puts hedge fund positioning on a 0 to 100 scale against the last 3 years. "
            "80+ is crowded long, below 20 is washed out.",
            "The live COT index", COT_TAGS + ["cot index explained"], HASH_COT),
        "cot_myth": (
            "\"Everyone Is Long, SELL Gold!\" ❌ 19 Years of Data PROVE This Wrong",
            f"We tested {S['weeks']:,} weeks since {S['since'][:4]}. When hedge funds were crowded long, gold was higher "
            f"13 weeks later {crowd['up_13w']:.0f}% of the time, vs {wash['up_13w']:.0f}% when washed out.",
            "The full test", COT_TAGS + ["contrarian trading", "gold myth"], HASH_COT),
        "cot_together": (
            "Can Hedge Funds Predict Gold? The Answer SHOCKED Me 😳",
            f"Fund flows and gold move together the same week (correlation {S['corr_same_week']:.2f}) "
            f"but say almost nothing about next week ({S['corr_next_week']:+.2f}).",
            "The gold vs hedge funds chart", COT_TAGS + ["gold correlation"], HASH_COT),
        "cot_commercials": (
            "Why Banks Are ALWAYS Betting AGAINST Gold 🏦 (The Real Reason)",
            f"Commercials (miners, refiners, bank swap dealers) are net short {abs(L['comm_net']):,} contracts. "
            "It is hedging, not a bet on a crash.",
            "The commercials' position", COT_TAGS + ["gold miners hedging", "swap dealers"], HASH_COT),
        "cot_howto": (
            "Read Gold Like the PROS in 5 Steps 🔥 (Free COT Tool)",
            "Step by step: net position, weekly change, COT index and the odds table, all on our free website.",
            "Try it yourself", COT_TAGS + ["how to read cot report", "cot report tutorial"], HASH_COT),
        "goldman_2027": (
            f"🚨 Goldman Sachs SLASHED Its Gold Target TWICE: {money(gs['value'])} for 2027",
            f"Goldman Sachs now sees gold at {money(gs['value'])} by end-2027 ({gs['note']}). "
            f"Gold today: {price}.",
            "All 7 bank forecasts", Y27_TAGS + ["goldman sachs gold forecast 2027"], HASH_27),
        "banks_2027": (
            f"7 Mega Banks REVEAL Gold Price for 2027 💰 {money(O['bank_low'])} to {money(O['bank_high'])}",
            "Morgan Stanley, UBS, JPMorgan, HSBC, Bank of America, Goldman Sachs and Commerzbank: "
            f"median {money(O['bank_median'])} ({O['bank_upside_pct']:+.1f}% from {price}).",
            "The bank forecast chart", Y27_TAGS + ["hsbc gold", "bank of america gold", "commerzbank gold"], HASH_27),
        "gold_2027_scenarios": (
            f"Gold 2027: CRASH to {money(sc['Bear']['price'])} or BOOM to {money(sc['Bull']['price'])}? 📈📉",
            "Three scenarios for gold at the end of 2027, and what would have to happen for each.",
            "The scenarios", Y27_TAGS + ["gold bull case", "gold bear case"], HASH_27),
        "gold_one_year_range": (
            "Where Will Gold Be in 1 YEAR? 20 Years of Data Say THIS ⏳",
            f"Gold's 1-year moves since 2006, applied to today ({price}): 1 in 10 years lower than "
            f"{money(O['stat_range']['p10'])}, middle {money(O['stat_range']['p50'])}, 1 in 10 higher than "
            f"{money(O['stat_range']['p90'])}.",
            "The 2027 outlook", Y27_TAGS + ["gold statistics"], HASH_27),
        "cot_history": (
            "The BIGGEST Gold Bets in History 💥 And What Happened NEXT",
            f"Record net long {rec_hi:,} contracts ({d_hi:%b %Y}); lowest {rec_lo:,} ({d_lo:%b %Y}). "
            "The biggest hedge fund gold bets since 2007, and what gold did next.",
            "The full COT history", COT_TAGS + ["gold history"], HASH_COT),
    }

    videos = []
    for stem, (title, lead, topic, tags, hashtags) in reels.items():
        mp4 = reel_dir / f"{stem}_{day}.mp4"
        videos.append({"kind": "reel", "file": str(mp4), "srt": str(mp4.with_suffix(".srt")),
                       "thumbnail": str(mp4.with_suffix(".png")), "title": title[:100],
                       "description": lead + "\n" + foot(topic, hashtags),
                       "tags": fit_tags(tags)})

    long_dir = ROOT / "long_cot"

    def chapters(stem):
        p = long_dir / f"{stem}_chapters.txt"
        return p.read_text(encoding="utf-8").strip() if p.exists() else "(chapters)"

    cot_desc = "\n".join([
        "What is the COT report, and does it really predict the gold price? We tested 19 years of CFTC "
        f"Commitments of Traders data ({S['weeks']:,} weeks) against gold.",
        "",
        f"Today ({L['date']}): hedge funds net long {L['mm_net']:,} contracts ({L['mm_net_change']:+,} this week), "
        f"COT index {ix}/100: {L['zone'].lower()}. Commercials net short {abs(L['comm_net']):,}.",
        "",
        "You'll learn:",
        "• What the COT report is and who is in it",
        "• The COT index and its zones",
        "• Whether crowded long really means sell (19 years tested)",
        "• Why banks and miners are always short",
        "• How to read the COT report on our free website, step by step",
        "",
        "CHAPTERS", chapters("cot_report_gold"), "",
        f"👉 Live COT data, updated every week: {LINK}",
        "👍 If this helped you, like, share and subscribe to Gold News Pulse.", "",
        DISCLAIMER, "", HASH_COT])
    y27_desc = "\n".join([
        f"Where will gold be in 2027? Gold is at {price} today. We compare the latest forecasts from 7 big banks, "
        f"including Goldman Sachs, plus our bear, base and bull scenarios.",
        "",
        *[f"• {b['bank']}: {money(b['value'])} ({b['kind']}, reported {b['date']})" for b in O["banks"]],
        f"Median: {money(O['bank_median'])} ({O['bank_upside_pct']:+.1f}% from today).",
        "",
        f"Our scenarios for end-2027: bear {money(sc['Bear']['price'])}, base {money(sc['Base']['price'])}, "
        f"bull {money(sc['Bull']['price'])}.",
        "",
        "CHAPTERS", chapters("gold_2027_outlook"), "",
        f"👉 Bank forecasts, scenarios and the live COT data: {LINK}",
        "👍 If this helped you, like, share and subscribe to Gold News Pulse.", "",
        "Forecast sources:", sources, "",
        DISCLAIMER, "", HASH_27])
    for stem, title, desc, tags in [
        ("cot_report_gold", "The Gold Report Wall Street Watches Every Friday 🕵️ COT Explained (19 Years Tested)",
         cot_desc, COT_TAGS + ["cot report tutorial", "how to read cot report", "gold trading strategy"]),
        ("gold_2027_outlook", f"GOLD 2027: Goldman Sachs & 6 Mega Banks REVEAL Their Price Targets 💰",
         y27_desc, Y27_TAGS + ["gold price prediction", "gold long term"]),
    ]:
        mp4 = long_dir / f"{stem}_{day}.mp4"
        videos.append({"kind": "long", "file": str(mp4), "srt": str(mp4.with_suffix(".srt")),
                       "thumbnail": str(mp4.with_name(mp4.stem + "_thumbnail.png")), "title": title[:100],
                       "description": desc[:4900], "tags": fit_tags(tags)})

    (ROOT / "youtube_metadata_cot.json").write_text(json.dumps(videos, indent=1, ensure_ascii=False), encoding="utf-8")
    txt = []
    for v in videos:
        txt += ["=" * 70, v["file"], "TITLE: " + v["title"], "", v["description"], "", "TAGS: " + ", ".join(v["tags"]), ""]
    (ROOT / "SEO_COT.txt").write_text("\n".join(txt), encoding="utf-8")
    for v in videos:
        print(len(v["title"]), v["title"])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
