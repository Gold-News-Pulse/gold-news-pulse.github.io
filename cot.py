"""COT (Commitments of Traders) analysis for COMEX gold, plus the 2027 outlook (bank forecasts + our ranges).

Data: CFTC Disaggregated Futures-Only report, COMEX gold (contract code 088691), every Tuesday, published Friday.
  python cot.py   -> site/data/cot.json, cot_summary.json, outlook.json (+ csv)

Who is who in the report:
  Managed money  = hedge funds and CTAs. Speculators: they follow trends and pile in or out fast.
  Producer/merchant + swap dealers = "commercials": miners, refiners and the banks that hedge for them.
  The COT index puts managed money's net position on a 0-100 scale against the last 3 years
  (0 = the most bearish they have been, 100 = the most bullish).
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

import config

CFTC = "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"
GOLD_CODE = "088691"
WINDOW = 156  # weeks in the COT index look-back (3 years)
DATA = config.SITE_DIR / "data"

# Published bank forecasts for gold in 2027 (USD/oz). Checked 5 Dec 2026 from press reports; banks revise often.
BANKS = [
    {"bank": "Morgan Stanley", "value": 5250, "kind": "Q4 2027", "date": "2026-11-17",
     "note": "Path of $4,850, $5,000 and $5,100 for Q1 to Q3 2027"},
    {"bank": "UBS", "value": 5000, "kind": "end-2027", "date": "2026-11-18", "note": "About $4,600 by mid-2027"},
    {"bank": "JPMorgan", "value": 5000, "kind": "end-2027", "date": "2026-11-30",
     "note": "About $4,500 by mid-2027 (as reported 30 Nov 2026)"},
    {"bank": "HSBC", "value": 4825, "kind": "2027 average", "date": "2026-10-01", "note": "Cut from $4,925"},
    {"bank": "Bank of America", "value": 4813, "kind": "2027 average", "date": "2026-10-13",
     "note": "Expects a softer first half"},
    {"bank": "Goldman Sachs", "value": 4650, "kind": "end-2027", "date": "2026-11-17",
     "note": "Cut twice: $5,400 to $4,800 to $4,650. About $4,265 if gold ETFs sell ~300 tonnes"},
    {"bank": "Commerzbank", "value": 4100, "kind": "end-2027", "date": "2026-11-30", "note": "As reported 30 Nov 2026"},
]
BANK_SOURCES = [
    "https://finance.yahoo.com/markets/commodities/articles/goldman-sachs-just-revamped-2027-034700702.html",
    "https://fxnx.com/en/blog/gold-price-forecasts-2027-every-published-bank-target-dated",
    "https://discoveryalert.com/analysis/gold-price-outlook-2027-fed-november-2026/",
]


def fetch_cot() -> pd.DataFrame:
    cache = config.CACHE_DIR / "cot_gold.pkl"
    if cache.exists() and time.time() - cache.stat().st_mtime < 12 * 3600:
        return pd.read_pickle(cache)
    cols = {"open_interest_all": "oi", "prod_merc_positions_long": "pm_long", "prod_merc_positions_short": "pm_short",
            "swap_positions_long_all": "sw_long", "swap__positions_short_all": "sw_short",
            "m_money_positions_long_all": "mm_long", "m_money_positions_short_all": "mm_short",
            "other_rept_positions_long": "or_long", "other_rept_positions_short": "or_short",
            "nonrept_positions_long_all": "nr_long", "nonrept_positions_short_all": "nr_short",
            "traders_m_money_long_all": "mm_traders_long", "traders_m_money_short_all": "mm_traders_short"}
    r = requests.get(CFTC, params={"cftc_contract_market_code": GOLD_CODE, "$order": "report_date_as_yyyy_mm_dd",
                                   "$limit": 5000}, timeout=60)
    r.raise_for_status()
    raw = pd.DataFrame(r.json())
    df = pd.DataFrame({"date": pd.to_datetime(raw["report_date_as_yyyy_mm_dd"]).dt.normalize()})
    for src, dst in cols.items():
        hit = [c for c in raw.columns if c == src or c.startswith(src)]
        df[dst] = pd.to_numeric(raw[hit[0]], errors="coerce") if hit else np.nan
    df = df.dropna(subset=["oi", "mm_long", "mm_short"]).drop_duplicates("date").set_index("date").sort_index()
    df.to_pickle(cache)
    return df


def fetch_gold(years: int = 25) -> pd.Series:
    cache = config.CACHE_DIR / "px_gold_long.pkl"
    if cache.exists() and time.time() - cache.stat().st_mtime < 3 * 3600:
        return pd.read_pickle(cache)
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{config.GOLD_TICKER}",
                     params={"range": f"{years}y", "interval": "1d"}, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    s = pd.Series(res["indicators"]["quote"][0]["close"], index=pd.to_datetime(res["timestamp"], unit="s").normalize(),
                  dtype="float64").dropna()
    s = s[~s.index.duplicated(keep="last")]
    s.to_pickle(cache)
    return s


def build_frame() -> pd.DataFrame:
    c = fetch_cot()
    gold = fetch_gold()
    c["gold"] = gold.reindex(c.index, method="ffill")  # Tuesday close (the COT snapshot day)
    c["mm_net"] = c["mm_long"] - c["mm_short"]
    c["mm_net_pct"] = 100 * c["mm_net"] / c["oi"]
    c["comm_net"] = (c["pm_long"] + c["sw_long"]) - (c["pm_short"] + c["sw_short"])
    lo = c["mm_net"].rolling(WINDOW, min_periods=52).min()
    hi = c["mm_net"].rolling(WINDOW, min_periods=52).max()
    c["cot_index"] = 100 * (c["mm_net"] - lo) / (hi - lo)
    for w in (4, 13, 26, 52):
        c[f"fwd_{w}"] = 100 * (c["gold"].shift(-w) / c["gold"] - 1)
    c["ret_1"] = 100 * c["gold"].pct_change()
    c["d_mm_net"] = c["mm_net"].diff()
    return c.dropna(subset=["gold"])


def zone(ix: float) -> tuple[str, str]:
    if ix >= 80:
        return "Crowded long", "Funds are near their most bullish of the last 3 years. Few buyers left; drops can be sharp."
    if ix <= 20:
        return "Washed out", "Funds are near their most bearish of the last 3 years. Selling may be exhausted; rebounds often start here."
    if ix >= 60:
        return "Leaning long", "Funds hold more longs than usual, but not at an extreme."
    if ix <= 40:
        return "Leaning short", "Funds hold fewer longs than usual, but not at an extreme."
    return "Neutral", "Fund positioning is in the middle of its 3-year range."


def summarise(c: pd.DataFrame) -> dict:
    v = c.dropna(subset=["cot_index"])
    buckets = []
    for name, lo, hi in [("Washed out (0-20)", -1, 20), ("Middle (20-80)", 20, 80), ("Crowded long (80-100)", 80, 101)]:
        b = v[(v["cot_index"] > lo) & (v["cot_index"] <= hi)]
        row = {"zone": name, "weeks": int(len(b))}
        for w in (4, 13, 26):
            f = b[f"fwd_{w}"].dropna()
            row[f"avg_{w}w"] = round(float(f.mean()), 2) if len(f) else None
            row[f"up_{w}w"] = round(float(100 * (f > 0).mean()), 1) if len(f) else None
        buckets.append(row)
    allf = v["fwd_13"].dropna()
    same_week = float(v[["d_mm_net", "ret_1"]].dropna().corr().iloc[0, 1])
    next_week = float(pd.concat([v["d_mm_net"], v["ret_1"].shift(-1)], axis=1).dropna().corr().iloc[0, 1])
    last = c.iloc[-1]
    prev = c.iloc[-2]
    label, meaning = zone(float(last["cot_index"]))
    # extremes: first week of each new crowded/washed-out spell, with what gold did next
    ext, state = [], None
    for d, r in v.iterrows():
        s = "high" if r["cot_index"] >= 90 else "low" if r["cot_index"] <= 10 else None
        if s and s != state and not np.isnan(r["fwd_13"]):
            ext.append({"date": d.strftime("%Y-%m-%d"), "type": "Crowded long" if s == "high" else "Washed out",
                        "cot_index": round(float(r["cot_index"]), 1), "gold": round(float(r["gold"]), 1),
                        "fwd_13": round(float(r["fwd_13"]), 2)})
        state = s if s else (None if 25 < r["cot_index"] < 75 else state)
    return {
        "latest": {"date": c.index[-1].strftime("%Y-%m-%d"), "gold": round(float(last["gold"]), 1),
                   "oi": int(last["oi"]), "mm_long": int(last["mm_long"]), "mm_short": int(last["mm_short"]),
                   "mm_net": int(last["mm_net"]), "mm_net_change": int(last["mm_net"] - prev["mm_net"]),
                   "mm_net_pct": round(float(last["mm_net_pct"]), 1), "comm_net": int(last["comm_net"]),
                   "cot_index": round(float(last["cot_index"]), 1), "zone": label, "meaning": meaning,
                   "mm_net_3y_max": int(c["mm_net"].iloc[-WINDOW:].max()), "mm_net_3y_min": int(c["mm_net"].iloc[-WINDOW:].min()),
                   "long_short_ratio": round(float(last["mm_long"] / max(last["mm_short"], 1)), 2)},
        "buckets": buckets,
        "base_13w": {"avg": round(float(allf.mean()), 2), "up": round(float(100 * (allf > 0).mean()), 1)},
        "corr_same_week": round(same_week, 2), "corr_next_week": round(next_week, 2),
        "weeks": int(len(v)), "since": v.index[0].strftime("%Y-%m-%d"), "extremes": ext[-12:],
    }


def outlook(c: pd.DataFrame, s: dict) -> dict:
    gold = fetch_gold()
    price = float(gold.iloc[-1])
    yearly = (gold.resample("W-FRI").last().pct_change(52) * 100).dropna()
    yearly = yearly[yearly.index >= yearly.index[-1] - pd.DateOffset(years=20)]
    pcts = {p: float(np.percentile(yearly, p)) for p in (10, 25, 50, 75, 90)}
    stat = {f"p{p}": round(price * (1 + v / 100), -1) for p, v in pcts.items()}
    vals = [b["value"] for b in BANKS]
    return {
        "price": round(price, 1), "date": gold.index[-1].strftime("%Y-%m-%d"),
        "banks": BANKS, "sources": BANK_SOURCES,
        "bank_median": float(np.median(vals)), "bank_low": min(vals), "bank_high": max(vals),
        "bank_upside_pct": round(100 * (np.median(vals) / price - 1), 1),
        "stat_range": stat, "stat_note": "Gold's 1-year moves over the last 20 years, applied to today's price "
                                          "(10th, 25th, 50th, 75th, 90th percentile).",
        "scenarios": [
            {"name": "Bear", "price": round(min(4265, stat["p25"]), -1),
             "story": "The Fed keeps rates high, the dollar stays strong and ETFs keep selling. Based on gold's weaker years "
                      "(1 year in 4 did worse). Even Goldman's ETF-selling case is higher, at $4,265."},
            {"name": "Base", "price": float(np.median(vals)),
             "story": "Rate cuts resume in 2027, central banks keep buying and funds rebuild longs. The median of 7 bank forecasts."},
            {"name": "Bull", "price": float(max(vals)),
             "story": "Recession fears or a weaker dollar bring investors back fast. The highest bank target (Morgan Stanley, Q4 2027)."},
        ],
        "cot_tilt": s["latest"]["zone"],
    }


def write(name: str, payload) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = payload if isinstance(payload, dict) and "rows" not in payload else payload
    if isinstance(body, list):
        body = {"rows": body}
    body["updated"] = now
    (DATA / f"{name}.json").write_text(json.dumps(body, ensure_ascii=False, default=float), encoding="utf-8")


def main() -> dict:
    DATA.mkdir(parents=True, exist_ok=True)
    c = build_frame()
    s = summarise(c)
    o = outlook(c, s)
    hist = c[c.index >= c.index[-1] - pd.DateOffset(years=5)]
    rows = [{"date": d.strftime("%Y-%m-%d"), "gold": round(float(r["gold"]), 1), "mm_long": int(r["mm_long"]),
             "mm_short": int(r["mm_short"]), "mm_net": int(r["mm_net"]), "comm_net": int(r["comm_net"]),
             "cot_index": None if np.isnan(r["cot_index"]) else round(float(r["cot_index"]), 1)}
            for d, r in hist.iterrows()]
    write("cot", rows)
    write("cot_summary", s)
    write("outlook", o)
    (DATA / "csv").mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(DATA / "csv" / "cot.csv", index=False)
    pd.DataFrame(BANKS).to_csv(DATA / "csv" / "bank_forecasts.csv", index=False)
    return {"summary": s, "outlook": o}


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    out = main()
    print(json.dumps(out["summary"], indent=1, default=float)[:3000])
    print(json.dumps({k: v for k, v in out["outlook"].items() if k not in ("banks", "sources")}, indent=1, default=float))
