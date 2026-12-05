"""Exports the analysis as JSON files ({rows, meta}) for the online dashboard.

  python export_dashboard.py      -> output/dashboard/*.json
"""
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import config
from analysis import run_analysis
from data_sources import EVENTS

OUT = config.OUTPUT_DIR / "dashboard"
OUT.mkdir(exist_ok=True)
CODE = Path(__file__).read_text(encoding="utf-8")
NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")

# Plain-language notes for calendar items (shown in "This week")
CAL_NOTES = {
    "non-farm": "How many jobs the US added last month. Strong hiring = strong dollar, usually bad for gold.",
    "unemployment rate": "Share of Americans looking for work. Rising unemployment = weaker economy, usually good for gold.",
    "average hourly earnings": "How fast wages are rising. Fast wage growth can push inflation and interest rates up, usually bad for gold.",
    "cpi": "The main US inflation number. Hot inflation means the Fed keeps rates high, usually bad for gold.",
    "ppi": "Inflation at the factory/wholesale level – an early signal for consumer inflation.",
    "retail sales": "How much Americans spent in shops. Strong spending = strong economy and dollar.",
    "pce": "The Fed's favourite inflation measure.",
    "gdp": "Total size/growth of the US economy.",
    "unemployment claims": "New people filing for unemployment each week – a fast, weekly health check of the job market.",
    "jolts": "Number of open job vacancies. Many openings = tight job market = strong dollar.",
    "ism manufacturing": "Survey of factory managers. Above 50 = factories growing, below 50 = shrinking.",
    "ism services": "Survey of service businesses (most of the US economy). Above 50 = growing.",
    "consumer sentiment": "How confident US consumers feel about the economy.",
    "inflation expectations": "What consumers expect inflation to be. Higher expectations worry the Fed.",
    "federal funds rate": "The Fed's interest-rate decision – the single most powerful driver of gold.",
    "fomc": "The Fed's statement / meeting outcome.",
    "fed chair": "Speech by the Fed Chair – can move markets if they hint at rate changes.",
    "jobless": "New people filing for unemployment each week.",
}


def note_for(title: str) -> str:
    t = title.lower()
    for k, v in CAL_NOTES.items():
        if k in t:
            return v
    return ""


def clean(v):
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.strftime("%Y-%m-%d")
    if hasattr(v, "item"):
        return clean(v.item())
    if isinstance(v, float):
        return round(v, 3)
    return v


def write(name, rows, description):
    rows = [{k: clean(v) for k, v in r.items()} for r in rows]
    meta = [{"label": "export_dashboard.py", "value": CODE, "type": "code", "lang": "python"},
            {"label": "What this is", "value": description},
            {"label": "Data", "value": "Gold: COMEX gold futures GC=F daily closes (Yahoo Finance). "
                                       "US releases: FRED / ALFRED (St. Louis Fed), exact first-release dates. "
                                       "Calendar: ForexFactory weekly feed."},
            {"label": "Generated", "value": NOW}]
    (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, allow_nan=False), encoding="utf-8")


def reliability(corr):
    if corr is None or pd.isna(corr):
        return "not enough data"
    a = abs(corr)
    return "strong" if a >= 0.35 else "moderate" if a >= 0.2 else "weak" if a >= 0.1 else "no clear link"


def main():
    r = run_analysis()
    gold, table, stats, s = r["gold"], r["table"], r["stats"], r["sentiment"]
    start = pd.Timestamp.today() - pd.DateOffset(years=1)

    # 1) gold daily closes, last 12 months
    g = gold[gold.index >= start]
    write("gold_prices", [{"date": d, "close": v} for d, v in g.items()], "Gold daily closing price, last 12 months.")

    # 2) every release + gold reaction
    rows = []
    for _, x in table.iterrows():
        rows.append({"event": x["event"], "name": EVENTS[x["event"]].name, "release_date": x["release_date"],
                     "actual": x["actual"], "surprise_z": x["surprise_z"], "gold_1d": x["gold_1d"], "gold_2d": x["gold_2d"],
                     "last_12m": bool(x["release_date"] >= start)})
    write("releases", rows, f"Every US release in the last {config.HISTORY_YEARS} years and gold's % move on the release day.")

    # 3) per-event statistics
    rows = []
    for k, x in stats.iterrows():
        d = x.to_dict()
        d.update({"event": k, "name": EVENTS[k].name, "unit": EVENTS[k].unit, "reliability": reliability(x["corr"]),
                  "rank": int(list(stats.index).index(k)) + 1})
        rows.append(d)
    write("event_stats", rows, "Per news type: average gold move, and what gold did after strong vs weak readings.")

    # 4) this week's calendar with scenarios
    rows = []
    for e in r["scenarios"]:
        rows.append({"title": e["title"], "when_pkt": e["date"].tz_convert("Asia/Dubai").strftime("%a %d %b, %H:%M"),
                     "date": e["date"].strftime("%Y-%m-%dT%H:%M:%SZ"), "impact": e["impact"],
                     "forecast": e.get("forecast") or "", "previous": e.get("previous") or "",
                     "status": "upcoming" if e["upcoming"] else "released", "event": e.get("key") or "",
                     "note": note_for(e["title"]),
                     "avg_move": e.get("avg_move"), "strong_avg": e.get("usd_strong_avg"),
                     "strong_p_down": e.get("usd_strong_p_gold_down"), "weak_avg": e.get("usd_weak_avg"),
                     "weak_p_up": e.get("usd_weak_p_gold_up")})
    write("this_week", rows, "This week's high and medium impact US news, with gold's historical reaction where known.")

    # 5) market snapshot + sentiment components
    write("market", [{"price": s["price"], "sma50": s["sma50"], "sma200": s["sma200"], "change_20d": s["mom20"],
                      "change_ytd": s["ytd"], "change_1y": s["y1"], "dxy_20d": s["dxy20"], "y10_change_20d": s["y10_change"],
                      "score": s["score"], "label": s["label"], "as_of": gold.index[-1]}],
          "Gold price today, its averages, and the overall sentiment score (-100 bearish to +100 bullish).")
    keys = {"trend": "trend", "momentum": "momentum", "dollar": "dollar", "yield": "yields", "surprises": "data"}
    comp = []
    for label, pts in s["components"].items():
        key = next(v for k, v in keys.items() if k in label.lower())
        comp.append({"key": key, "points": pts, "max": 30 if key == "trend" else 20})
    write("sentiment_parts", comp, "The five ingredients of the sentiment score and their points.")
    print(f"Wrote {len(list(OUT.glob('*.json')))} files to {OUT}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
