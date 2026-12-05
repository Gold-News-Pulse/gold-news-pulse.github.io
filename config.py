"""Central configuration. Values come from the .env file (see .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

OUTPUT_DIR = BASE_DIR / "output"
CACHE_DIR = BASE_DIR / "cache"
OUTPUT_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)

# --- Data ---
FRED_API_KEY = os.getenv("FRED_API_KEY", "").strip()          # free: https://fred.stlouisfed.org/docs/api/api_key.html
HISTORY_YEARS = int(os.getenv("HISTORY_YEARS", "5"))           # how many years of releases to learn from
GOLD_TICKER = os.getenv("GOLD_TICKER", "GC=F")                 # COMEX gold futures (yfinance)
DXY_TICKER = "DX-Y.NYB"
US10Y_TICKER = "^TNX"
CALENDAR_COUNTRIES = [c.strip() for c in os.getenv("CALENDAR_COUNTRIES", "USD").split(",") if c.strip()]
CALENDAR_IMPACTS = ["High", "Medium"]

# --- Claude (optional narrative) ---
USE_CLAUDE = os.getenv("USE_CLAUDE", "true").lower() == "true"
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")

# --- News research (website) ---
NEWS_MODEL = os.getenv("NEWS_MODEL", CLAUDE_MODEL)             # model that reads and scores headlines
NEWS_KEEP_DAYS = int(os.getenv("NEWS_KEEP_DAYS", "7"))         # how long headlines stay on the site
NEWS_MAX_NEW_PER_RUN = int(os.getenv("NEWS_MAX_NEW_PER_RUN", "60"))  # caps Claude cost per run
SITE_DIR = BASE_DIR / "site"
SITE_URL = os.getenv("SITE_URL", "").rstrip("/")               # e.g. https://yourname.github.io/gold-news

# --- WhatsApp via Twilio ---
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")  # Twilio sandbox number
WHATSAPP_TO = os.getenv("WHATSAPP_TO", "")                     # e.g. whatsapp:+923001234567
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")  # e.g. https://xxxx.ngrok-free.app (needed to send chart images)
DAILY_REPORT_TIME = os.getenv("DAILY_REPORT_TIME", "08:00")    # local time HH:MM for the automatic daily report
PORT = int(os.getenv("PORT", "5000"))
