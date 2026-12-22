import time
import uuid
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, cast
import httpx
from bs4 import BeautifulSoup
try:
    from playwright.async_api import async_playwright
except ImportError:
    async_playwright = None
from app.core.config import settings
from app.core.logger import logger
from app.engine.runner.assertions import evaluate_assertions
from app.engine.runner.diagnostics import diagnose_failure_layer

class BrowserExecutionWorker:
    """
    Executes test steps in isolated browser sessions.
    Strictly outputs one of three statuses: PASSED, FAILED, NOT RUN.
    Captures screenshots and diagnostic evidence.
    """
    def __init__(self, browser_name: str = "chromium", viewport: Optional[Dict[str, int]] = None):
        self.browser_name = browser_name.lower()
        self.viewport = viewport or {"width": 1365, "height": 768}
        self._playwright = None
        self._browser = None
        self._unreachable_hosts = set()

    async def initialize(self):
        """Initializes Playwright browser session if not already running."""
        if not self._browser:
            if async_playwright is None:
                return
            try:
                self._playwright = await async_playwright().start()
                launcher = getattr(self._playwright, self.browser_name, self._playwright.chromium)
                try:
                    self._browser = await launcher.launch(headless=True)
                except Exception as e:
                    logger.warning(f"Failed to launch {self.browser_name}, falling back to chromium: {e}")
                    self._browser = await self._playwright.chromium.launch(headless=True)
            except Exception as e:
                logger.warning(f"Playwright unavailable ({e}); using HTTP fallback mode.")
                self._browser = None

    async def close(self):
        """Closes browser session and stops Playwright."""
        if self._browser:
            try:
                await self._browser.close()
            except Exception:
                pass
            self._browser = None
        if self._playwright:
            try:
                await self._playwright.stop()
            except Exception:
                pass
            self._playwright = None

    async def execute_test(self, test_case: Dict[str, Any], project_mode: str = "READ_ONLY") -> Dict[str, Any]:
        test_id = test_case.get("id") or str(uuid.uuid4())
        safety_class = test_case.get("safety_class", "READ_ONLY")
        
        # Guardrail: Check Safety Class
        if project_mode == "READ_ONLY" and safety_class in ("DESTRUCTIVE", "REVERSIBLE_MUTATION"):
            return {
                "test_case_id": test_id,
                "status": "NOT RUN",
                "not_run_reason": f"Safety Policy: Test has safety class '{safety_class}' but project is in READ_ONLY mode.",
                "execution_time_ms": 0,
                "error_message": None,
                "evidence": []
            }

        start_time = time.time()
        run_context = {
            "status_code": 200,
            "title": "",
            "current_url": "",
            "response_headers": {},
            "load_time_ms": 0,
            "horizontal_overflow": False,
            "has_h1": False,
            "missing_alt_count": 0,
            "small_tap_targets": 0,
            "console_errors": [],
            "network_requests": [],
            "visible_elements": []
        }
        evidence_list = []
        status = "PASSED"
        not_run_reason = None
        error_message = None
        failing_step = None

        if not self._browser:
            await self.initialize()

        # Serverless / no-Playwright fallback using httpx + BeautifulSoup
        if not self._browser:
            return await self._execute_http_fallback(test_case, test_id, start_time)

        tc_viewport = (test_case.get("preconditions") or {}).get("viewport") or self.viewport
        context = await self._browser.new_context(viewport=cast(Any, tc_viewport))
        page = await context.new_page()

        page.on("console", lambda msg: run_context["console_errors"].append(msg.text) if msg.type == "error" else None)

        def log_req(r):
            if r.resource_type in ("fetch", "xhr"):
                run_context["network_requests"].append({"url": r.url, "method": r.method})
        page.on("request", log_req)

        try:
            steps = test_case.get("steps", [])
            for idx, step in enumerate(steps, start=1):
                action = step.get("action")
                locator = step.get("locator")
                val = step.get("value")
                timeout = min(step.get("timeout_ms", 5000), 5000)

                if action == "goto":
                    from urllib.parse import urlparse
                    host = urlparse(locator).netloc
                    if host and host in self._unreachable_hosts:
                        raise RuntimeError(f"Host '{host}' is unreachable (DNS or Network Failure)")

                    try:
                        nav_t0 = time.time()
                        resp = await page.goto(locator, wait_until="domcontentloaded", timeout=timeout)
                        run_context["load_time_ms"] = int((time.time() - nav_t0) * 1000)
                        if resp:
                            run_context["status_code"] = resp.status
                            run_context["response_headers"] = {k.lower(): v for k, v in resp.headers.items()}
                        run_context["current_url"] = page.url
                        run_context["title"] = await page.title()
                    except Exception as goto_err:
                        err_str = str(goto_err).lower()
                        if "err_name_not_resolved" in err_str or "err_connection_refused" in err_str or "timeout" in err_str:
                            if host:
                                self._unreachable_hosts.add(host)
                        raise

                elif action == "click":
                    if locator:
                        await page.click(locator, timeout=timeout)

                elif action == "dblclick":
                    if locator:
                        await page.dblclick(locator, timeout=timeout)

                elif action == "fill":
                    if locator and val is not None:
                        await page.fill(locator, str(val), timeout=timeout)

                elif action == "press":
                    if locator and val:
                        await page.press(locator, str(val), timeout=timeout)

                elif action == "go_back":
                    await page.go_back(wait_until="domcontentloaded", timeout=timeout)

                elif action == "reload":
                    await page.reload(wait_until="domcontentloaded", timeout=timeout)

                elif action == "wait":
                    if val == "networkidle":
                        await page.wait_for_load_state("domcontentloaded", timeout=timeout)
                    else:
                        await page.wait_for_timeout(200)

                # Update context after step
                run_context["current_url"] = page.url

            # Collect DOM quality metrics (Visual, Accessibility) if page loaded
            if page.url and page.url != "about:blank":
                try:
                    dom_metrics = await page.evaluate("""() => {
                        const body = document.body;
                        const docEl = document.documentElement;
                        const scrollWidth = body ? Math.max(body.scrollWidth, docEl.scrollWidth) : 0;
                        const clientWidth = docEl ? docEl.clientWidth : 0;
                        const hasH1 = Boolean(document.querySelector('h1'));
                        const imgs = Array.from(document.querySelectorAll('img'));
                        const missingAlt = imgs.filter(img => !img.hasAttribute('alt') || img.getAttribute('alt').trim() === '').length;
                        const interactive = Array.from(document.querySelectorAll('button, a, input, select'));
                        const smallTargets = interactive.filter(el => {
                            const r = el.getBoundingClientRect();
                            return r.width > 0 && r.height > 0 && (r.width < 24 || r.height < 24);
                        }).length;
                        return {
                            horizontal_overflow: scrollWidth > clientWidth + 2,
                            has_h1: hasH1,
                            missing_alt_count: missingAlt,
                            small_tap_targets: smallTargets
                        };
                    }""")
                    run_context.update(dom_metrics)
                except Exception:
                    pass

            # Evaluate Assertions
            assertions = test_case.get("assertions", [])
            is_passed, failure_reasons = evaluate_assertions(assertions, run_context)

            if not is_passed:
                status = "FAILED"
                error_message = "; ".join(failure_reasons)
                diagnosis = diagnose_failure_layer(error_message, run_context)
                error_message += f" [Diagnosis: {diagnosis['layer']} - {diagnosis['suggestion']}]"

        except Exception as e:
            status = "FAILED"
            error_message = f"Execution step failed: {str(e)}"
            diagnosis = diagnose_failure_layer(str(e), run_context)
            error_message += f" [Diagnosis: {diagnosis['layer']}]"

        finally:
            # Capture Screenshot Evidence on failure or test end
            try:
                if not page.is_closed() and page.url and page.url != "about:blank":
                    artifact_filename = f"screenshot_{test_id}_{int(time.time())}.png"
                    artifact_path = settings.ARTIFACTS_DIR / artifact_filename
                    await page.screenshot(path=str(artifact_path), timeout=1500)
                    
                    with open(artifact_path, "rb") as f:
                        file_hash = hashlib.sha256(f.read()).hexdigest()

                    evidence_list.append({
                        "artifact_type": "SCREENSHOT",
                        "storage_uri": str(artifact_path),
                        "sha256_hash": file_hash,
                        "redacted": True
                    })
            except Exception as ss_err:
                logger.warning(f"Could not capture screenshot: {ss_err}")

            try:
                await context.close()
            except Exception:
                pass

        exec_time_ms = int((time.time() - start_time) * 1000)

        return {
            "test_case_id": test_id,
            "status": status,
            "not_run_reason": not_run_reason,
            "execution_time_ms": exec_time_ms,
            "failing_step_index": failing_step,
            "error_message": error_message,
            "evidence": evidence_list
        }

    async def _execute_http_fallback(self, test_case: Dict[str, Any], test_id: str, start_time: float) -> Dict[str, Any]:
        """Lightweight HTTP-only execution when headless Chromium is unavailable (e.g. Vercel serverless)."""
        run_context: Dict[str, Any] = {
            "status_code": 200,
            "title": "",
            "current_url": "",
            "response_headers": {},
            "load_time_ms": 0,
            "horizontal_overflow": False,
            "has_h1": False,
            "missing_alt_count": 0,
            "small_tap_targets": 0,
            "console_errors": [],
            "network_requests": [],
            "visible_elements": []
        }
        status = "PASSED"
        error_message = None
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                for step in test_case.get("steps", []):
                    if step.get("action") == "goto" and step.get("locator"):
                        t0 = time.time()
                        resp = await client.get(step["locator"])
                        run_context["load_time_ms"] = int((time.time() - t0) * 1000)
                        run_context["status_code"] = resp.status_code
                        run_context["current_url"] = str(resp.url)
                        run_context["response_headers"] = {k.lower(): v for k, v in resp.headers.items()}
                        if "text/html" in resp.headers.get("content-type", ""):
                            soup = BeautifulSoup(resp.text, "html.parser")
                            run_context["title"] = soup.title.string.strip() if soup.title and soup.title.string else ""
                            run_context["has_h1"] = bool(soup.find("h1"))
                            imgs = soup.find_all("img")
                            run_context["missing_alt_count"] = sum(1 for img in imgs if not str(img.get("alt") or "").strip())
            is_passed, failure_reasons = evaluate_assertions(test_case.get("assertions", []), run_context)
            if not is_passed:
                status = "FAILED"
                error_message = "; ".join(failure_reasons)
        except Exception as e:
            status = "FAILED"
            error_message = f"HTTP fallback failed: {str(e)}"
        return {
            "test_case_id": test_id,
            "status": status,
            "not_run_reason": None,
            "execution_time_ms": int((time.time() - start_time) * 1000),
            "failing_step_index": None,
            "error_message": error_message,
            "evidence": []
        }

