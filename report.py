"""Builds WhatsApp-ready text: sentiment, this week's news with scenarios, and per-event stats."""
from __future__ import annotations

import json

import pandas as pd

import config
from data_sources import EVENTS

UAE = "Asia/Dubai"  # display timezone for event times (Gulf Standard Time)


def _f(v, fmt="{:+.2f}%"):
    return "n/a" if v is None or pd.isna(v) else fmt.format(v)


def sentiment_text(s: dict) -> str:
    emoji = {"BULLISH": "🟢", "BEARISH": "🔴", "NEUTRAL": "🟡"}[s["label"]]
    lines = [f"*GOLD SENTIMENT: {emoji} {s['label']}  (score {s['score']:+.0f}/100)*",
             f"Price ${s['price']:,.1f} | 20d {s['mom20']:+.1f}% | YTD {s['ytd']:+.1f}% | 1Y {s['y1']:+.1f}%",
             f"SMA50 ${s['sma50']:,.0f} | SMA200 ${s['sma200']:,.0f}"]
    for k, v in s["components"].items():
        lines.append(f"• {k}: {v:+.0f}")
    return "\n".join(lines)


def week_text(scenarios: list[dict]) -> str:
    if not scenarios:
        return "*THIS WEEK*\nNo high/medium impact USD events found."
    lines = ["*THIS WEEK – HIGH/MEDIUM IMPACT (USD)*"]
    for e in scenarios:
        t = e["date"].tz_convert(UAE).strftime("%a %d %b %H:%M")
        tag = "🔥" if e["impact"] == "High" else "⚠️"
        done = "" if e["upcoming"] else " (released)"
        lines.append(f"\n{tag} *{e['title']}* – {t} UAE{done}")
        if e.get("forecast") or e.get("previous"):
            lines.append(f"   Fcst {e.get('forecast') or '-'} | Prev {e.get('previous') or '-'}")
        if "avg_move" in e:
            lines.append(f"   Typical gold move: ±{e['avg_move']:.2f}% (n={e['n']})")
            lines.append(f"   USD-strong (hot/strong print): gold {_f(e['usd_strong_avg'])} avg, "
                         f"down {_f(e['usd_strong_p_gold_down'], '{:.0f}%')} of time")
            lines.append(f"   USD-weak (soft print): gold {_f(e['usd_weak_avg'])} avg, "
                         f"up {_f(e['usd_weak_p_gold_up'], '{:.0f}%')} of time")
    return "\n".join(lines)


def event_text(key: str, stats: pd.DataFrame, table: pd.DataFrame) -> str:
    if key not in stats.index:
        return f"No history for {key}."
    s = stats.loc[key]
    last = table[table["event"] == key].tail(6)
    lines = [f"*{EVENTS[key].name} → GOLD ({int(s['n'])} releases, {config.HISTORY_YEARS}y)*",
             f"Avg move: ±{s['avg_abs_move']:.2f}% | biggest {s['max_move']:.2f}% | last 12m ±{s['last_year_avg_abs']:.2f}%",
             f"Gold up on release day: {s['p_up']:.0f}%",
             f"USD-strong surprise ({int(s['beat_n'])}x): avg {_f(s['beat_avg'])}, gold fell {_f(s['beat_p_down'], '{:.0f}%')}",
             f"USD-weak surprise ({int(s['miss_n'])}x): avg {_f(s['miss_avg'])}, gold rose {_f(s['miss_p_up'], '{:.0f}%')}",
             f"Sensitivity: {_f(s['beta_per_std'])} per 1σ USD-strong surprise (corr {s['corr']:+.2f})",
             "", "_Last releases:_"]
    for _, r in last.iloc[::-1].iterrows():
        lines.append(f"{r['release_date']:%d %b %y}: actual {r['actual']:.2f}, surprise {r['surprise_z']:+.1f}σ → gold {r['gold_1d']:+.2f}%")
    return "\n".join(lines)


def ranking_text(stats: pd.DataFrame) -> str:
    lines = ["*WHAT MOVES GOLD MOST (avg release-day move)*"]
    for k, s in stats.iterrows():
        lines.append(f"{EVENTS[k].name}: ±{s['avg_abs_move']:.2f}%  (12m ±{s['last_year_avg_abs']:.2f}%)")
    return "\n".join(lines)


def claude_outlook(result: dict) -> str | None:
    """Optional: Claude writes a short outlook from the numbers. Skipped if no credentials."""
    if not config.USE_CLAUDE:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic()
        payload = {
            "sentiment": result["sentiment"],
            "this_week": [{k: (str(v) if k == "date" else v) for k, v in e.items()} for e in result["scenarios"]],
            "event_stats": json.loads(result["stats"].round(3).to_json(orient="index")),
            "recent_releases": json.loads(result["table"].tail(15).assign(
                release_date=lambda d: d["release_date"].dt.strftime("%Y-%m-%d")).round(3).to_json(orient="records")),
        }
        resp = client.beta.messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=16000,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=("You are a gold (XAU/USD) macro analyst. Using ONLY the JSON data given, write a WhatsApp "
                    "message under 900 characters: overall bias for gold this week, the 2-3 events that matter "
                    "most with the likely direction and % size of the move for a strong vs weak print, and key "
                    "risk. Use *bold* for headings, no markdown tables. 'USD-strong surprise' means hot inflation / "
                    "strong jobs / hawkish data. Say it is statistical, not financial advice, in one short line."),
            messages=[{"role": "user", "content": json.dumps(payload, default=str)}],
        )
        if resp.stop_reason == "refusal":
            return None
        return "".join(b.text for b in resp.content if b.type == "text").strip() or None
    except Exception as exc:
        print(f"[claude] outlook skipped: {exc}")
        return None


def full_report(result: dict) -> list[str]:
    """Returns the report as a list of WhatsApp-sized messages."""
    parts = [sentiment_text(result["sentiment"]), week_text(result["scenarios"]), ranking_text(result["stats"])]
    ai = claude_outlook(result)
    if ai:
        parts.append("*🤖 AI OUTLOOK*\n" + ai)
    parts.append("_Stats from historical data; not financial advice._")
    return split_messages("\n\n".join(parts))


def split_messages(text: str, limit: int = 1500) -> list[str]:
    """Twilio WhatsApp messages are capped at 1600 chars – split on paragraph boundaries."""
    chunks, cur = [], ""
    for para in text.split("\n"):
        if len(cur) + len(para) + 1 > limit:
            chunks.append(cur.rstrip())
            cur = ""
        cur += para + "\n"
    if cur.strip():
        chunks.append(cur.rstrip())
    return chunks
