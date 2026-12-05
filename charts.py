"""PNG charts saved to output/ (also sent over WhatsApp when PUBLIC_BASE_URL is set)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config
from data_sources import EVENTS

UP, DOWN, GOLD, GREY = "#1a9e5c", "#d1453b", "#c9a227", "#8a8a8a"
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "font.size": 9})
KEY_EVENTS = ["NFP", "CPI", "CORE_CPI", "FOMC", "CORE_PCE", "PPI", "RETAIL", "GDP"]


def year_curve(gold: pd.Series, table: pd.DataFrame) -> str:
    """Gold over the last 12 months, every major release marked with its 1-day gold reaction."""
    start = pd.Timestamp.today() - pd.DateOffset(years=1)
    g = gold[gold.index >= start]
    ev = table[(table["release_date"] >= start) & table["event"].isin(KEY_EVENTS)]
    # one marker per day (CPI + Core CPI etc. come out together)
    days = ev.groupby(ev["release_date"].dt.normalize()).agg(
        events=("event", lambda s: "+".join(k for k in s if k != "CORE_CPI") or "CORE_CPI"),
        gold_1d=("gold_1d", "first"))
    fig, ax = plt.subplots(figsize=(13, 5.5))
    ax.plot(g.index, g.values, color=GOLD, lw=1.8, label="Gold")
    for day, r in days.iterrows():
        pos = g.index.searchsorted(day)
        if pos >= len(g):
            continue
        x, y = g.index[pos], g.iloc[pos]
        c = UP if r["gold_1d"] > 0 else DOWN
        ax.scatter(x, y, color=c, s=18 + abs(r["gold_1d"]) * 40, zorder=3, edgecolor="white", lw=0.6)
        if abs(r["gold_1d"]) >= 1.5:  # label only the big movers to keep it readable
            ax.annotate(f"{r['events']}\n{r['gold_1d']:+.1f}%", (x, y), textcoords="offset points",
                        xytext=(0, 10 if r["gold_1d"] > 0 else -22), ha="center", fontsize=7, color=c)
    ax.set_title("Gold – last 12 months with high-impact US news (dot size = gold move on release day)", loc="left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.scatter([], [], color=UP, label="gold up on release"), ax.scatter([], [], color=DOWN, label="gold down on release")
    ax.legend(loc="upper left", frameon=False)
    return _save(fig, "gold_year_curve.png")


def event_impact(stats: pd.DataFrame) -> str:
    s = stats.sort_values("avg_abs_move")
    fig, ax = plt.subplots(figsize=(9, 5))
    y = np.arange(len(s))
    ax.barh(y - 0.2, s["avg_abs_move"], height=0.4, color=GOLD, label=f"avg |move| ({config.HISTORY_YEARS}y)")
    ax.barh(y + 0.2, s["last_year_avg_abs"], height=0.4, color=GREY, label="avg |move| (last 12m)")
    ax.set_yticks(y, [f"{EVENTS[k].name}" for k in s.index])
    for i, v in enumerate(s["avg_abs_move"]):
        ax.text(v + 0.02, i - 0.2, f"{v:.2f}%", va="center", fontsize=8)
    ax.set_xlabel("Gold move on release day (%)")
    ax.set_title("Which news moves gold the most", loc="left")
    ax.legend(frameon=False, loc="lower right")
    return _save(fig, "event_impact.png")


def reaction_curves(table: pd.DataFrame) -> str:
    """Whole-year curve per event: each release in the last 12 months and gold's reaction."""
    start = pd.Timestamp.today() - pd.DateOffset(years=1)
    # Core CPI / Unemployment share their release day with CPI / NFP, so they'd duplicate those panels
    keys = [k for k in KEY_EVENTS + ["CLAIMS"] if k != "CORE_CPI" and k in table["event"].unique()]
    n = len(keys)
    cols = 3
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(14, 3.1 * rows), squeeze=False)
    for ax, key in zip(axes.flat, keys):
        g = table[(table["event"] == key) & (table["release_date"] >= start)]
        colors = [UP if v > 0 else DOWN for v in g["gold_1d"]]
        width = 3 if key == "CLAIMS" else 12
        ax.bar(g["release_date"], g["gold_1d"], color=colors, width=width)
        ax.plot(g["release_date"], g["gold_1d"].cumsum(), color="#333", lw=1, label="cumulative")
        ax.axhline(0, color="#999", lw=0.8)
        ax.set_title(f"{EVENTS[key].name}  (avg |move| {g['gold_1d'].abs().mean():.2f}%)", loc="left", fontsize=9)
        ax.set_xlim(start, pd.Timestamp.today())
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    fig.suptitle("Gold % move on each release – last 12 months (bars) and cumulative (line)", x=0.01, ha="left")
    return _save(fig, "event_reaction_curves.png")


def surprise_scatter(table: pd.DataFrame, stats: pd.DataFrame) -> str:
    keys = [k for k in ["NFP", "CPI", "CORE_CPI", "CORE_PCE", "RETAIL", "PPI"] if k in stats.index]
    fig, axes = plt.subplots(2, 3, figsize=(13, 7), squeeze=False)
    for ax, key in zip(axes.flat, keys):
        g = table[table["event"] == key]
        ax.scatter(g["surprise_z"], g["gold_1d"], s=14, color=GOLD, alpha=0.8)
        b = stats.loc[key, "beta_per_std"]
        if pd.notna(b):
            xs = np.linspace(g["surprise_z"].min(), g["surprise_z"].max(), 10)
            a = g["gold_1d"].mean() - b * g["surprise_z"].mean()
            ax.plot(xs, a + b * xs, color="#333", lw=1)
        ax.axhline(0, color="#999", lw=0.7), ax.axvline(0, color="#999", lw=0.7)
        ax.set_title(f"{EVENTS[key].name}: {b:+.2f}% gold per 1σ USD-strong surprise", loc="left", fontsize=9)
        ax.set_xlabel("← USD-weak     surprise (σ)     USD-strong →", fontsize=8)
        ax.set_ylabel("gold 1-day %", fontsize=8)
    for ax in list(axes.flat)[len(keys):]:
        ax.axis("off")
    return _save(fig, "surprise_vs_gold.png")


def _save(fig, name: str) -> str:
    path = config.OUTPUT_DIR / name
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def make_all(result: dict) -> list[str]:
    return [year_curve(result["gold"], result["table"]), event_impact(result["stats"]),
            reaction_curves(result["table"]), surprise_scatter(result["table"], result["stats"])]
