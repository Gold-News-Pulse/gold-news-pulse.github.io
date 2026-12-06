"""Researches fresh headlines that can move gold, from free sources, and scores each one.

Sources (all free, no keys): Google News RSS searches, the GDELT global news index,
Federal Reserve press releases and BLS release feeds.
Each new headline is read by Claude (if credentials are set) and tagged
bullish / bearish / neutral for gold, with an impact level and a one-line plain-English reason.
Without Claude, a keyword fallback tags them.
Each headline also keeps details for its page on the site: a longer explanation, the publisher's own short summary
(when the feed or page provides one), the keywords that tagged it, and the gold price when it was published.

  python news_research.py          -> updates site/data/news.json (the store is the file itself)
"""
import bisect
import email.utils
import html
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


def _clean(text: str, limit: int = 420) -> str:
    """Plain text from an HTML snippet, cut at a sentence or word boundary."""
    t = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    if len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return t


META = re.compile(r'<meta[^>]+(?:property|name)=["\'](?:og:description|description|twitter:description)["\'][^>]*>', re.I)


def page_summary(url: str) -> str:
    """The publisher's own short description of the story (og:description / meta description), if it has one."""
    if not url or "news.google.com" in url:  # Google News links are redirects without the publisher's tags
        return ""
    try:
        r = requests.get(url, headers=UA, timeout=8, stream=True)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            return ""
        head = r.raw.read(400_000, decode_content=True).decode(r.encoding or "utf-8", "ignore")
        for tag in META.findall(head):
            m = re.search(r'content=["\']([^"\']{40,})["\']', tag, re.I)
            if m:
                return _clean(m.group(1))
    except Exception:
        pass
    return ""


def gold_series() -> list[tuple[str, float]]:
    """Hourly COMEX gold futures closes for the last 10 days: [(iso time, price), ...]."""
    try:
        r = requests.get("https://query2.finance.yahoo.com/v8/finance/chart/GC=F",
                         params={"range": "10d", "interval": "60m"}, headers=UA, timeout=20)
        r.raise_for_status()
        res = r.json()["chart"]["result"][0]
        closes = res["indicators"]["quote"][0]["close"]
        return [(_iso(datetime.fromtimestamp(t, timezone.utc)), round(c, 1))
                for t, c in zip(res["timestamp"], closes) if c is not None]
    except Exception as e:
        print(f"  gold prices for news details: skipped ({str(e)[:50]})")
        return []


def price_at(series: list[tuple[str, float]], iso: str):
    """Last gold price at or before a time (None if the time is older than the series)."""
    i = bisect.bisect_right([t for t, _ in series], iso)
    return series[i - 1][1] if i else None


# Plain-English chain from a news type to gold, used when Claude did not write the details.
CHAIN = {
    "Fed": {"bullish": "Signs of lower US interest rates make gold, which pays no interest, more attractive, and usually weaken the dollar. Both tend to lift gold.",
            "bearish": "Signs of higher US interest rates for longer raise the reward for holding dollars and bonds instead of gold, and usually lift the dollar. Both tend to weigh on gold.",
            "neutral": "Fed news sets the path of US interest rates, the biggest single driver of gold. What matters is whether it sounds more dovish (good for gold) or more hawkish (bad for gold) than markets expected."},
    "Inflation": {"bullish": "Cooler inflation gives the Fed room to cut rates. Lower rates and a softer dollar usually support gold.",
                  "bearish": "Hotter inflation makes the Fed keep rates high or raise them. Higher yields and a firmer dollar usually push gold down in the short term.",
                  "neutral": "Inflation decides how high the Fed keeps interest rates. A cooler-than-expected number tends to help gold; a hotter one tends to hurt it."},
    "Jobs": {"bullish": "A weaker job market raises the odds of Fed rate cuts, which tends to weaken the dollar and lift gold.",
             "bearish": "A strong job market lets the Fed keep rates high. That usually supports the dollar and weighs on gold.",
             "neutral": "Jobs data shapes the Fed's next move. Weak numbers usually help gold; strong numbers usually hurt it."},
    "Economy": {"bullish": "Signs of a slowing economy raise the odds of rate cuts and push investors toward safe assets, which tends to support gold.",
                "bearish": "A strong economy lets the Fed keep rates high and draws money into riskier assets, which can weigh on gold.",
                "neutral": "Growth data feeds into the Fed outlook. Weaker growth tends to help gold; stronger growth tends to hurt it."},
    "Dollar & yields": {"bullish": "Gold is priced in dollars: a weaker dollar makes it cheaper for the rest of the world, and lower yields cut the cost of holding a metal that pays no interest.",
                        "bearish": "A stronger dollar makes gold more expensive abroad, and higher yields make interest-paying assets more attractive than gold.",
                        "neutral": "The dollar and US bond yields usually move against gold, so their direction is a key clue for the next move."},
    "Geopolitics": {"bullish": "Wars, sanctions and political crises push investors toward safe-haven assets, and gold is the classic one.",
                    "bearish": "Easing tensions reduce the need for safe havens, which can take some support away from gold.",
                    "neutral": "Geopolitical risk tends to support gold when it rises and remove support when it fades."},
    "Trade": {"bullish": "Tariffs and trade fights raise uncertainty and growth worries, which tends to lift safe-haven demand for gold.",
              "bearish": "Trade deals and easing tariffs lower uncertainty, which can reduce safe-haven demand for gold.",
              "neutral": "Trade policy matters for gold through uncertainty: more of it usually helps gold."},
    "Central banks": {"bullish": "Central banks buying gold for their reserves is steady, large demand that has supported prices for years.",
                      "bearish": "Central banks slowing or reversing their gold purchases removes an important source of demand.",
                      "neutral": "Central-bank gold buying has been one of the biggest sources of demand in recent years."},
    "Gold market": {"bullish": "This is news about the gold price itself. Strong price action often draws in more buyers, until the next big US release.",
                    "bearish": "This is news about the gold price itself. Falling prices can trigger stop-losses and more selling, until buyers return at support.",
                    "neutral": "This is commentary on the gold market itself. Watch the key levels and the next big US release for direction."},
    "Other": {"bullish": "The headline leans positive for gold, but the link to the gold price is indirect.",
              "bearish": "The headline leans negative for gold, but the link to the gold price is indirect.",
              "neutral": "This story is related to gold, but it gives no clear push up or down on its own."},
}


def details(row: dict, title: str) -> dict:
    """Fields for the story's details panel that do not need Claude."""
    out = {}
    if not row.get("detail"):
        out["detail"] = CHAIN.get(row.get("category"), CHAIN["Other"]).get(row.get("direction"), CHAIN["Other"]["neutral"])
    if row.get("by") == "keywords" and "matched" not in row:
        t = title.lower()
        out["matched"] = sorted({m.group(0) for pat, _, _ in RULES for m in [re.search(rf"\b(?:{pat})\b", t)] if m})
    return out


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
        desc = _clean(it.findtext("description") or "")
        if desc and (desc.lower().startswith(title.lower()[:40]) or len(desc) < 40):  # Google repeats the headline
            desc = ""
        if title:
            out.append({"title": title, "url": link, "source": source, "published": _iso(dt), "summary": desc})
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
            "detail": {"type": "string"},
            "watch": {"type": "string"},
        },
        "required": ["id", "relevant", "direction", "impact", "category", "why", "detail", "watch"],
        "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}
SYSTEM = (
    "You are a gold (XAU/USD) macro analyst writing for beginners. For each headline, judge only from the headline "
    "and its source: is it relevant to the gold price; would it push gold up (bullish), down (bearish) or neither "
    "(neutral); how big the likely impact is (high = Fed decisions, CPI, payrolls, wars, big surprises; low = commentary "
    "or minor data); and give 'why' as one short plain-English sentence (max 25 words) a layman understands, naming the "
    "chain (e.g. hot inflation -> Fed keeps rates high -> stronger dollar -> gold down). Mark headlines about other "
    "commodities, stocks only, ads or unrelated topics as relevant=false. Also give 'detail': 2-3 plain sentences (max 70 "
    "words) on what the news says and how it can move gold, without inventing facts beyond the headline and summary; "
    "and 'watch': what to watch next to confirm the move (max 20 words). Return every id you were given."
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
        batch = [{"id": x["id"], "headline": x["title"], "source": x["source"], "summary": x.get("summary", "")}
                 for x in items[i:i + 30]]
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

    fetched = 0
    for x in new:  # the publisher's own summary, for stories whose feed did not include one
        if not x.get("summary") and fetched < 25 and "news.google.com" not in x["url"]:
            x["summary"] = page_summary(x["url"])
            fetched += 1

    scores = claude_score(new)
    for x in new:
        s = scores.get(x["id"]) or keyword_score(x["title"])
        old[x["id"]] = {"id": x["id"], "title": x["title"], "url": x["url"], "source": x["source"],
                        "published": x["published"], "official": bool(x.get("official")), **s,
                        "summary": x.get("summary", "")}

    series = gold_series()
    for r in old.values():  # details for every story, including ones stored before this field existed
        r.update(details(r, r["title"]))
        if r.get("gold_at") is None and series:
            r["gold_at"] = price_at(series, r["published"])

    rows = sorted(old.values(), key=lambda r: r["published"], reverse=True)
    p = pulse(rows)
    gold = {"price": series[-1][1], "at": series[-1][0]} if series else None
    STORE.write_text(json.dumps({"rows": rows, "pulse": p, "updated": _iso(datetime.now(timezone.utc)),
                                 "ai": bool(scores), "gold": gold}, ensure_ascii=False), encoding="utf-8")
    print(f"  news pulse {p['score']:+d} ({p['label']}), {sum(r['relevant'] for r in rows)} relevant headlines stored")
    return p


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    run()
