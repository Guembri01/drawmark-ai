"""DrawMark AI screenshot harness.

Drives the live app (Vite dev on :5033, FastAPI on :8033) with Playwright,
logs in as the demo admin, walks the key routes, and saves PNGs under
`project-audit/screenshots/v2/`. Designed to showcase the new design system
and the AI features that the prior captures missed.

Run from the project root (or from anywhere — paths are resolved relative
to this file):

    .venv\\Scripts\\python backend\\scripts\\take_screenshots.py

Prerequisites:
    pip install playwright==1.49.0
    playwright install chromium
    # backend running on :8033 (uvicorn app.main:app --port 8033)
    # frontend running on :5033 (npm run dev)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

try:
    from playwright.async_api import async_playwright, Page  # type: ignore
except ImportError:
    sys.stderr.write(
        "Playwright is not installed. Run:\n"
        "    pip install playwright==1.49.0\n"
        "    playwright install chromium\n"
    )
    raise SystemExit(2)


ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "project-audit" / "screenshots" / "v2"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Demo credentials seeded by backend/seed_data.py. The duplicate user
# admin@drawmark.test was added so the login "Try demo" CTA works.
DEMO_EMAIL = "admin@drawmark.test"
DEMO_PASSWORD = "password123"

# Fallback creds if the .test user doesn't exist yet (older seed).
FALLBACK_CREDS = [
    ("admin@drawmark.ai", "Admin123!"),
    ("examiner@drawmark.test", "SecurePass123!"),
]


async def _login(page: Page, frontend_url: str) -> None:
    await page.goto(f"{frontend_url}/login", wait_until="networkidle")
    await page.wait_for_selector("input[type=email]")
    # Try the demo button if present — it triggers the prefilled login.
    demo_btn = page.get_by_role("button", name="Try the demo")
    if await demo_btn.count():
        await demo_btn.click()
    else:
        await page.fill("input[type=email]", DEMO_EMAIL)
        await page.fill("input[type=password]", DEMO_PASSWORD)
        await page.get_by_role("button", name="Sign In").click()

    # Either we hit the dashboard or we need to fall back.
    for _ in range(20):
        if "/login" not in page.url:
            break
        await page.wait_for_timeout(250)
    if "/login" in page.url:
        for email, pwd in FALLBACK_CREDS:
            await page.fill("input[type=email]", email)
            await page.fill("input[type=password]", pwd)
            await page.get_by_role("button", name="Sign In").click()
            await page.wait_for_timeout(800)
            if "/login" not in page.url:
                return
        raise RuntimeError("Could not log in with demo or fallback credentials.")


async def _shot(page: Page, name: str, *, full_page: bool = True) -> Path:
    path = OUT_DIR / f"{name}.png"
    await page.wait_for_timeout(400)  # let animations settle
    await page.screenshot(path=str(path), full_page=full_page)
    print(f"  -> {path.relative_to(ROOT)}")
    return path


async def _projects_index(api_base: str, token: str | None) -> list[dict[str, Any]]:
    """Pull the project list straight from the API so we can navigate to
    each detail page even when the URL pattern uses a numeric id."""
    import urllib.request

    req = urllib.request.Request(f"{api_base}/projects/?limit=20")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


async def run(frontend_url: str, api_base: str) -> int:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2,  # retina
        )
        page = await ctx.new_page()

        # 1. Login (pre-auth)
        await page.goto(f"{frontend_url}/login", wait_until="networkidle")
        await _shot(page, "01_login")

        # 2. Authenticate, then walk the app
        await _login(page, frontend_url)

        # 3. Dashboard
        await page.goto(f"{frontend_url}/", wait_until="networkidle")
        await _shot(page, "02_dashboard")

        # 4. Projects list
        await page.goto(f"{frontend_url}/projects", wait_until="networkidle")
        await _shot(page, "03_projects")

        # 5. Analytics
        await page.goto(f"{frontend_url}/analytics", wait_until="networkidle")
        await _shot(page, "04_analytics")

        # 6. Project detail — navigate by clicking rows in the /projects
        #    page, not by hitting the API directly (avoids token plumbing).
        await page.goto(f"{frontend_url}/projects", wait_until="networkidle")
        await page.wait_for_timeout(600)

        # Each row in the projects table has a "View →" link. Collect their hrefs.
        project_hrefs = await page.eval_on_selector_all(
            "a[href^='/projects/']",
            "els => Array.from(new Set(els.map(e => e.getAttribute('href')))).filter(h => h.match(/^\\/projects\\/\\d+$/))",
        )
        print(f"  found {len(project_hrefs)} project links")

        for i, href in enumerate(project_hrefs[:3]):
            slug = f"05_{i+1}_project{href.replace('/projects/', '_')}"
            await page.goto(f"{frontend_url}{href}", wait_until="networkidle")
            await page.wait_for_timeout(500)
            await _shot(page, slug)

            # Try the AI regenerate flow once so the screenshot captures
            # the typewriter "Analyzing IBC, ADA, NFPA, ASHRAE…" state.
            try:
                regen = page.get_by_role("button", name="Regenerate")
                if await regen.count():
                    await regen.first.click()
                    await page.wait_for_timeout(900)  # mid-typewriter
                    await _shot(page, f"{slug}_ai_regenerate")
            except Exception:
                pass

            # Standard filter pills: IBC, ADA, NFPA, ASHRAE
            for standard in ("IBC", "ADA", "NFPA", "ASHRAE"):
                try:
                    btn = page.get_by_role("button", name=standard, exact=True).first
                    if await btn.count():
                        await btn.click()
                        await page.wait_for_timeout(300)
                        await _shot(page, f"{slug}_tab_{standard.lower()}")
                except Exception:
                    pass

        await browser.close()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frontend", default="http://localhost:5033")
    ap.add_argument("--api", default="http://localhost:8033/api/v1")
    args = ap.parse_args()
    print(f"Capturing screenshots from {args.frontend} -> {OUT_DIR}")
    return asyncio.run(run(args.frontend, args.api))


if __name__ == "__main__":
    raise SystemExit(main())
