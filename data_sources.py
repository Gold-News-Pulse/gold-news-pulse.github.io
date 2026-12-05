"""Fetches: (1) this week's economic calendar, (2) historical US macro releases, (3) market prices."""
from __future__ import annotations

import io
import json
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import requests

import config

HEADERS = {"User-Agent": "gold-news-agent/1.0"}


# ----------------------------------------------------------------------------
# 1) Upcoming calendar (ForexFactory public weekly feed)
# ----------------------------------------------------------------------------
CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


def fetch_calendar() -> pd.DataFrame:
    """This week's high + medium impact events for the configured currencies."""
    cache = config.CACHE_DIR / "calendar.json"
    data = None
    # the feed rate-limits; reuse a copy younger than 1 hour
    if cache.exists() and time.time() - cache.stat().st_mtime < 3600:
        data = json.loads(cache.read_text(encoding="utf-8"))
    else:
        try:
            r = requests.get(CALENDAR_URL, headers=HEADERS, timeout=20)
            r.raise_for_status()
            data = r.json()
            cache.write_text(json.dumps(data), encoding="utf-8")
        except Exception as exc:  # fall back to stale cache if present
            if cache.exists():
                data = json.loads(cache.read_text(encoding="utf-8"))
            else:
                print(f"[calendar] could not fetch calendar: {exc}")
                return pd.DataFrame(columns=["title", "country", "date", "impact", "forecast", "previous", "event_key"])
    df = pd.DataFrame(data)
    df = df[df["country"].isin(config.CALENDAR_COUNTRIES) & df["impact"].isin(config.CALENDAR_IMPACTS)].copy()
    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["event_key"] = df["title"].map(match_event_key)
    return df.sort_values("date").reset_index(drop=True)


# ----------------------------------------------------------------------------
# 2) Event definitions + historical releases (FRED)
# ----------------------------------------------------------------------------
@dataclass
class EventDef:
    key: str
    name: str
    series: str
    transform: str       # "diff" (level change), "pct" (MoM %), "level"
    usd_sign: int        # +1: higher-than-normal reading is USD-positive (usually gold-negative)
    release_rule: str    # approximation used only when no FRED key
    keywords: tuple      # to match calendar titles
    unit: str


EVENTS: dict[str, EventDef] = {e.key: e for e in [
    EventDef("NFP", "Non-Farm Payrolls", "PAYEMS", "diff", +1, "first_friday", ("non-farm employment change", "nonfarm payrolls"), "K jobs"),
    EventDef("UNEMP", "Unemployment Rate", "UNRATE", "level", -1, "first_friday", ("unemployment rate",), "%"),
    EventDef("CPI", "CPI m/m", "CPIAUCSL", "pct", +1, "day12", ("cpi m/m",), "% m/m"),
    EventDef("CORE_CPI", "Core CPI m/m", "CPILFESL", "pct", +1, "day12", ("core cpi m/m",), "% m/m"),
    EventDef("PPI", "PPI m/m", "PPIFIS", "pct", +1, "day14", ("ppi m/m",), "% m/m"),
    EventDef("RETAIL", "Retail Sales m/m", "RSAFS", "pct", +1, "day15", ("retail sales m/m",), "% m/m"),
    EventDef("CORE_PCE", "Core PCE m/m", "PCEPILFE", "pct", +1, "day28", ("core pce price index m/m",), "% m/m"),
    EventDef("GDP", "GDP q/q (annualised)", "A191RL1Q225SBEA", "level", +1, "gdp", ("advance gdp q/q", "gdp q/q"), "%"),
    EventDef("CLAIMS", "Initial Jobless Claims", "ICSA", "level", -1, "claims", ("unemployment claims", "jobless claims"), "claims"),
    EventDef("FOMC", "FOMC Rate Decision", "DFEDTARU", "fomc", +1, "fomc", ("federal funds rate", "fomc statement"), "% (upper)"),
]}


def match_event_key(title: str) -> str | None:
    t = str(title).lower()
    # most specific first (core before headline)
    for key in ["CORE_CPI", "CORE_PCE", "NFP", "UNEMP", "CPI", "PPI", "RETAIL", "GDP", "CLAIMS", "FOMC"]:
        if any(k in t for k in EVENTS[key].keywords):
            if key == "CPI" and "core" in t:
                continue
            return key
    return None


def _weekday_on_or_after(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def _approx_release(obs: pd.Timestamp, rule: str) -> pd.Timestamp:
    """Approximate first-release date when no FRED key is set (good to +/- 1-2 days)."""
    nxt = (obs + pd.offsets.MonthBegin(1)).date()
    if rule == "first_friday":
        d = nxt
        while d.weekday() != 4:
            d += timedelta(days=1)
        return pd.Timestamp(d)
    if rule.startswith("day"):
        return pd.Timestamp(_weekday_on_or_after(nxt.replace(day=int(rule[3:]))))
    if rule == "gdp":   # advance estimate ~ end of month after quarter end
        return pd.Timestamp(_weekday_on_or_after((obs + pd.offsets.MonthBegin(4)).date().replace(day=28)))
    if rule == "claims":  # week ending Saturday -> released following Thursday
        return obs + pd.Timedelta(days=5)
    raise ValueError(rule)


def _fred_values(series: str, start: str) -> pd.Series:
    """Latest values. Uses the FRED API when a key is set (reliable), else the keyless CSV."""
    if config.FRED_API_KEY:
        r = requests.get("https://api.stlouisfed.org/fred/series/observations", timeout=60,
                         params=dict(series_id=series, api_key=config.FRED_API_KEY, file_type="json",
                                     observation_start=start))
        r.raise_for_status()
        df = pd.DataFrame(r.json()["observations"])[["date", "value"]]
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        return df.dropna().set_index("date")["value"]
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=40)
    except requests.RequestException as exc:
        raise RuntimeError("FRED CSV unreachable – set FRED_API_KEY in .env (free, 1 minute signup)") from exc
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna().set_index("date")["value"]


def _fred_first_release(series: str, start: str) -> pd.DataFrame:
    """Exact first-release dates + first-print values from ALFRED (needs FRED_API_KEY)."""
    url = "https://api.stlouisfed.org/fred/series/observations"
    params = dict(series_id=series, api_key=config.FRED_API_KEY, file_type="json",
                  realtime_start="1776-07-04", realtime_end="9999-12-31", observation_start=start)
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    obs = pd.DataFrame(r.json()["observations"])
    obs["value"] = pd.to_numeric(obs["value"], errors="coerce")
    obs = obs.dropna(subset=["value"])
    obs["realtime_start"] = pd.to_datetime(obs["realtime_start"])
    obs["date"] = pd.to_datetime(obs["date"])
    first = obs.sort_values("realtime_start").groupby("date").first().reset_index()
    return first.rename(columns={"realtime_start": "release_date"})[["date", "release_date", "value"]]


def fetch_event_history(key: str) -> pd.DataFrame:
    """One row per release: release_date, actual, surprise_z (+ = stronger than normal)."""
    ev = EVENTS[key]
    cache = config.CACHE_DIR / f"hist_{key}.pkl"
    if cache.exists() and time.time() - cache.stat().st_mtime < 12 * 3600:
        return pd.read_pickle(cache)

    start = (pd.Timestamp.today() - pd.DateOffset(years=config.HISTORY_YEARS + 2)).strftime("%Y-%m-%d")
    raw = _fred_values(ev.series, start)
    raw = raw[raw.index >= start]

    if ev.transform == "fomc":
        # rate changes -> decision date is the day before the new target becomes effective
        ch = raw.diff()
        ch = ch[ch.fillna(0) != 0]
        df = pd.DataFrame({"release_date": ch.index - pd.Timedelta(days=1), "actual": raw.loc[ch.index].values,
                           "change": ch.values})
        df["surprise_z"] = np.sign(df["change"]) * 1.0
    else:
        if config.FRED_API_KEY:
            try:
                fr = _fred_first_release(ev.series, start)
                rel = fr.set_index("date")["release_date"]
            except Exception as exc:
                print(f"[fred] {key}: ALFRED failed ({exc}); using approximate dates")
                rel = pd.Series({d: _approx_release(d, ev.release_rule) for d in raw.index})
        else:
            rel = pd.Series({d: _approx_release(d, ev.release_rule) for d in raw.index})

        if ev.transform == "diff":
            val = raw.diff()                 # e.g. NFP: jobs added (thousands)
        elif ev.transform == "pct":
            val = raw.pct_change() * 100     # MoM %
        else:
            val = raw.copy()
        # "Surprise" proxy (FRED has no consensus forecasts): distance of this print from
        # its recent normal, then scaled to standard deviations.
        if key == "UNEMP":
            base = val.diff()                                   # rate rose / fell
        elif key in ("CLAIMS", "GDP"):
            base = val - val.rolling(4).mean().shift(1)         # vs last 4 prints
        else:
            base = val - val.rolling(12, min_periods=6).mean().shift(1)  # vs last 12 prints
        z = base / base.rolling(24, min_periods=8).std().shift(1)
        df = pd.DataFrame({"obs_date": val.index, "actual": val.values, "surprise_raw": base.values,
                           "surprise_z": (z * ev.usd_sign).values})  # + = USD-positive surprise
        df["release_date"] = df["obs_date"].map(rel)
        df["change"] = df["surprise_raw"]

    df = df.dropna(subset=["release_date", "surprise_z"])
    df = df[df["release_date"] >= pd.Timestamp.today() - pd.DateOffset(years=config.HISTORY_YEARS)]
    df = df[df["release_date"] <= pd.Timestamp.today()]
    df["event"] = key
    df = df.reset_index(drop=True)
    df.to_pickle(cache)
    return df


# ----------------------------------------------------------------------------
# 3) Prices
# ----------------------------------------------------------------------------
def fetch_prices(ticker: str, years: int | None = None) -> pd.Series:
    years = years or config.HISTORY_YEARS + 1
    cache = config.CACHE_DIR / f"px_{ticker.replace('^', '').replace('=', '_')}.pkl"
    if cache.exists() and time.time() - cache.stat().st_mtime < 3 * 3600:
        return pd.read_pickle(cache)
    # Yahoo Finance chart API (same data yfinance uses, without its cookie handshake)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
    r = requests.get(url, params={"range": f"{years}y", "interval": "1d"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    idx = pd.to_datetime(res["timestamp"], unit="s").normalize()
    close = pd.Series(res["indicators"]["quote"][0]["close"], index=idx, dtype="float64").dropna()
    close = close[~close.index.duplicated(keep="last")]
    if close.empty:
        raise RuntimeError(f"No price data returned for {ticker}")
    close.to_pickle(cache)
    return close
