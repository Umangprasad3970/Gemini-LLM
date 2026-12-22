import os
import sys
import time
import socket
import subprocess
from pathlib import Path
import pytest
import asyncio
from playwright.async_api import async_playwright


def _is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


@pytest.fixture(scope="module", autouse=True)
def ensure_backend_server():
    """Start uvicorn on 127.0.0.1:8000 for E2E tests if not already running."""
    if _is_port_open("127.0.0.1", 8000):
        yield
        return

    root_dir = Path(__file__).resolve().parents[2]
    backend_dir = root_dir / "backend"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(backend_dir)

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(backend_dir),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    deadline = time.time() + 15.0
    while time.time() < deadline:
        if _is_port_open("127.0.0.1", 8000):
            break
        time.sleep(0.25)
    else:
        proc.terminate()
        raise RuntimeError("Backend server failed to start on 127.0.0.1:8000 within 15s")

    try:
        yield
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

@pytest.mark.asyncio
async def test_frontend_rendering_and_responsiveness():
    """
    Automated browser test validating responsive design across mobile,
    tablet, and desktop viewports, checking for horizontal overflow and element visibility.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        viewports = [
            {"name": "mobile_375", "width": 375, "height": 667},
            {"name": "tablet_768", "width": 768, "height": 1024},
            {"name": "desktop_1280", "width": 1280, "height": 800}
        ]

        for vp in viewports:
            context = await browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
            page = await context.new_page()

            await page.goto("http://127.0.0.1:8000/", wait_until="networkidle")

            # Verify essential UI elements are visible
            assert await page.is_visible("#target-url")
            assert await page.is_visible("#domain-scope")
            assert await page.is_visible("#start-audit-btn")

            # Check horizontal overflow (zero horizontal scrollbar)
            overflow_data = await page.evaluate("""() => {
                const body = document.body;
                const docEl = document.documentElement;
                const scrollWidth = Math.max(body.scrollWidth, docEl.scrollWidth);
                const clientWidth = docEl.clientWidth;
                return {
                    scrollWidth: scrollWidth,
                    clientWidth: clientWidth,
                    hasOverflow: scrollWidth > clientWidth + 2
                };
            }""")

            assert not overflow_data["hasOverflow"], (
                f"Horizontal overflow detected on viewport {vp['name']}: "
                f"scrollWidth={overflow_data['scrollWidth']}px > clientWidth={overflow_data['clientWidth']}px"
            )

            await context.close()

        await browser.close()

@pytest.mark.asyncio
async def test_input_auto_inference():
    """
    Tests that typing a URL into #target-url automatically infers
    the domain name into #domain-scope.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        page = await context.new_page()

        await page.goto("http://127.0.0.1:8000/", wait_until="networkidle")

        # Type URL into input
        await page.fill("#target-url", "https://example.com/products/view")
        await page.dispatch_event("#target-url", "input")

        # Wait a tick and verify #domain-scope value
        await page.wait_for_timeout(200)
        domain_val = await page.input_value("#domain-scope")
        assert domain_val == "example.com", f"Expected 'example.com', got '{domain_val}'"

        await browser.close()

@pytest.mark.asyncio
async def test_mobile_device_emulation():
    """
    Validates mobile touch and interaction under simulated iPhone/Android environment.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        # Emulate iPhone 12 / Pixel viewport with touch support
        context = await browser.new_context(
            viewport={"width": 390, "height": 844},
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148",
            is_mobile=True,
            has_touch=True
        )
        page = await context.new_page()
        await page.goto("http://127.0.0.1:8000/", wait_until="networkidle")

        # Interact with form elements on touch screen
        await page.tap("#target-url")
        await page.fill("#target-url", "https://test-mobile.com")
        await page.dispatch_event("#target-url", "input")

        domain_val = await page.input_value("#domain-scope")
        assert domain_val == "test-mobile.com"

        await context.close()
        await browser.close()

@pytest.mark.asyncio
async def test_full_autonomous_audit_pipeline():
    """
    Tests the complete end-to-end user journey:
    1. Fill form with URL and domain
    2. Click 'Start Autonomous Audit'
    3. Verify live progress stepper becomes visible
    4. Wait for completion and verify Executive Report renders
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        page = await context.new_page()

        await page.goto("http://127.0.0.1:8000/", wait_until="networkidle")

        # 1. Fill Form
        await page.fill("#target-url", "https://example.com")
        await page.dispatch_event("#target-url", "input")
        await page.fill("#domain-scope", "example.com")

        # 2. Click Start Audit
        await page.click("#start-audit-btn")

        # 3. Verify Progress section displays
        await page.wait_for_selector("#progress-section", state="visible", timeout=5000)
        assert await page.is_visible("#progress-section")

        # 4. Wait for Report Section to appear upon completion
        await page.wait_for_selector("#report-section", state="visible", timeout=90000)

        # 5. Assertions on generated report
        grade_text = await page.inner_text("#rep-grade-badge")
        assert grade_text in ("A+", "A", "B", "C", "D", "F")

        total_stat = await page.inner_text("#stat-total")
        assert int(total_stat) > 0

        # Check Category Scorecard has rows
        rows = await page.locator("#category-tbody tr").count()
        assert rows >= 5

        # Check Export buttons are active
        assert await page.is_visible("#btn-download-html")
        assert await page.is_visible("#btn-download-json")

        await browser.close()

@pytest.mark.asyncio
async def test_rms_monster_audit_web_flow():
    """
    Tests the complete end-to-end user journey specifically for rms.monster:
    1. Navigate to Web UI at http://127.0.0.1:8000/
    2. Input https://rms.monster into #target-url
    3. Auto-infer domain rms.monster
    4. Click Start Autonomous Audit
    5. Wait for report to render and assert results
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        page = await context.new_page()

        await page.goto("http://127.0.0.1:8000/", wait_until="networkidle")

        # 1. Fill Form with rms.monster
        await page.fill("#target-url", "https://rms.monster")
        await page.dispatch_event("#target-url", "input")
        await page.wait_for_timeout(200)
        domain_val = await page.input_value("#domain-scope")
        assert domain_val == "rms.monster"

        # 2. Click Start Audit
        await page.click("#start-audit-btn")

        # 3. Verify Progress section displays
        await page.wait_for_selector("#progress-section", state="visible", timeout=5000)

        # 4. Wait for Report Section to appear upon completion
        await page.wait_for_selector("#report-section", state="visible", timeout=90000)

        # 5. Assertions on generated report for rms.monster
        target_text = await page.inner_text("#rep-target-url")
        assert "rms.monster" in target_text

        grade_text = await page.inner_text("#rep-grade-badge")
        assert grade_text in ("A+", "A", "B", "C", "D", "F")

        total_stat = await page.inner_text("#stat-total")
        assert int(total_stat) > 0

        # Check Category Scorecard has rows
        rows = await page.locator("#category-tbody tr").count()
        assert rows >= 5

        # Check Export buttons are active
        assert await page.is_visible("#btn-download-html")
        assert await page.is_visible("#btn-download-json")

        await browser.close()

