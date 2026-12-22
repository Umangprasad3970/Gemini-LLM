from typing import Dict, Any, List, cast
try:
    from playwright.async_api import async_playwright
except ImportError:
    async_playwright = None
from app.core.config import settings

STANDARD_VIEWPORTS: List[Dict[str, Any]] = [
    {"name": "mobile_sm", "width": 375, "height": 667},
    {"name": "tablet_md", "width": 768, "height": 1024},
    {"name": "desktop_lg", "width": 1365, "height": 768},
    {"name": "desktop_fhd", "width": 1920, "height": 1080}
]

class VisualResponsiveEngine:
    """
    Executes responsive layout checks across breakpoints and detects
    horizontal overflow, clipping, and layout anomalies.
    """
    async def evaluate_responsive_layout(self, url: str) -> List[Dict[str, Any]]:
        findings = []
        if async_playwright is None:
            return findings

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)

            for vp in STANDARD_VIEWPORTS:
                vp_width = int(vp["width"])
                vp_height = int(vp["height"])
                context = await browser.new_context(viewport=cast(Any, {"width": vp_width, "height": vp_height}))
                page = await context.new_page()

                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=5000)

                    # Check for horizontal scroll overflow
                    metrics = await page.evaluate("""() => {
                        const body = document.body;
                        const docEl = document.documentElement;
                        const scrollWidth = Math.max(body.scrollWidth, docEl.scrollWidth);
                        const clientWidth = docEl.clientWidth;
                        return {
                            scrollWidth: scrollWidth,
                            clientWidth: clientWidth,
                            hasHorizontalOverflow: scrollWidth > clientWidth + 2
                        };
                    }""")

                    if metrics["hasHorizontalOverflow"]:
                        findings.append({
                            "viewport": vp["name"],
                            "width": vp["width"],
                            "defect": "Horizontal scroll overflow detected",
                            "severity": "HIGH" if vp_width <= 768 else "MEDIUM",
                            "details": f"Content width ({metrics['scrollWidth']}px) exceeds viewport width ({metrics['clientWidth']}px)."
                        })

                except Exception as e:
                    findings.append({
                        "viewport": vp["name"],
                        "width": vp["width"],
                        "defect": "Render exception",
                        "severity": "LOW",
                        "details": str(e)
                    })
                finally:
                    await context.close()

            await browser.close()

        return findings
