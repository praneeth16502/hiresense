"""Record a ~2-minute captioned walkthrough of the console (needs playwright + a Chromium/Chrome).

python scripts/record_demo.py [--port 8020] [--chrome /path/to/chrome]
Starts the API (with the UI) on a temp database, drives the console, writes docs/demo.webm (and docs/demo.mp4 if ffmpeg exists).
"""
import argparse
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCENES = [
    ("#b4-overview", "A hard-to-fill brief. The must-haves the agent extracted are highlighted.", "scroll", 9),
    (None, "Before every step the harness names the symptom it sees; the agent picks the action that treats it.", "scrollmore", 10),
    ("#b4-shortlist", "Only people who meet every must-have. Each verdict quotes the exact profile line.", "open", 9),
    ("#b4-trace", "Every action is traced: decisions, MCP tool calls, model calls, guards and the audit.", "trace", 7),
    ("#evaluation", "Against a fixed pipeline: 61% lower cost, 0 must-have violations, higher evidence accuracy.", "eval", 9),
    (None, "Drag the threshold: how many verdicts the model double-checks vs. accuracy without it.", "slider", 8),
    ("#live", "Live: a brief with skills the system has never seen (Salesforce, Apex, LWC).", "live", 14),
    (None, "No Salesforce developers in this pool, so nobody is shortlisted: an honest zero, not a false match.", "scrollmore", 7),
]


async def run(base, out_dir, chrome):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=chrome) if chrome else await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1440, "height": 860}, record_video_dir=str(out_dir), record_video_size={"width": 1440, "height": 860})
        pg = await ctx.new_page()
        await pg.goto(base + "/#b4-overview")
        await pg.wait_for_timeout(1200)

        async def caption(text):
            await pg.evaluate("""t => { let c=document.getElementById('cap'); if(!c){ c=document.createElement('div'); c.id='cap';
              c.style.cssText='position:fixed;left:50%;bottom:22px;transform:translateX(-50%);max-width:900px;background:#15202D;color:#fff;padding:12px 18px;border-radius:10px;font:500 17px/1.4 system-ui;z-index:99;box-shadow:0 6px 24px #0004';
              document.body.appendChild(c);} c.textContent=t; }""", text)

        for hash_, text, act, secs in SCENES:
            if hash_:
                await pg.evaluate(f"location.hash='{hash_}'")
                await pg.wait_for_timeout(700)
                await pg.evaluate("window.scrollTo(0,0)")
            await caption(text)
            if act == "scroll":
                await pg.wait_for_timeout(2500)
                await pg.mouse.wheel(0, 500)
            elif act == "scrollmore":
                for _ in range(4):
                    await pg.wait_for_timeout(900)
                    await pg.mouse.wheel(0, 350)
            elif act == "open":
                await pg.wait_for_timeout(1500)
                await pg.click("button.open >> nth=0")
                await pg.wait_for_timeout(1500)
                await pg.mouse.wheel(0, 300)
            elif act == "trace":
                await pg.wait_for_timeout(1500)
                await pg.click("[data-f=decision]")
                await pg.wait_for_timeout(1500)
                await pg.click("ol.tl details >> nth=2")
            elif act == "eval":
                await pg.wait_for_timeout(2500)
                await pg.mouse.wheel(0, 380)
                await pg.wait_for_timeout(1200)
                await pg.click("[data-m=tokens]")
            elif act == "slider":
                el = await pg.query_selector("#thr")
                await el.scroll_into_view_if_needed()
                for v in ("0.65", "0.75", "0.82", "0.9", "0.6"):
                    await pg.fill("#thr", v)
                    await pg.dispatch_event("#thr", "input")
                    await pg.wait_for_timeout(900)
            elif act == "live":
                await pg.wait_for_timeout(800)
                await pg.click("[data-x]")
                await pg.wait_for_timeout(1200)
                await pg.click("#go")
                await pg.wait_for_timeout(1500)
                if await pg.query_selector("#ans"):
                    await pg.click("#ans")
                    await pg.wait_for_timeout(2500)
                if await pg.query_selector("[data-a=keep]"):
                    await pg.click("[data-a=keep]")
                    await pg.wait_for_timeout(2000)
            await pg.wait_for_timeout(max(0, secs * 1000 - 5000))
        await caption("HireSense: adaptive search, evidence-backed verdicts, nothing saved without a human.")
        await pg.wait_for_timeout(3000)
        path = await pg.video.path()
        await ctx.close()
        await b.close()
        return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8020)
    ap.add_argument("--chrome", default=shutil.which("google-chrome") or "")
    a = ap.parse_args()
    env = dict(os.environ, HIRESENSE_DB=str(Path(tempfile.mkdtemp()) / "demo.db"), PYTHONPATH=str(ROOT))
    srv = subprocess.Popen([sys.executable, "-m", "hiresense.api", "--port", str(a.port)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    try:
        tmp = Path(tempfile.mkdtemp())
        webm = asyncio.run(run(f"http://127.0.0.1:{a.port}", tmp, a.chrome or None))
        out = ROOT / "docs" / "demo.webm"
        shutil.move(webm, out)
        print("wrote", out)
        if shutil.which("ffmpeg"):
            mp4 = ROOT / "docs" / "demo.mp4"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out), "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)], check=True)
            out.unlink()
            print("wrote", mp4)
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
