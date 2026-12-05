"""Researches fresh headlines that can move gold, from free sources, and scores each one.

Sources (all free, no keys): Google News RSS searches, the GDELT global news index,
Federal Reserve press releases and BLS release feeds.
Each new headline is read by Claude (if credentials are set) and tagged
bullish / bearish / neutral for gold, with an impact level and a one-line plain-English reason.
Without Claude, a keyword fallback tags them.

  python news_research.py          -> updates site/data/news.json (the store is the file itself)
"""
import email.utils
import hashlib
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

import requests

import config

UA = {"User-Agent": "Mozilla/5.0 (compatible; gold-news-research/1.0)"}
STORE = config.SITE_DIR / "data" / "news.json"

GOOGLE_QUERIES = [
    "gold price", "XAU USD", "Federal Reserve interest rates", "Powell Fed", "US inflation CPI",
    "nonfarm payrolls jobs report", "US dollar index", "Treasury yields", "central bank gold buying",
    "geopolitical tensions markets", "US tariffs trade war", "recession fears economy",
]
GDELT_QUERY = '(gold OR "federal reserve" OR inflation OR "treasury yields" OR "dollar index") sourcelang:english'
OFFICIAL_FEEDS = {
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
    "BLS": "https://www.bls.gov/feed/bls_latest.rss",
}

# Keyword fallback: (pattern, category, effect on gold)  +1 bullish, -1 bearish, 0 depends
RULES = [
    (r"rate cut|cuts rates|dovish|easing|stimulus", "Fed", 1),
    (r"rate hike|raises rates|hawkish|tightening|higher for longer", "Fed", -1),
    (r"inflation (cools|eases|slows)|cpi (cools|eases|falls)|disinflation", "Inflation", 1),
    (r"inflation (heats|hot|jumps|rises|accelerates)|cpi (rises|jumps|hotter)", "Inflation", -1),
    (r"jobs (miss|slump|weak)|unemployment (rises|jumps)|layoffs|jobless claims rise", "Jobs", 1),
    (r"jobs (beat|surge|strong)|hiring (surges|beats)|unemployment (falls|drops)", "Jobs", -1),
    (r"war|missile|attack|conflict|sanction|tension|crisis|default|shutdown", "Geopolitics", 1),
    (r"dollar (falls|slides|weakens|drops)|yields (fall|drop|slide)", "Dollar & yields", 1),
    (r"dollar (rises|jumps|strengthens|gains)|yields (rise|jump|climb|surge)", "Dollar & yields", -1),
    (r"central bank.*(buy|purchase)|gold (reserves|buying)", "Central banks", 1),
    (r"tariff|trade war", "Trade", 1),
    (r"recession|slowdown|contraction", "Economy", 1),
    (r"gold (rises|jumps|rallies|gains|climbs|record|hits)", "Gold market", 1),
    (r"gold (falls|drops|slides|slumps|retreats|tumbles)", "Gold market", -1),
    (r"bullish|rebounds?|recovery|safe[- ]haven demand", "Gold market", 1),
    (r"bearish|capitulation|sell-?off", "Gold market", -1),
]
RELEVANT = re.compile(r"\b(gold|bullion|xau|fed|federal reserve|powell|fomc|inflation|cpi|pce|payrolls?|jobs|unemployment|"
                      r"treasury|treasuries|yields?|dollar|rates?|tariffs?|war|recession|central banks?|geopolitic\w*|sanctions?)\b", re.I)


def _id(title: str) -> str:
    norm = re.sub(r"[^a-z0-9 ]", "", title.lower())
    norm = re.sub(r"\s+", " ", norm).strip()[:90]
    return hashlib.sha1(norm.encode()).hexdigest()[:12]


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rss(url: str, source_default: str) -> list[dict]:
    r = requests.get(url, headers=UA, timeout=20)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        pub = it.findtext("pubDate")
        src_el = it.find("source")
        source = (src_el.text if src_el is not None and src_el.text else source_default).strip()
        if source_default == "Google News" and " - " in title:   # Google appends " - Publisher"
            title, _, pub_name = title.rpartition(" - ")
            source = source if src_el is not None else pub_name
        try:
            dt = email.utils.parsedate_to_datetime(pub) if pub else datetime.now(timezone.utc)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            dt = datetime.now(timezone.utc)
        if title:
            out.append({"title": title, "url": link, "source": source, "published": _iso(dt)})
    return out


def fetch_google() -> list[dict]:
    items = []
    for q in GOOGLE_QUERIES:
        url = f"https://news.google.com/rss/search?q={quote_plus(q + ' when:1d')}&hl=en-US&gl=US&ceid=US:en"
        for attempt in range(2):
            try:
                items += _rss(url, "Google News")[:15]
                break
            except Exception as e:  # one failed query should not stop the run
                if attempt == 0 and "429" in str(e):
                    time.sleep(6)
                    continue
                print(f"  google '{q}': skipped ({str(e)[:40]})")
        time.sleep(1.5)  # Google rate-limits fast bursts
    return items


def fetch_gdelt() -> list[dict]:
    url = ("https://api.gdeltproject.org/api/v2/doc/doc?query=" + quote_plus(GDELT_QUERY) +
           "&mode=artlist&maxrecords=75&format=json&timespan=1d&sort=datedesc")
    arts = None
    for attempt in range(3):  # GDELT allows about one request per 5 seconds
        try:
            r = requests.get(url, headers=UA, timeout=30)
            if r.status_code == 429:
                time.sleep(8)
                continue
            r.raise_for_status()
            arts = r.json().get("articles", [])
            break
        except Exception as e:
            print(f"  gdelt: {e}")
            return []
    if arts is None:
        print("  gdelt: rate limited, skipped this run")
        return []
    out = []
    for a in arts:
        try:
            dt = datetime.strptime(a["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            dt = datetime.now(timezone.utc)
        out.append({"title": a.get("title", "").strip(), "url": a.get("url", ""), "source": a.get("domain", "GDELT"),
                    "published": _iso(dt)})
    return out


def fetch_official() -> list[dict]:
    out = []
    for name, url in OFFICIAL_FEEDS.items():
        try:
            out += [dict(x, source=name, official=True) for x in _rss(url, name)[:15]]
        except Exception as e:
            print(f"  {name}: {e}")
    return out


def keyword_score(title: str) -> dict:
    t = title.lower()
    votes, cats = 0, []
    for pat, cat, eff in RULES:
        if re.search(rf"\b(?:{pat})\b", t):  # whole words: "war" must not match "toward"
            votes += eff
            cats.append(cat)
    direction = "bullish" if votes > 0 else "bearish" if votes < 0 else "neutral"
    impact = "high" if re.search(r"\b(fed|fomc|powell|cpi|payrolls?|war)\b", t) else "medium" if cats else "low"
    return {"relevant": bool(cats) or bool(re.search(r"gold|bullion", t)), "direction": direction, "impact": impact,
            "category": cats[0] if cats else "Other",
            "why": "Tagged by keywords (AI analysis was off for this run).", "by": "keywords"}


SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "relevant": {"type": "boolean"},
            "direction": {"type": "string", "enum": ["bullish", "bearish", "neutral"]},
            "impact": {"type": "string", "enum": ["high", "medium", "low"]},
            "category": {"type": "string", "enum": ["Fed", "Inflation", "Jobs", "Economy", "Dollar & yields", "Geopolitics",
                                                     "Trade", "Central banks", "Gold market", "Other"]},
            "why": {"type": "string"},
        },
        "required": ["id", "relevant", "direction", "impact", "category", "why"],
        "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}
SYSTEM = (
    "You are a gold (XAU/USD) macro analyst writing for beginners. For each headline, judge only from the headline "
    "and its source: is it relevant to the gold price; would it push gold up (bullish), down (bearish) or neither "
    "(neutral); how big the likely impact is (high = Fed decisions, CPI, payrolls, wars, big surprises; low = commentary "
    "or minor data); and give 'why' as one short plain-English sentence (max 25 words) a layman understands, naming the "
    "chain (e.g. hot inflation -> Fed keeps rates high -> stronger dollar -> gold down). Mark headlines about other "
    "commodities, stocks only, ads or unrelated topics as relevant=false. Return every id you were given."
)


def claude_score(items: list[dict]) -> dict[str, dict]:
    """Scores headlines in batches. Returns {id: score}. Empty dict if Claude is unavailable."""
    if not config.USE_CLAUDE or not items:
        return {}
    try:
        import anthropic
        client = anthropic.Anthropic()
    except Exception as e:
        print(f"  claude unavailable: {e}")
        return {}
    scores = {}
    for i in range(0, len(items), 30):
        batch = [{"id": x["id"], "headline": x["title"], "source": x["source"]} for x in items[i:i + 30]]
        try:
            resp = client.beta.messages.create(
                model=config.NEWS_MODEL,
                max_tokens=16000,
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=SYSTEM,
                messages=[{"role": "user", "content": json.dumps(batch, ensure_ascii=False)}],
            )
            if resp.stop_reason in ("refusal", "max_tokens"):
                print(f"  claude batch stopped: {resp.stop_reason}")
                continue
            text = next(b.text for b in resp.content if b.type == "text")
            for s in json.loads(text)["items"]:
                scores[s.pop("id")] = dict(s, by="claude")
        except Exception as e:
            print(f"  claude batch failed: {e}")
    return scores


def load_store() -> list[dict]:
    if STORE.exists():
        try:
            return json.loads(STORE.read_text(encoding="utf-8")).get("rows", [])
        except (json.JSONDecodeError, OSError):
            pass
    return []


def pulse(rows: list[dict]) -> dict:
    """News pulse over the last 24 hours: weighted bullish minus bearish, -100..+100."""
    since = _iso(datetime.now(timezone.utc) - timedelta(hours=24))
    w = {"high": 3, "medium": 2, "low": 1}
    recent = [r for r in rows if r["relevant"] and r["published"] >= since]
    up = sum(w[r["impact"]] for r in recent if r["direction"] == "bullish")
    down = sum(w[r["impact"]] for r in recent if r["direction"] == "bearish")
    tot = sum(w[r["impact"]] for r in recent)
    score = round(100 * (up - down) / tot) if tot else 0
    return {"score": score, "label": "BULLISH" if score >= 20 else "BEARISH" if score <= -20 else "MIXED",
            "headlines": len(recent), "bullish": sum(r["direction"] == "bullish" for r in recent),
            "bearish": sum(r["direction"] == "bearish" for r in recent)}


def run() -> dict:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    cutoff = _iso(datetime.now(timezone.utc) - timedelta(days=config.NEWS_KEEP_DAYS))
    old = {r["id"]: r for r in load_store() if r["published"] >= cutoff}

    print("Fetching headlines…")
    raw = fetch_official() + fetch_google() + fetch_gdelt()
    fresh = {}
    for x in raw:
        if not x["title"] or x["published"] < cutoff:
            continue
        x["id"] = _id(x["title"])
        if x["id"] in old or x["id"] in fresh:
            continue
        if not x.get("official") and not RELEVANT.search(x["title"]):
            continue
        fresh[x["id"]] = x
    new = sorted(fresh.values(), key=lambda x: x["published"], reverse=True)[:config.NEWS_MAX_NEW_PER_RUN]
    print(f"  {len(raw)} fetched, {len(new)} new to analyse, {len(old)} kept")

    scores = claude_score(new)
    for x in new:
        s = scores.get(x["id"]) or keyword_score(x["title"])
        old[x["id"]] = {"id": x["id"], "title": x["title"], "url": x["url"], "source": x["source"],
                        "published": x["published"], "official": bool(x.get("official")), **s}

    rows = sorted(old.values(), key=lambda r: r["published"], reverse=True)
    p = pulse(rows)
    STORE.write_text(json.dumps({"rows": rows, "pulse": p, "updated": _iso(datetime.now(timezone.utc)),
                                 "ai": bool(scores)}, ensure_ascii=False), encoding="utf-8")
    print(f"  news pulse {p['score']:+d} ({p['label']}), {sum(r['relevant'] for r in rows)} relevant headlines stored")
    return p


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    run()
