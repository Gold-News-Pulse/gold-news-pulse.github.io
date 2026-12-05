"""Phone-size screenshots of website sections, for the "how to use our site" scenes in the videos.

  python shots.py [base_url]   -> output/shots/<name>.png
Uses headless Microsoft Edge (or Chrome) through the DevTools protocol.
"""
import asyncio
import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

import config

OUT = config.OUTPUT_DIR / "shots"
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
PORT = 9333
# name: (css selector, extra top offset to include, max height in css px)
SHOTS = {
    "top": ("main", 0, 760),
    "nav_cot": ("#cot", -60, 760),
    "cot_stats": ("#cotstats", -10, 900),
    "cot_chart": ("#cotchart", -10, 520),
    "cot_zones": ("#cotzones", -60, 560),
    "cot_steps": ("#cot .cols", -10, 900),
    "outlook": ("#outlook", 0, 760),
    "bankchart": ("#bankchart", -10, 420),
    "scenarios": ("#scenarios", -10, 1100),
}


async def grab(url):
    OUT.mkdir(parents=True, exist_ok=True)
    tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json").read())
    ws_url = next(t["webSocketDebuggerUrl"] for t in tabs if t["type"] == "page")
    async with websockets.connect(ws_url, max_size=50_000_000) as ws:
        n = 0

        async def cmd(method, **params):
            nonlocal n
            n += 1
            await ws.send(json.dumps({"id": n, "method": method, "params": params}))
            while True:
                msg = json.loads(await ws.recv())
                if msg.get("id") == n:
                    return msg.get("result", {})

        await cmd("Emulation.setDeviceMetricsOverride", width=430, height=932, deviceScaleFactor=2.5, mobile=True)
        await cmd("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        await cmd("Page.enable")
        await cmd("Page.navigate", url=url)
        await asyncio.sleep(6)
        for name, (sel, off, maxh) in SHOTS.items():
            r = await cmd("Runtime.evaluate", returnByValue=True, expression=f"""(() => {{
                const e = document.querySelector('{sel}'); if (!e) return null;
                const b = e.getBoundingClientRect();
                return {{x: 0, y: b.top + scrollY, w: innerWidth, h: b.height}}; }})()""")
            b = r.get("result", {}).get("value")
            if not b:
                print("  missing", name)
                continue
            clip = {"x": 0, "y": max(0, b["y"] + off), "width": b["w"], "height": min(maxh, b["h"] - off + 10), "scale": 1}
            shot = await cmd("Page.captureScreenshot", format="png", clip=clip, captureBeyondViewport=True)
            (OUT / f"{name}.png").write_bytes(base64.b64decode(shot["data"]))
            print("  shot", name)


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/"
    exe = next(p for p in BROWSERS if Path(p).exists())
    prof = tempfile.mkdtemp()
    p = subprocess.Popen([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--remote-debugging-port={PORT}",
                          f"--user-data-dir={prof}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=1)
                break
            except Exception:
                time.sleep(0.25)
        asyncio.run(grab(url))
    finally:
        p.terminate()


if __name__ == "__main__":
    main()
