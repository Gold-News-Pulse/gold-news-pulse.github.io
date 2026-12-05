# Gold News Agent

Fetches high and medium impact US news (NFP, CPI, Core CPI, PPI, Retail Sales, Core PCE, GDP, Jobless Claims, Unemployment, FOMC). It measures how gold reacted to every release over the last 5 years, draws the curves, gives a sentiment score and sends it all to your WhatsApp.

## What it produces
| Output | What it tells you |
|---|---|
| **Sentiment score** (-100 to +100) | BULLISH / NEUTRAL / BEARISH for gold, built from the trend (SMA50/200), 20-day momentum, the dollar (DXY), the US 10Y yield and the last 30 days of data surprises |
| **This week's news + scenarios** | For each high/medium event: how much gold usually moves (±%), what it did on average after a USD-strong print (hot/strong) and after a USD-weak print, and how often it went that way |
| `output/gold_year_curve.png` | Gold over 12 months, with every major release marked. Dot size and colour show the move on the release day |
| `output/event_reaction_curves.png` | One whole-year curve per news type: the gold move on each release, plus the running total |
| `output/event_impact.png` | Ranking of which news moves gold the most |
| `output/surprise_vs_gold.png` | Surprise size against the gold move, with the sensitivity (% gold per 1σ surprise) |
| `output/event_reactions.csv`, `event_stats.csv` | Raw data you can open in Excel |
| **AI outlook** (optional) | Claude writes a short summary of the numbers above |

## Website (self-updating, free hosting)
`site/` is a complete website: live gold sentiment, AI-scored headlines from Google News, GDELT and the Fed, this week's US calendar, 5 years of release reactions, and a Power BI page. `python build_site.py` refreshes all its data and the Power BI CSV feeds (`site/data/csv/`).

**Put it online with GitHub (one-time, about 15 minutes):**
1. Create a free GitHub account and a new **public** repository, e.g. `gold-news`.
2. Upload this folder to it (GitHub Desktop is easiest). `.gitignore` keeps `.env` (your keys) out.
3. Repository → *Settings → Secrets and variables → Actions*:
   - Secrets: `FRED_API_KEY` (your FRED key), `ANTHROPIC_API_KEY` (from console.anthropic.com, for the AI headline reading).
   - Variables (optional): `SITE_URL` = `https://YOURNAME.github.io/gold-news`.
4. *Settings → Pages → Source: GitHub Actions*.
5. *Actions → Update website → Run workflow*. After that it runs by itself every 3 hours.

**Custom domain:** buy one (e.g. goldnewspulse.com), then *Settings → Pages → Custom domain*.
**Earning:** apply for Google AdSense once the site has some content and visitors. Paste their script where `index.html` says `ADS:`, and their ad units into the `<div class="ad-slot">` blocks, removing `hidden`.
**Cost:** hosting is free. Claude reads up to 60 new headlines per run (8 runs a day); set the variable `NEWS_MODEL` to a cheaper model if you want to lower the cost.

**Power BI:** see `powerbi/POWERBI_GUIDE.md`. The report reads the site's CSV feeds, so it refreshes in the Power BI Service without a gateway.

## Online dashboard
`python export_dashboard.py` writes fresh data files to `output/dashboard/`. To refresh the dashboard, ask Claude to upload them again (the page itself, `dashboard/index.html`, `style.css` and `app.js`, doesn't change).

## Setup (Windows)
```powershell
pip install -r requirements.txt
copy .env.example .env      # then fill in .env
python main.py report       # test: prints report + saves charts
```

1. **FRED key (required, free):** https://fred.stlouisfed.org/docs/api/api_key.html → `FRED_API_KEY`
2. **Claude (optional):** run `ant auth login`, or set `ANTHROPIC_API_KEY` from console.anthropic.com. Set `USE_CLAUDE=false` to skip it.
3. **WhatsApp (Twilio):**
   - Sign up at twilio.com, then go to *Messaging → Try it out → Send a WhatsApp message* and join the sandbox from your phone (send the `join xxx` code).
   - Copy the Account SID and Auth Token into `.env`, and set `WHATSAPP_TO=whatsapp:+92…` (your number).
   - Test: `python main.py send`

## Chat with it on WhatsApp
```powershell
python main.py serve            # starts bot + daily report (Mon–Fri at DAILY_REPORT_TIME)
ngrok http 5000                 # in another terminal; copy the https URL
```
Set `PUBLIC_BASE_URL=https://xxxx.ngrok-free.app` in `.env` and restart. In the Twilio sandbox settings, set **"When a message comes in"** to `https://xxxx.ngrok-free.app/whatsapp` (POST).

Then message the bot: `report`, `sentiment`, `week`, `rank`, `charts`, `nfp`, `cpi`, `core cpi`, `ppi`, `retail`, `pce`, `gdp`, `claims`, `fomc`, `help`.

To run it 24/7, deploy to any small server (Render, Railway, a VPS) instead of ngrok.

## How the numbers are calculated (and limits)
- **Gold reaction** = % change from the close before the release to the close on release day (COMEX gold futures `GC=F`, Yahoo Finance).
- **Release dates** come from ALFRED (the exact first-release date of each data point).
- **Surprise:** free sources don't keep consensus forecasts, so "surprise" here means how far a print was from its recent normal, in standard deviations (+ = USD-strong). The weekly calendar's forecast/previous are shown next to each scenario so you can judge the actual surprise yourself.
- **FOMC:** only meetings where the rate changed are captured, not holds.
- **The calendar** (ForexFactory weekly feed) also lists events with no history in the model (ISM, JOLTS, AHE, UoM). These appear without scenario stats.
- Daily closes include other news from the same day, so treat this as statistics, not a signal. **Not financial advice.**
