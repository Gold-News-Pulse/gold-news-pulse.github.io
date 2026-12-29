"""Rebuilds the website's data: market analysis, fresh news research and Power BI CSV feeds.

  python build_site.py             -> site/data/*.json  and  site/data/csv/*.csv
  python build_site.py --no-news   -> skip the news research step

Run it on a schedule (the GitHub Actions workflow does this every 3 hours).
"""
import json
import sys
from datetime import datetime, timezone

import pandas as pd

import config
import export_dashboard
import cot
import news_research

DATA = config.SITE_DIR / "data"
CSV = DATA / "csv"
NAMES = ["market", "sentiment_parts", "gold_prices", "releases", "event_stats", "this_week"]


def main(with_news: bool = True) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    CSV.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    print("1/3 Market analysis…")
    failed = []
    try:
        export_dashboard.main()
        for n in NAMES:
            rows = json.loads((export_dashboard.OUT / f"{n}.json").read_text(encoding="utf-8"))["rows"]
            (DATA / f"{n}.json").write_text(json.dumps({"rows": rows, "updated": now}, ensure_ascii=False), encoding="utf-8")
            pd.DataFrame(rows).to_csv(CSV / f"{n}.csv", index=False)
    except Exception as e:  # keep the last good data online rather than breaking the site
        failed.append("market")
        print(f"  market analysis failed, keeping previous data: {e}")

    print("1b COT positioning and 2027 outlook…")
    try:
        cot.main()
    except Exception as e:
        failed.append("cot")
        print(f"  COT update failed, keeping previous data: {e}")

    if with_news:
        print("2/3 News research…")
        try:
            news_research.run()
        except Exception as e:
            failed.append("news")
            print(f"  news research failed, keeping previous headlines: {e}")
    else:
        print("2/3 News research skipped")
    store = news_research.load_store()
    pd.DataFrame(store or [], columns=["id", "published", "title", "source", "url", "official", "relevant", "direction",
                                       "impact", "category", "why", "by"]).to_csv(CSV / "news.csv", index=False)

    print("3/3 Site files…")
    (DATA / "build.json").write_text(json.dumps({"updated": now}), encoding="utf-8")
    if config.SITE_URL:
        (config.SITE_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {config.SITE_URL}/sitemap.xml\n")
        (config.SITE_DIR / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f"<url><loc>{config.SITE_URL}/</loc><lastmod>{now[:10]}</lastmod><changefreq>hourly</changefreq></url>"
            f"<url><loc>{config.SITE_URL}/weekly.html</loc><changefreq>weekly</changefreq></url>"
            f"<url><loc>{config.SITE_URL}/calendar.html</loc><changefreq>daily</changefreq></url>"
            f"<url><loc>{config.SITE_URL}/desk.html</loc><changefreq>monthly</changefreq></url></urlset>\n")
    print(f"Done: {DATA}")
    if failed:  # the site is still published with the previous data; this marks the run so you notice
        print(f"::warning::Kept previous data for: {', '.join(failed)}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main(with_news="--no-news" not in sys.argv)
