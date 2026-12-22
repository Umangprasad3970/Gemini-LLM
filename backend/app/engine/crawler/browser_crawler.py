import asyncio
from typing import Dict, Any, List, Optional, cast
try:
    from playwright.async_api import async_playwright
except ImportError:
    async_playwright = None
from app.core.logger import logger
from app.core.config import settings

class BrowserCrawler:
    """
    Renders pages using headless Chromium to discover dynamic SPA routes,
    interactive UI controls, accessibility labels, and internal API calls.
    """
    def __init__(self, viewport: Optional[Dict[str, int]] = None):
        self.viewport = viewport or {"width": 1365, "height": 768}

    async def inspect_page(self, url: str) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "url": url,
            "title": "",
            "elements": [],
            "api_endpoints": [],
            "console_errors": [],
            "render_status": "SUCCESS"
        }

        if async_playwright is None:
            result["render_status"] = "SKIPPED_NO_PLAYWRIGHT"
            return result

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(viewport=cast(Any, self.viewport))
            page = await context.new_page()

            # Listen for console errors
            page.on("console", lambda msg: result["console_errors"].append(msg.text) if msg.type == "error" else None)

            # Listen for network API calls
            def handle_request(req):
                if req.resource_type in ("fetch", "xhr"):
                    result["api_endpoints"].append({
                        "url": req.url,
                        "method": req.method,
                        "headers": dict(req.headers)
                    })
            page.on("request", handle_request)

            try:
                response = await page.goto(url, wait_until="domcontentloaded", timeout=5000)
                result["title"] = await page.title()
                result["status_code"] = response.status if response else 200

                # Extract interactive elements with role and accessible names via in-page script
                elements_data = await page.evaluate("""() => {
                    const items = [];
                    const selectors = 'button, a[href], input, select, textarea, [role="button"], [role="link"], [role="tab"], [role="dialog"], [role="searchbox"]';
                    const nodes = document.querySelectorAll(selectors);
                    
                    let idx = 0;
                    for (const el of nodes) {
                        if (idx > 100) break; // guardrail
                        const rect = el.getBoundingClientRect();
                        const isVisible = rect.width > 0 && rect.height > 0 && window.getComputedStyle(el).visibility !== 'hidden';
                        if (!isVisible) continue;

                        let role = el.getAttribute('role') || el.tagName.toLowerCase();
                        let accessibleName = el.getAttribute('aria-label') || el.innerText || el.getAttribute('placeholder') || el.getAttribute('name') || '';
                        accessibleName = accessibleName.trim().slice(0, 100);

                        let tag = el.tagName.toLowerCase();
                        let inputType = el.getAttribute('type') || '';
                        let isInteractive = true;

                        // Assess risk level based on text
                        let risk = 'LOW';
                        const lowerName = (accessibleName + ' ' + (el.id || '')).toLowerCase();
                        if (lowerName.includes('delete') || lowerName.includes('remove') || lowerName.includes('drop')) {
                            risk = 'CRITICAL';
                        } else if (lowerName.includes('pay') || lowerName.includes('buy') || lowerName.includes('checkout') || lowerName.includes('transfer')) {
                            risk = 'HIGH';
                        } else if (tag === 'form' || tag === 'input' && inputType === 'password') {
                            risk = 'MEDIUM';
                        }

                        // Locator candidates
                        const locators = [];
                        if (accessibleName) {
                            locators.push({ type: 'role_name', value: `${role}[name="${accessibleName}"]` });
                        }
                        if (el.id) {
                            locators.push({ type: 'id', value: `#${el.id}` });
                        }
                        if (el.getAttribute('data-testid')) {
                            locators.push({ type: 'testid', value: `[data-testid="${el.getAttribute('data-testid')}"]` });
                        }

                        items.push({
                            stable_key: `${tag}_${idx}_${accessibleName.slice(0, 20)}`,
                            tag_name: tag,
                            role: role,
                            accessible_name: accessibleName,
                            locator_candidates: locators,
                            bounds: { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
                            is_interactive: isInteractive,
                            risk_level: risk
                        });
                        idx++;
                    }
                    return items;
                }""")

                result["elements"] = elements_data

            except Exception as e:
                logger.error(f"Browser inspection failed for {url}: {e}")
                result["render_status"] = "ERROR"
                result["error"] = str(e)
            finally:
                await browser.close()

        return result
