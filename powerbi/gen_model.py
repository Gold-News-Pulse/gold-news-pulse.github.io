"""Writes the Power BI semantic model (TMDL) for the Gold News Pulse report.

  python gen_model.py <path to GoldNewsPulse.SemanticModel>

Tables load the website's CSV feeds, so the report refreshes from the live site.
"""
import sys
import uuid
from pathlib import Path

BASE_URL = "https://gold-news-pulse.github.io"
NS = uuid.UUID("6b1f0c1e-9d1a-4c55-9a51-2f3c1d0e7a11")


def tag(name: str) -> str:  # stable lineage tags, so regenerating doesn't look like new objects
    return str(uuid.uuid5(NS, name))


def q(name: str) -> str:
    return f"'{name}'" if not name.replace("_", "").isalnum() else name


T = "\t"
TYPES = {"text": ("string", "type text", None), "num": ("double", "type number", "0.00"),
         "int": ("int64", "Int64.Type", "0"), "date": ("dateTime", "type date", "d mmm yyyy"),
         "dt": ("dateTime", "type datetime", "d mmm yyyy hh:nn"), "bool": ("boolean", "type logical", None)}

# table -> (csv file, [(column, kind)], extra M steps, measures)
TABLES = {
    "GoldPrices": ("gold_prices.csv", [("date", "date"), ("close", "num")], [], []),
    "Releases": ("releases.csv", [("event", "text"), ("name", "text"), ("release_date", "date"), ("actual", "num"),
                                  ("surprise_z", "num"), ("gold_1d", "num"), ("gold_2d", "num"), ("last_12m", "bool")],
                 [('Surprise', 'each if [surprise_z] = null then "n/a" else if [surprise_z] > 0.5 then "Stronger" '
                               'else if [surprise_z] < -0.5 then "Weaker" else "In line"', "text"),
                  ('Gold direction', 'each if [gold_1d] = null then null else if [gold_1d] >= 0 then "Up" else "Down"', "text")],
                 [("Avg Gold Move %", "AVERAGE ( Releases[gold_1d] ) / 100", "0.00%"),
                  ("Avg Abs Gold Move %", "AVERAGEX ( Releases, ABS ( Releases[gold_1d] ) ) / 100", "0.00%"),
                  ("Share Gold Up", "DIVIDE ( CALCULATE ( COUNTROWS ( Releases ), Releases[gold_1d] > 0 ), COUNTROWS ( Releases ) )", "0%"),
                  ("Releases Count", "COUNTROWS ( Releases )", "0")]),
    "EventStats": ("event_stats.csv", [("name", "text"), ("n", "int"), ("avg_abs_move", "num"), ("max_move", "num"),
                                       ("p_up", "num"), ("beat_n", "int"), ("beat_avg", "num"), ("beat_p_down", "num"),
                                       ("miss_n", "int"), ("miss_avg", "num"), ("miss_p_up", "num"), ("inline_avg_abs", "num"),
                                       ("beta_per_std", "num"), ("corr", "num"), ("last_year_avg_abs", "num"), ("event", "text"),
                                       ("unit", "text"), ("reliability", "text"), ("rank", "int")], [], []),
    "ThisWeek": ("this_week.csv", [("title", "text"), ("when_pkt", "text"), ("date", "dt"), ("impact", "text"),
                                   ("forecast", "text"), ("previous", "text"), ("status", "text"), ("event", "text"),
                                   ("note", "text"), ("avg_move", "num"), ("strong_avg", "num"), ("strong_p_down", "num"),
                                   ("weak_avg", "num"), ("weak_p_up", "num")], [], []),
    "Market": ("market.csv", [("price", "num"), ("sma50", "num"), ("sma200", "num"), ("change_20d", "num"),
                              ("change_ytd", "num"), ("change_1y", "num"), ("dxy_20d", "num"), ("y10_change_20d", "num"),
                              ("score", "num"), ("label", "text"), ("as_of", "date")], [],
               [("Gold Price", "MAX ( Market[price] )", "\\$#,0"),
                ("Change 12m %", "MAX ( Market[change_1y] ) / 100", "+0.0%;-0.0%;0.0%"),
                ("Change YTD %", "MAX ( Market[change_ytd] ) / 100", "+0.0%;-0.0%;0.0%"),
                ("Change 20d %", "MAX ( Market[change_20d] ) / 100", "+0.0%;-0.0%;0.0%"),
                ("Pressure Score", "MAX ( Market[score] )", "+0;-0;0"),
                ("Pressure Label", "SELECTEDVALUE ( Market[label] )", None),
                ("Data As Of", '"Prices to " & FORMAT ( MAX ( Market[as_of] ), "d mmm yyyy" )', None)]),
    "SentimentParts": ("sentiment_parts.csv", [("key", "text"), ("points", "num"), ("max", "num")],
                       [("Signal", 'each Record.FieldOrDefault([trend = "Trend", momentum = "Momentum", dollar = "US dollar", '
                                   'yields = "US interest rates", data = "Recent US data"], [key], [key])', "text")], []),
    "News": ("news.csv", [("id", "text"), ("published", "dt"), ("title", "text"), ("source", "text"), ("url", "text"),
                          ("official", "bool"), ("relevant", "bool"), ("direction", "text"), ("impact", "text"),
                          ("category", "text"), ("why", "text"), ("by", "text")],
             [("Weight", 'each if [impact] = "high" then 3 else if [impact] = "medium" then 2 else 1', "int"),
              ("Signed weight", 'each if [direction] = "bullish" then [Weight] else if [direction] = "bearish" then -[Weight] else 0', "int")],
             [("Headlines 24h", "CALCULATE ( COUNTROWS ( News ), News[published] >= UTCNOW () - 1 )", "0"),
              ("Bullish Headlines 24h", 'CALCULATE ( COUNTROWS ( News ), News[published] >= UTCNOW () - 1, News[direction] = "bullish" )', "0"),
              ("Bearish Headlines 24h", 'CALCULATE ( COUNTROWS ( News ), News[published] >= UTCNOW () - 1, News[direction] = "bearish" )', "0"),
              ("News Pulse 24h", "VAR w = CALCULATE ( SUM ( News[Weight] ), News[published] >= UTCNOW () - 1 ) "
                                 "VAR s = CALCULATE ( SUM ( News[Signed weight] ), News[published] >= UTCNOW () - 1 ) "
                                 "RETURN IF ( w > 0, ROUND ( 100 * s / w, 0 ), 0 )", "+0;-0;0"),
              ("News Pulse Label", 'VAR p = [News Pulse 24h] RETURN IF ( p >= 20, "BULLISH", IF ( p <= -20, "BEARISH", "MIXED" ) )', None)]),
}


def m_query(file: str, cols, extra, table: str) -> list[str]:
    conv = []
    for c, k in cols:
        if k == "dt":  # ISO UTC text -> datetime (UTC)
            conv.append(c)
    typed = ", ".join(f'{{"{c}", {TYPES["date" if k == "date" else "text" if k == "dt" else k][1]}}}' for c, k in cols)
    lines = ["let",
             f'    Source = Csv.Document(Web.Contents(BaseUrl, [RelativePath = "data/csv/{file}"]), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
             "    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
             f'    Typed = Table.TransformColumnTypes(Headers, {{{typed}}}, "en-US"),']
    step = "Typed"
    for c in conv:
        lines.append(f'    Fix_{c} = Table.TransformColumns({step}, {{{{"{c}", each if _ = null or _ = "" then null else '
                     f'DateTimeZone.RemoveZone(DateTimeZone.SwitchZone(DateTimeZone.FromText(_), 0)), type datetime}}}}),')
        step = f"Fix_{c}"
    if table == "News":
        lines.append(f"    Relevant = Table.SelectRows({step}, each [relevant] = true),")
        step = "Relevant"
    for i, (name, expr, kind) in enumerate(extra):
        lines.append(f'    Add{i} = Table.AddColumn({step}, "{name}", {expr}, {TYPES[kind][1]}),')
        step = f"Add{i}"
    lines[-1] = lines[-1].rstrip(",")
    lines += ["in", f"    {step}"]
    return lines


def table_tmdl(name, file, cols, extra, measures) -> str:
    out = [f"table {q(name)}", f"{T}lineageTag: {tag(name)}", ""]
    for mname, expr, fmt in measures:
        out.append(f"{T}measure {q(mname)} = {expr}")
        if fmt:
            out.append(f"{T}{T}formatString: {fmt}")
        out += [f"{T}{T}lineageTag: {tag(name + '.m.' + mname)}", ""]
    for c, k in cols + [(n, kind) for n, _, kind in extra]:
        dtype, _, fmt = TYPES[k]
        out.append(f"{T}column {q(c)}")
        out.append(f"{T}{T}dataType: {dtype}")
        if fmt:
            out.append(f"{T}{T}formatString: {fmt}")
        out += [f"{T}{T}lineageTag: {tag(name + '.' + c)}", f"{T}{T}summarizeBy: none", f"{T}{T}sourceColumn: {c}", "",
                f"{T}{T}annotation SummarizationSetBy = Automatic", ""]
        if c == "url":
            out.insert(-3, f"{T}{T}dataCategory: WebUrl")
    out += [f"{T}partition {q(name)} = m", f"{T}{T}mode: import", f"{T}{T}source ="]
    out += [f"{T}{T}{T}{T}{line}" for line in m_query(file, cols, extra, name)]
    out += ["", f"{T}annotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def main(root: Path) -> None:
    d = root / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    for old in (d / "tables").glob("*.tmdl"):
        old.unlink()
    (root / "definition.pbism").write_text('{\n  "version": "4.2",\n  "settings": {}\n}\n', encoding="utf-8")
    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1601\n\n", encoding="utf-8")
    (d / "model.tmdl").write_text("\n".join(
        ["model Model", f"{T}culture: en-US", f"{T}defaultPowerBIDataSourceVersion: powerBI_V3", f"{T}sourceQueryCulture: en-US",
         f"{T}dataAccessOptions", f"{T}{T}legacyRedirects", f"{T}{T}returnErrorValuesAsNull", "",
         "annotation __PBI_TimeIntelligenceEnabled = 0", "",
         'annotation PBI_QueryOrder = ["BaseUrl",' + ",".join(f'"{t}"' for t in TABLES) + "]", ""]
        + [f"ref table {q(t)}" for t in TABLES] + [""]), encoding="utf-8")
    (d / "expressions.tmdl").write_text("\n".join([
        f'expression BaseUrl = "{BASE_URL}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"{T}lineageTag: {tag('BaseUrl')}", "", f"{T}annotation PBI_ResultType = Text", ""]), encoding="utf-8")
    for name, (file, cols, extra, measures) in TABLES.items():
        (d / "tables" / f"{name}.tmdl").write_text(table_tmdl(name, file, cols, extra, measures), encoding="utf-8")
    print(f"Wrote model with {len(TABLES)} tables to {root}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
