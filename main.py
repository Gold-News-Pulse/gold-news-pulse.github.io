"""Gold News Agent.

  python main.py report          # run analysis, print report, save charts to output/
  python main.py event nfp       # stats for one event
  python main.py send            # send full report to WHATSAPP_TO
  python main.py serve           # WhatsApp bot webhook + automatic daily report
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    import whatsapp_bot as bot

    if cmd == "report":
        msgs, imgs = bot.answer("report")
        print("\n\n".join(msgs))
        print("\nCharts:\n" + "\n".join(imgs))
        # Also save the event table for your own analysis in Excel
        import config
        bot.get_result()["table"].to_csv(config.OUTPUT_DIR / "event_reactions.csv", index=False)
        bot.get_result()["stats"].to_csv(config.OUTPUT_DIR / "event_stats.csv")
    elif cmd == "event":
        msgs, _ = bot.answer(" ".join(sys.argv[2:]) or "nfp")
        print("\n".join(msgs))
    elif cmd == "send":
        bot.send_daily_report()
    elif cmd == "serve":
        bot.serve()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
