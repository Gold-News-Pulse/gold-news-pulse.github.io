"""Writes the report pages and visuals (PBIR format) for the Gold News Pulse report.

  python gen_report.py <path to GoldNewsPulse.Report>

Keeps the report's own report.json and theme (from a project saved by Power BI Desktop)
and replaces its pages.
"""
import json
import shutil
import sys
from pathlib import Path

S = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
GOLD, UP, DOWN = "#B8860B", "#2E8B57", "#C4453C"


def col(t, c):
    return {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


def meas(t, m):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": t}}, "Property": m}}


def agg(t, c, fn=0):  # 0 sum, 1 avg
    return {"Aggregation": {"Expression": col(t, c), "Function": fn}}


def ref(f):
    if "Column" in f:
        return f"{f['Column']['Expression']['SourceRef']['Entity']}.{f['Column']['Property']}"
    if "Measure" in f:
        return f"{f['Measure']['Expression']['SourceRef']['Entity']}.{f['Measure']['Property']}"
    c = f["Aggregation"]["Expression"]["Column"]
    return f"{['Sum', 'Avg'][f['Aggregation']['Function']]}({c['Expression']['SourceRef']['Entity']}.{c['Property']})"


def proj(f):  # a field, or (field, display name)
    f, name = f if isinstance(f, tuple) else (f, None)
    p = {"field": f, "queryRef": ref(f), "nativeQueryRef": ref(f).split(".")[-1].rstrip(")")}
    if name:
        p["displayName"] = name
    return p


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def title_obj(text):
    return {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{text}'")}}]}


def visual(name, vtype, x, y, w, h, roles=None, title=None, sort=None, objects=None, filters=None):
    v = {"visualType": vtype}
    if roles:
        v["query"] = {"queryState": {r: {"projections": [proj(f) for f in fs]} for r, fs in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": sort[0], "direction": sort[1]}], "isDefaultSort": False}
    if objects:
        v["objects"] = objects
    if title:
        v["visualContainerObjects"] = title_obj(title)
    out = {"$schema": f"{S}/visualContainer/2.15.0/schema.json", "name": name,
           "position": {"x": x, "y": y, "z": 0, "height": h, "width": w}, "visual": v}
    if filters:
        out["filterConfig"] = {"filters": filters}
    return out


def text(name, x, y, w, h, value, size="20pt", bold=True, color=None):
    style = {"fontSize": size}
    if bold:
        style["fontWeight"] = "bold"
    if color:
        style["color"] = color
    return {"$schema": f"{S}/visualContainer/2.15.0/schema.json", "name": name,
            "position": {"x": x, "y": y, "z": 0, "height": h, "width": w},
            "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {
                "paragraphs": [{"textRuns": [{"value": value, "textStyle": style}]}]}}]}}}


def bool_filter(name, t, c, value="true"):
    return {"name": name, "field": col(t, c), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "x", "Entity": t, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "x"}}, "Property": c}}],
                                                       "Values": [[{"Literal": {"Value": value}}]]}}}]}}


def card(name, x, y, t, m, label, w=196, h=110):
    return visual(name, "card", x, y, w, h, {"Values": [meas(t, m)]}, title=label, objects=NO_LABEL)


NO_LABEL = {"categoryLabels": [{"properties": {"show": lit("false")}}]}
NO_TOTAL = {"total": [{"properties": {"totals": lit("false")}}],
            "columnHeaders": [{"properties": {"wordWrap": lit("true")}}],
            "values": [{"properties": {"wordWrap": lit("true")}}]}


def table(name, x, y, w, h, cols, title, sort=None):
    return visual(name, "tableEx", x, y, w, h, {"Values": cols}, title=title, sort=sort, objects=NO_TOTAL)


NOTE = "For education, not financial advice. Data: COMEX gold futures, FRED/ALFRED, ForexFactory, Google News, GDELT, Fed."

PAGES = [
    ("today", "Today", [
        text("t_title", 20, 10, 1000, 50, "Gold News Pulse: what US news means for gold today", "22pt", color=GOLD),
        card("c_price", 20, 70, "Market", "Gold Price", "Gold price ($/oz)"),
        card("c_12m", 226, 70, "Market", "Change 12m %", "Last 12 months"),
        card("c_ytd", 432, 70, "Market", "Change YTD %", "This year"),
        card("c_score", 638, 70, "Market", "Pressure Score", "Market score"),
        card("c_label", 844, 70, "Market", "Pressure Label", "Market reads"),
        card("c_pulse", 1050, 70, "News", "News Pulse 24h", "News pulse, 24 h", w=210),
        visual("b_signals", "clusteredBarChart", 20, 196, 520, 250,
               {"Category": [(col("SentimentParts", "Signal"), "Signal")], "Y": [(agg("SentimentParts", "points"), "Points")]},
               title="What is behind the score (below 0 = pushes gold down)",
               objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(f"'{DOWN}'")}}}}]}),
        visual("s_dir", "slicer", 560, 196, 200, 120, {"Values": [(col("News", "direction"), "Direction")]}, title="Filter by direction"),
        visual("s_imp", "slicer", 560, 326, 200, 120, {"Values": [(col("News", "impact"), "Impact")]}, title="Filter by impact"),
        card("c_bull", 780, 196, "News", "Bullish Headlines 24h", "Bullish headlines, 24 h", w=230, h=120),
        card("c_bear", 1030, 196, "News", "Bearish Headlines 24h", "Bearish headlines, 24 h", w=230, h=120),
        card("c_asof", 780, 326, "Market", "Data As Of", "Data", w=480, h=120),
        table("tbl_news", 20, 456, 1240, 230,
              [(col("News", "published"), "Time (UTC)"), (col("News", "direction"), "For gold"), (col("News", "impact"), "Impact"),
               (col("News", "title"), "Headline"), (col("News", "why"), "Why it matters"), (col("News", "source"), "Source")],
              "Latest headlines that can move gold", sort=(col("News", "published"), "Descending")),
        text("t_note", 20, 690, 1240, 26, NOTE, "9pt", bold=False),
    ]),
    ("week", "This week", [
        text("t_title", 20, 10, 1000, 50, "This week's US news (Pakistan time)", "22pt", color=GOLD),
        table("tbl_week", 20, 70, 1240, 610,
              [(col("ThisWeek", "when_pkt"), "When"), (col("ThisWeek", "title"), "News"), (col("ThisWeek", "impact"), "Impact"),
               (col("ThisWeek", "status"), "Status"), (col("ThisWeek", "forecast"), "Forecast"), (col("ThisWeek", "previous"), "Previous"),
               (col("ThisWeek", "avg_move"), "Usual move %"), (col("ThisWeek", "strong_avg"), "If strong: gold %"),
               (col("ThisWeek", "strong_p_down"), "If strong: % of times gold fell"), (col("ThisWeek", "weak_avg"), "If weak: gold %"),
               (col("ThisWeek", "weak_p_up"), "If weak: % of times gold rose"), (col("ThisWeek", "note"), "Note")],
              "Strong = better US data than normal (usually bad for gold); weak = worse than normal (usually good for gold)",
              sort=(col("ThisWeek", "date"), "Ascending")),
        text("t_note", 20, 690, 1240, 26, NOTE, "9pt", bold=False),
    ]),
    ("movers", "What moves gold", [
        text("t_title", 20, 10, 1000, 50, "Which US news moves gold, and which way?", "22pt", color=GOLD),
        visual("b_rank", "clusteredBarChart", 20, 70, 600, 330,
               {"Category": [(col("EventStats", "name"), "News")], "Y": [(agg("EventStats", "avg_abs_move", 1), "Average move %")]},
               title="Average gold move on release day, last 5 years (%)", sort=(agg("EventStats", "avg_abs_move", 1), "Descending"),
               objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(f"'{GOLD}'")}}}}]}),
        visual("sc_surprise", "scatterChart", 640, 70, 460, 330,
               {"Category": [col("Releases", "release_date")], "X": [(agg("Releases", "surprise_z"), "Surprise (σ)")],
                "Y": [(agg("Releases", "gold_1d"), "Gold move %")], "Series": [(col("Releases", "name"), "News")]},
               title="Surprise (right = stronger US data) vs gold's move (%)",
               objects={"legend": [{"properties": {"show": lit("false")}}]}),
        visual("s_event", "slicer", 1110, 70, 150, 330, {"Values": [(col("Releases", "name"), "News")]}, title="Pick news type"),
        table("tbl_stats", 20, 410, 1240, 270,
              [(col("EventStats", "name"), "News"), (col("EventStats", "avg_abs_move"), "Usual move %"),
               (col("EventStats", "last_year_avg_abs"), "Usual move, last year %"), (col("EventStats", "beat_avg"), "Strong data: gold %"),
               (col("EventStats", "beat_p_down"), "Strong data: % gold fell"), (col("EventStats", "miss_avg"), "Weak data: gold %"),
               (col("EventStats", "miss_p_up"), "Weak data: % gold rose"), (col("EventStats", "reliability"), "How reliable")],
              "What gold did after stronger or weaker than normal US data, last 5 years",
              sort=(col("EventStats", "avg_abs_move"), "Descending")),
        text("t_note", 20, 690, 1240, 26, NOTE, "9pt", bold=False),
    ]),
    ("year", "12 months", [
        text("t_title", 20, 10, 1000, 50, "Gold over the last 12 months", "22pt", color=GOLD),
        visual("l_gold", "lineChart", 20, 70, 1240, 300,
               {"Category": [(col("GoldPrices", "date"), "Date")], "Y": [(agg("GoldPrices", "close", 1), "Gold ($/oz)")]},
               title="Gold daily close ($/oz)",
               objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(f"'{GOLD}'")}}}}]}),
        visual("col_moves", "clusteredColumnChart", 20, 380, 1240, 300,
               {"Category": [(col("Releases", "release_date"), "Release day")], "Y": [(agg("Releases", "gold_1d", 1), "Gold move %")]},
               title="Gold's move on each US news day, last 12 months (%)",
               objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(f"'{GOLD}'")}}}}]},
               filters=[bool_filter("f12m", "Releases", "last_12m")]),
        text("t_note", 20, 690, 1240, 26, NOTE, "9pt", bold=False),
    ]),
]


def main(report: Path) -> None:
    pages = report / "definition" / "pages"
    if pages.exists():
        shutil.rmtree(pages)
    pages.mkdir(parents=True)
    for pid, display, visuals in PAGES:
        p = pages / pid
        (p / "visuals").mkdir(parents=True)
        (p / "page.json").write_text(json.dumps({"$schema": f"{S}/page/2.1.0/schema.json", "name": pid, "displayName": display,
                                                 "displayOption": "FitToPage", "height": 720, "width": 1280}, indent=2), encoding="utf-8")
        for v in visuals:
            (p / "visuals" / v["name"]).mkdir()
            (p / "visuals" / v["name"] / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")
    (pages / "pages.json").write_text(json.dumps({"$schema": f"{S}/pagesMetadata/1.1.0/schema.json",
                                                  "pageOrder": [p[0] for p in PAGES], "activePageName": PAGES[0][0]}, indent=2), encoding="utf-8")
    print(f"Wrote {len(PAGES)} pages, {sum(len(p[2]) for p in PAGES)} visuals to {pages}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
