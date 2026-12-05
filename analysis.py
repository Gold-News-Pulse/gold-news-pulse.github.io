"""Turns release history + gold prices into reaction statistics, scenarios and a sentiment score."""
from __future__ import annotations

import numpy as np
import pandas as pd

import config
from data_sources import EVENTS, fetch_calendar, fetch_event_history, fetch_prices

SURPRISE_CUT = 0.5  # |z| above this counts as a beat / miss


def _reaction(gold: pd.Series, when: pd.Timestamp, days: int = 1) -> float | None:
    """% gold move from the close before `when` to the close `days` sessions later (release day = day 1)."""
    when = pd.Timestamp(when).normalize()
    idx = gold.index
    pos = idx.searchsorted(when)            # first session on/after release day
    if pos == 0 or pos + days - 1 >= len(idx):
        return None
    before = gold.iloc[pos - 1]
    after = gold.iloc[pos + days - 1]
    return float((after / before - 1) * 100)


def build_reaction_table(gold: pd.Series) -> pd.DataFrame:
    rows = []
    for key in EVENTS:
        try:
            hist = fetch_event_history(key)
        except Exception as exc:
            print(f"[history] {key}: {exc}")
            continue
        for _, r in hist.iterrows():
            d1 = _reaction(gold, r["release_date"], 1)
            if d1 is None:
                continue
            rows.append({"event": key, "release_date": pd.Timestamp(r["release_date"]),
                         "actual": r["actual"], "surprise_z": r["surprise_z"],
                         "gold_1d": d1, "gold_2d": _reaction(gold, r["release_date"], 2)})
    if not rows:
        raise RuntimeError("No release history could be loaded (see [history] errors above). "
                           "Most likely fix: add a free FRED_API_KEY to .env")
    return pd.DataFrame(rows).sort_values("release_date").reset_index(drop=True)


def event_stats(table: pd.DataFrame) -> pd.DataFrame:
    """Per event: typical move size, direction odds after beats/misses, and gold %-per-1-std sensitivity."""
    out = []
    for key, g in table.groupby("event"):
        beat = g[g["surprise_z"] > SURPRISE_CUT]
        miss = g[g["surprise_z"] < -SURPRISE_CUT]
        inline = g[g["surprise_z"].abs() <= SURPRISE_CUT]
        beta = np.polyfit(g["surprise_z"], g["gold_1d"], 1)[0] if len(g) >= 6 and g["surprise_z"].std() > 0 else np.nan
        corr = g["surprise_z"].corr(g["gold_1d"]) if len(g) >= 6 else np.nan
        out.append({
            "event": key, "name": EVENTS[key].name, "n": len(g),
            "avg_abs_move": g["gold_1d"].abs().mean(),
            "max_move": g["gold_1d"].abs().max(),
            "p_up": (g["gold_1d"] > 0).mean() * 100,
            "beat_n": len(beat), "beat_avg": beat["gold_1d"].mean(), "beat_p_down": (beat["gold_1d"] < 0).mean() * 100 if len(beat) else np.nan,
            "miss_n": len(miss), "miss_avg": miss["gold_1d"].mean(), "miss_p_up": (miss["gold_1d"] > 0).mean() * 100 if len(miss) else np.nan,
            "inline_avg_abs": inline["gold_1d"].abs().mean(),
            "beta_per_std": beta, "corr": corr,
            "last_year_avg_abs": g[g["release_date"] >= pd.Timestamp.today() - pd.DateOffset(years=1)]["gold_1d"].abs().mean(),
        })
    return pd.DataFrame(out).set_index("event").sort_values("avg_abs_move", ascending=False)


def scenarios_for_calendar(cal: pd.DataFrame, stats: pd.DataFrame) -> list[dict]:
    """For each upcoming high/medium event: if it beats / misses / is in line, what gold did historically."""
    res = []
    now = pd.Timestamp.now(tz="UTC")
    for _, e in cal.iterrows():
        key = e.get("event_key")
        item = {"title": e["title"], "date": e["date"], "impact": e["impact"], "forecast": e.get("forecast", ""),
                "previous": e.get("previous", ""), "upcoming": e["date"] >= now, "key": key}
        if key and key in stats.index:
            s = stats.loc[key]
            item.update({
                "avg_move": s["avg_abs_move"],
                # USD-strong surprise (hot CPI, strong NFP, hawkish Fed) -> historically:
                "usd_strong_avg": s["beat_avg"], "usd_strong_p_gold_down": s["beat_p_down"],
                # USD-weak surprise -> historically:
                "usd_weak_avg": s["miss_avg"], "usd_weak_p_gold_up": s["miss_p_up"],
                "inline_avg": s["inline_avg_abs"], "n": int(s["n"]),
            })
        res.append(item)
    return res


def _pct_change(s: pd.Series, n: int) -> float:
    return float((s.iloc[-1] / s.iloc[-1 - n] - 1) * 100) if len(s) > n else 0.0


def market_sentiment(gold: pd.Series, table: pd.DataFrame, stats: pd.DataFrame) -> dict:
    """Rule-based score from -100 (bearish gold) to +100 (bullish gold)."""
    components = {}
    sma50, sma200 = gold.rolling(50).mean().iloc[-1], gold.rolling(200).mean().iloc[-1]
    price = gold.iloc[-1]
    components["trend (price vs 50/200 SMA)"] = (15 if price > sma50 else -15) + (15 if price > sma200 else -15)
    mom = _pct_change(gold, 20)
    components["20-day momentum"] = float(np.clip(mom * 5, -20, 20))

    try:
        dxy = fetch_prices(config.DXY_TICKER, 2)
        d = _pct_change(dxy, 20)
        components["US dollar (DXY 20d)"] = float(np.clip(-d * 10, -20, 20))   # weaker USD = bullish gold
    except Exception:
        d = None
    try:
        tnx = fetch_prices(config.US10Y_TICKER, 2)
        y = float(tnx.iloc[-1] - tnx.iloc[-21])                                  # yield change in %-points
        components["US 10Y yield (20d)"] = float(np.clip(-y * 60, -20, 20))     # falling yields = bullish gold
    except Exception:
        y = None

    # Recent data flow: what last 30 days of releases imply via each event's sensitivity
    recent = table[table["release_date"] >= pd.Timestamp.today() - pd.Timedelta(days=30)]
    impulse = 0.0
    for _, r in recent.iterrows():
        b = stats.loc[r["event"], "beta_per_std"] if r["event"] in stats.index else np.nan
        if pd.notna(b):
            impulse += b * r["surprise_z"]
    components["last-30-day data surprises"] = float(np.clip(impulse * 20, -20, 20))

    score = float(np.clip(sum(components.values()), -100, 100))
    label = "BULLISH" if score >= 20 else "BEARISH" if score <= -20 else "NEUTRAL"
    return {"score": round(score, 1), "label": label, "components": components, "price": float(price),
            "sma50": float(sma50), "sma200": float(sma200), "mom20": mom, "dxy20": d, "y10_change": y,
            "ytd": _pct_change(gold, min(len(gold) - 1, max(1, (gold.index >= f"{gold.index[-1].year}-01-01").sum()))),
            "y1": _pct_change(gold, min(len(gold) - 1, 252))}


def run_analysis() -> dict:
    gold = fetch_prices(config.GOLD_TICKER)
    table = build_reaction_table(gold)
    stats = event_stats(table)
    cal = fetch_calendar()
    return {"gold": gold, "table": table, "stats": stats, "calendar": cal,
            "scenarios": scenarios_for_calendar(cal, stats),
            "sentiment": market_sentiment(gold, table, stats)}
