# Power BI report: Gold News Pulse

The website publishes CSV feeds at `https://YOUR-SITE/data/csv/*.csv`, refreshed every 3 hours by GitHub Actions.
Power BI reads those feeds, so the report updates itself without a gateway.

## 1. Connect the data (about 10 minutes)
1. Install **Power BI Desktop** (free, Microsoft Store).
2. *Home → Transform data → Manage Parameters → New*: name `BaseUrl`, type Text, value = your site address, e.g. `https://yourname.github.io/gold-news` (no slash at the end).
3. For each block in `queries.pq` (`fnCsv`, `GoldPrices`, `Releases`, `EventStats`, `ThisWeek`, `Market`, `SentimentParts`, `News`): *New Source → Blank Query → Advanced Editor*, paste the block, then rename the query to the name in its header.
4. *Close & Apply*. When asked about privacy levels, choose **Public** for the site.
5. Add the measures from `measures.dax` (*Modeling → New measure*).

## 2. Build the pages
Use a gold accent (#B8860B), green #2E8B57 for "up" and red #C4453C for "down".

**Page 1: Today**
- Cards: `Gold Price`, `Change 12m %`, `Change YTD %`, `Pressure Score` + `Pressure Label`, `News Pulse 24h` + `News Pulse Label`, `Data As Of`.
- Clustered bar: SentimentParts, axis `Signal`, value `points` (conditional colour: red below 0, green above).
- Table: News with `published`, `direction`, `impact`, `title`, `why`, `source`. Sort by `published`, newest first. Set `url` as *Web URL* (Column tools → Data category) and turn on URL icons.
- Slicers: News `direction`, `impact`, `category`.

**Page 2: News calendar**
- Table or card list: ThisWeek `when_pkt`, `title`, `impact`, `forecast`, `previous`, `note`, `avg_move`, `strong_avg`, `strong_p_down`, `weak_avg`, `weak_p_up`.

**Page 3: What moves gold**
- Bar chart: EventStats `name` by `avg_abs_move`, sorted by `rank`.
- Table: EventStats `name`, `avg_abs_move`, `last_year_avg_abs`, `beat_avg`, `beat_p_down`, `miss_avg`, `miss_p_up`, `reliability`.
- Scatter: Releases `surprise_z` (X) vs `gold_1d` (Y), legend `name`, with a slicer on `name`.

**Page 4: 12 months**
- Line chart: GoldPrices `date` / `close`.
- Column chart: Releases filtered to `last_12m = True`, X `release_date`, Y `gold_1d`, legend `name`.

Add a text box on every page: *"For education, not financial advice."*

## 3. Publish and refresh automatically
1. *Home → Publish* to your Power BI workspace (needs a free Microsoft work/school account; sharing needs **Power BI Pro**).
2. In the Power BI Service: dataset → *Settings → Data source credentials* → Anonymous, privacy Public.
3. *Scheduled refresh*: on, 8 times a day (the Pro limit), e.g. every 3 hours to match the site.

## 4. Put it on your website
- **Public embed (Publish to web):** report → *File → Embed report → Publish to web (public)*. Copy the `<iframe>` and paste it into `site/powerbi.html` where it says `PASTE IFRAME HERE`. Anyone with the link can see the data, which is fine here because it's all public. Your organisation's admin must allow Publish to web.
- If Publish to web is blocked (common with work accounts), keep the website's own charts. They show the same data and need no licence.
