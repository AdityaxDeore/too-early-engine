"""End-to-end smoke: real API (demo mode) + production web build, driven in a real browser.

    pip install playwright && playwright install chromium-headless-shell   # once, outside the project deps
    python scripts/smoke_e2e.py [--shots DIR]

Boots uvicorn on a temp SQLite DB and `next start` built against it, then checks
in Chromium that a live (demo) answer, not the bundled sample, reaches the page:
demo banner, verdict, engine trace, a blocker with dated evidence, a saved
alert, and a no-idea Founder Mode run. Exits non-zero on the first failure.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import ExitStack
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
PY = sys.executable


def wait_http(url: str, seconds: float = 90) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as res:
                if res.status < 500:
                    return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError(f"{url} did not come up")


def start(stack: ExitStack, cmd: list[str], cwd: Path, env: dict[str, str]) -> None:
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    stack.callback(proc.wait, 10)
    stack.callback(proc.terminate)


def visible(page: Page, text: str) -> None:
    expect(page.get_by_text(text).filter(visible=True).first).to_be_visible(timeout=10_000)


def scroll_reveal(page: Page) -> None:
    """Walk down the page so scroll-triggered reveals (the blockers board) fire, as a reader would."""
    height = page.evaluate("document.body.scrollHeight")
    for y in range(0, int(height), 500):
        page.mouse.wheel(0, 500)
        page.wait_for_timeout(60)
    page.wait_for_timeout(1200)


def check_verdict(page: Page, web_url: str, shots: Path | None) -> None:
    page.goto(web_url)
    page.get_by_role("textbox", name="Your idea").fill("smart glasses for navigation")
    page.get_by_role("button", name="Check the record").click()
    expect(page.locator('[data-source="demo"]')).to_be_visible(timeout=30_000)
    assert page.locator('[data-source="sample"]').count() == 0, "fell back to sample data"
    visible(page, "Found 5 earlier attempts")
    steps = page.get_by_role("list", name="Agent steps").locator("li").all_inner_texts()
    names = [s.split()[0].lower() for s in steps]
    assert names == ["retrieve", "historian", "coroner", "scout", "critic", "judge"], names
    scroll_reveal(page)
    visible(page, "Meta Ray-Ban Display")
    visible(page, "Explorer Edition price of about $1,500")
    visible(page, "No dated metric on record for this blocker yet.")
    visible(page, "<= 150 USD (10x below 1500 in 2013)")
    if shots:
        page.screenshot(path=str(shots / f"verdict-{page.viewport_size['width']}.png"), full_page=True)  # type: ignore[index]


def check_alert(page: Page) -> None:
    page.get_by_role("textbox", name="Email").fill("smoke@example.com")
    page.get_by_role("button", name="Watch this condition").click()
    visible(page, "Watching. Alert")


def check_founder_no_idea(page: Page, web_url: str, shots: Path | None) -> None:
    page.goto(web_url)
    page.get_by_role("switch", name="Founder mode").click()
    page.get_by_role("textbox", name="2. Spaces you care about").fill("wearables, glasses")
    page.get_by_role("button", name="Check the record").click()
    expect(page.locator('[data-source="demo"]')).to_be_visible(timeout=30_000)
    visible(page, "No idea given; analysed the closest match")
    scroll_reveal(page)
    visible(page, "Build on Starting price of display smart glasses")
    if shots:
        page.screenshot(path=str(shots / f"founder-{page.viewport_size['width']}.png"), full_page=True)  # type: ignore[index]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=Path, help="write full-page screenshots here")
    parser.add_argument("--skip-build", action="store_true", help="reuse a .next build made by this script (same ports)")
    parser.add_argument("--api-port", type=int, default=8011, help="fixed so a --skip-build rerun matches the baked API URL")
    parser.add_argument("--web-port", type=int, default=3011)
    args = parser.parse_args(argv)
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    api_port, web_port = args.api_port, args.web_port
    api_url, web_url = f"http://127.0.0.1:{api_port}", f"http://127.0.0.1:{web_port}"
    with ExitStack() as stack, tempfile.TemporaryDirectory() as tmp:
        api_env = {
            **os.environ,
            "PYTHONPATH": str(ROOT / "packages" / "engine"),
            "DATABASE_URL": f"sqlite:///{tmp}/smoke.db",
            "DEMO_MODE": "1",
            "CORS_ORIGINS": web_url,
            "RATE_LIMIT_PER_MIN": "1000",
        }
        start(stack, [PY, "-m", "uvicorn", "app.main:create_app", "--factory", "--port", str(api_port)],
              ROOT / "services" / "api", api_env)
        wait_http(f"{api_url}/health")
        web_env = {**os.environ, "NEXT_PUBLIC_API_URL": api_url}
        if not args.skip_build:
            subprocess.run(["npm", "run", "build"], cwd=WEB, env=web_env, check=True, stdout=subprocess.DEVNULL)
        start(stack, ["npx", "next", "start", "-p", str(web_port), "-H", "127.0.0.1"], WEB, web_env)
        wait_http(web_url)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for width, height in ((1280, 900), (390, 844)):
                page = browser.new_page(viewport={"width": width, "height": height})
                errors: list[str] = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                try:
                    check_verdict(page, web_url, args.shots)
                    if width == 1280:
                        check_alert(page)
                    check_founder_no_idea(page, web_url, args.shots)
                except AssertionError:
                    page.screenshot(path=str(Path(tempfile.gettempdir()) / "smoke-failure.png"), full_page=True)
                    print(f"failed at {width}px; screenshot in {tempfile.gettempdir()}/smoke-failure.png; page errors: {errors}")
                    raise
                assert not errors, f"page errors at {width}px: {errors}"
                print(f"ok at {width}px")
            browser.close()
    print("smoke passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
