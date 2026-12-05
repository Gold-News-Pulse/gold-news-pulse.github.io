"""WhatsApp connection via Twilio: send reports + answer commands you text to the bot."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from flask import Flask, Response, request, send_from_directory
from twilio.request_validator import RequestValidator
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse

import charts
import config
import report
from analysis import run_analysis
from data_sources import EVENTS

HELP = ("*Gold News Agent – commands*\n"
        "report – full analysis + charts\n"
        "sentiment – gold bias score\n"
        "week – this week's high/medium news + scenarios\n"
        "rank – which news moves gold most\n"
        "nfp / cpi / core cpi / ppi / retail / pce / gdp / claims / fomc / unemp – event stats\n"
        "charts – send the curves")

ALIASES = {"nfp": "NFP", "cpi": "CPI", "core cpi": "CORE_CPI", "corecpi": "CORE_CPI", "ppi": "PPI",
           "retail": "RETAIL", "pce": "CORE_PCE", "core pce": "CORE_PCE", "gdp": "GDP", "claims": "CLAIMS",
           "fomc": "FOMC", "fed": "FOMC", "unemp": "UNEMP", "unemployment": "UNEMP"}

_cache: dict = {"t": 0, "result": None, "charts": []}
_lock = threading.Lock()


def get_result(max_age: int = 3600) -> dict:
    with _lock:
        if _cache["result"] is None or time.time() - _cache["t"] > max_age:
            _cache["result"] = run_analysis()
            _cache["charts"] = charts.make_all(_cache["result"])
            _cache["t"] = time.time()
        return _cache["result"]


def twilio_client() -> Client:
    if not (config.TWILIO_ACCOUNT_SID and config.TWILIO_AUTH_TOKEN):
        raise RuntimeError("Set TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN in .env")
    return Client(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)


def send(to: str, messages: list[str], chart_paths: list[str] | None = None) -> None:
    client = twilio_client()
    for m in messages:
        client.messages.create(from_=config.TWILIO_WHATSAPP_FROM, to=to, body=m)
    if chart_paths and config.PUBLIC_BASE_URL:
        for p in chart_paths:
            url = f"{config.PUBLIC_BASE_URL}/charts/{Path(p).name}"
            client.messages.create(from_=config.TWILIO_WHATSAPP_FROM, to=to, body=Path(p).stem.replace("_", " "),
                                   media_url=[url])
    elif chart_paths:
        client.messages.create(from_=config.TWILIO_WHATSAPP_FROM, to=to,
                               body="(Charts saved on the server – set PUBLIC_BASE_URL to receive them here.)")


def answer(text: str) -> tuple[list[str], list[str]]:
    """Map a command to (messages, chart paths)."""
    cmd = text.strip().lower()
    if cmd in ("", "help", "hi", "hello", "menu"):
        return [HELP], []
    r = get_result()
    if cmd in ("report", "gold", "analysis"):
        return report.full_report(r), _cache["charts"]
    if cmd == "sentiment":
        return [report.sentiment_text(r["sentiment"])], []
    if cmd in ("week", "news", "calendar"):
        return report.split_messages(report.week_text(r["scenarios"])), []
    if cmd in ("rank", "ranking"):
        return [report.ranking_text(r["stats"])], []
    if cmd in ("charts", "curve", "curves"):
        return ["Sending charts…"], _cache["charts"]
    key = ALIASES.get(cmd) or (cmd.upper() if cmd.upper() in EVENTS else None)
    if key:
        return [report.event_text(key, r["stats"], r["table"])], []
    return ["Unknown command.\n\n" + HELP], []


def send_daily_report() -> None:
    if not config.WHATSAPP_TO:
        print("[daily] WHATSAPP_TO not set – skipping")
        return
    _cache["t"] = 0  # force fresh data
    r = get_result()
    send(config.WHATSAPP_TO, report.full_report(r), _cache["charts"])
    print("[daily] report sent")


# ---------------------------------------------------------------- web server
app = Flask(__name__)


@app.get("/charts/<path:name>")
def chart_file(name):
    return send_from_directory(config.OUTPUT_DIR, name)


@app.post("/whatsapp")
def whatsapp_webhook():
    # reject requests that did not come from Twilio
    validator = RequestValidator(config.TWILIO_AUTH_TOKEN)
    url = (config.PUBLIC_BASE_URL + "/whatsapp") if config.PUBLIC_BASE_URL else request.url
    if not validator.validate(url, request.form, request.headers.get("X-Twilio-Signature", "")):
        return Response("forbidden", status=403)

    sender, body = request.form.get("From", ""), request.form.get("Body", "")
    resp = MessagingResponse()
    if body.strip().lower() in ("", "help", "hi", "hello", "menu"):
        resp.message(HELP)
        return Response(str(resp), mimetype="application/xml")

    # Twilio waits max ~15s for a reply, analysis can take longer -> reply now, send results async.
    def work():
        try:
            msgs, imgs = answer(body)
            send(sender, msgs, imgs)
        except Exception as exc:
            send(sender, [f"Error: {exc}"])
    threading.Thread(target=work, daemon=True).start()
    resp.message("⏳ Working on it…")
    return Response(str(resp), mimetype="application/xml")


def serve() -> None:
    from apscheduler.schedulers.background import BackgroundScheduler
    hh, mm = config.DAILY_REPORT_TIME.split(":")
    sched = BackgroundScheduler()
    sched.add_job(send_daily_report, "cron", day_of_week="mon-fri", hour=int(hh), minute=int(mm))
    sched.start()
    print(f"Daily report scheduled Mon–Fri {config.DAILY_REPORT_TIME}. Webhook: POST /whatsapp on port {config.PORT}")
    app.run(host="0.0.0.0", port=config.PORT)
