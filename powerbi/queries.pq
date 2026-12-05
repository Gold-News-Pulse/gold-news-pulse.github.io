// Power Query (M) for the Gold News Pulse report.
// In Power BI Desktop: Home > Transform data > New Source > Blank Query > Advanced Editor,
// paste ONE block per query and name the query as shown in its header.
// Web.Contents(BaseUrl, [RelativePath = ...]) keeps the source static, so scheduled refresh works in the Power BI Service.

// ===== Query name: BaseUrl  (Manage Parameters > New Parameter, Type Text) =====
"https://YOUR-GITHUB-NAME.github.io/gold-news" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]

// ===== Query name: fnCsv  (a helper function) =====
(file as text) as table =>
let
    Source = Csv.Document(Web.Contents(BaseUrl, [RelativePath = "data/csv/" & file, Query = [v = Text.From(Number.Round(Number.From(DateTime.LocalNow()) * 1440))]]),
                          [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Headers

// ===== Query name: GoldPrices =====
let
    T = fnCsv("gold_prices.csv"),
    Typed = Table.TransformColumnTypes(T, {{"date", type date}, {"close", type number}}, "en-US")
in
    Typed

// ===== Query name: Releases =====
let
    T = fnCsv("releases.csv"),
    Typed = Table.TransformColumnTypes(T, {{"event", type text}, {"name", type text}, {"release_date", type date},
        {"actual", type number}, {"surprise_z", type number}, {"gold_1d", type number}, {"gold_2d", type number},
        {"last_12m", type logical}}, "en-US"),
    Surprise = Table.AddColumn(Typed, "Surprise", each if [surprise_z] = null then "n/a"
        else if [surprise_z] > 0.5 then "Stronger" else if [surprise_z] < -0.5 then "Weaker" else "In line", type text),
    Direction = Table.AddColumn(Surprise, "Gold direction", each if [gold_1d] = null then null else if [gold_1d] >= 0 then "Up" else "Down", type text)
in
    Direction

// ===== Query name: EventStats =====
let
    T = fnCsv("event_stats.csv"),
    Typed = Table.TransformColumnTypes(T, {{"name", type text}, {"n", Int64.Type}, {"avg_abs_move", type number},
        {"max_move", type number}, {"p_up", type number}, {"beat_n", Int64.Type}, {"beat_avg", type number},
        {"beat_p_down", type number}, {"miss_n", Int64.Type}, {"miss_avg", type number}, {"miss_p_up", type number},
        {"inline_avg_abs", type number}, {"beta_per_std", type number}, {"corr", type number},
        {"last_year_avg_abs", type number}, {"event", type text}, {"unit", type text}, {"reliability", type text},
        {"rank", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: ThisWeek =====
let
    T = fnCsv("this_week.csv"),
    Typed = Table.TransformColumnTypes(T, {{"title", type text}, {"when_pkt", type text}, {"date", type datetimezone},
        {"impact", type text}, {"forecast", type text}, {"previous", type text}, {"status", type text}, {"event", type text},
        {"note", type text}, {"avg_move", type number}, {"strong_avg", type number}, {"strong_p_down", type number},
        {"weak_avg", type number}, {"weak_p_up", type number}}, "en-US")
in
    Typed

// ===== Query name: Market =====
let
    T = fnCsv("market.csv"),
    Typed = Table.TransformColumnTypes(T, {{"price", type number}, {"sma50", type number}, {"sma200", type number},
        {"change_20d", type number}, {"change_ytd", type number}, {"change_1y", type number}, {"dxy_20d", type number},
        {"y10_change_20d", type number}, {"score", type number}, {"label", type text}, {"as_of", type date}}, "en-US")
in
    Typed

// ===== Query name: SentimentParts =====
let
    T = fnCsv("sentiment_parts.csv"),
    Typed = Table.TransformColumnTypes(T, {{"key", type text}, {"points", type number}, {"max", type number}}, "en-US"),
    Named = Table.AddColumn(Typed, "Signal", each Record.FieldOrDefault([trend = "Trend", momentum = "Momentum",
        dollar = "US dollar", yields = "US interest rates", data = "Recent US data"], [key], [key]), type text)
in
    Named

// ===== Query name: News =====
let
    T = fnCsv("news.csv"),
    Typed = Table.TransformColumnTypes(T, {{"id", type text}, {"published", type datetimezone}, {"title", type text},
        {"source", type text}, {"url", type text}, {"official", type logical}, {"relevant", type logical},
        {"direction", type text}, {"impact", type text}, {"category", type text}, {"why", type text}, {"by", type text}}, "en-US"),
    Relevant = Table.SelectRows(Typed, each [relevant] = true),
    Weight = Table.AddColumn(Relevant, "Weight", each if [impact] = "high" then 3 else if [impact] = "medium" then 2 else 1, Int64.Type),
    Signed = Table.AddColumn(Weight, "Signed weight", each if [direction] = "bullish" then [Weight] else if [direction] = "bearish" then -[Weight] else 0, Int64.Type)
in
    Signed
