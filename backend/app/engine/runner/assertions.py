from typing import Dict, Any, List, Tuple
from urllib.parse import urlparse

def evaluate_assertions(assertions: List[Dict[str, Any]], run_context: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Evaluates deterministic assertions against browser run context.
    Returns (is_passed: bool, failure_reasons: List[str]).
    """
    failure_reasons = []

    for assertion in assertions:
        a_type = assertion.get("assertion_type")
        expected = assertion.get("expected")
        target = assertion.get("target")

        if a_type == "status_code":
            actual_status = run_context.get("status_code")
            if actual_status != expected:
                failure_reasons.append(f"HTTP Status code mismatch: expected {expected}, got {actual_status}")

        elif a_type == "title_non_empty":
            title = run_context.get("title", "").strip()
            if not title:
                failure_reasons.append("Page title is empty or missing")

        elif a_type in ("no_fatal_console_errors", "no_console_errors", "no_uncaught_js_exception"):
            console_errors = run_context.get("console_errors", [])
            # Filter out non-fatal or third-party ads
            fatal_errors = [e for e in console_errors if "uncaught" in e.lower() or "syntaxerror" in e.lower() or "typeerror" in e.lower()]
            if fatal_errors:
                failure_reasons.append(f"Fatal JavaScript runtime errors detected: {'; '.join(fatal_errors[:3])}")

        elif a_type == "url_matches":
            current_url = run_context.get("current_url", "")
            if expected not in current_url:
                failure_reasons.append(f"URL mismatch: expected substring '{expected}', got '{current_url}'")

        elif a_type == "element_visible":
            visible_elements = run_context.get("visible_elements", [])
            if target and target not in visible_elements and target != "body":
                failure_reasons.append(f"Required element '{target}' was not visible on the page")

        elif a_type == "header_present":
            headers = run_context.get("response_headers", {})
            if target and target.lower() not in headers:
                failure_reasons.append(f"Missing security HTTP header: {target}")

        elif a_type == "max_load_time_ms":
            load_ms = run_context.get("load_time_ms", 0)
            if expected is not None and load_ms > int(expected):
                failure_reasons.append(f"Page load latency {load_ms}ms exceeded threshold {expected}ms")

        elif a_type == "no_horizontal_overflow":
            if run_context.get("horizontal_overflow", False):
                failure_reasons.append("Horizontal layout overflow detected on viewport")

        elif a_type == "images_have_alt":
            missing = run_context.get("missing_alt_count", 0)
            if missing > 0:
                failure_reasons.append(f"Accessibility defect: {missing} image(s) missing alt attributes")

        elif a_type == "has_h1":
            if not run_context.get("has_h1", False):
                failure_reasons.append("Accessibility/SEO defect: Page missing primary <h1> landmark")

        elif a_type == "min_tap_targets":
            small = run_context.get("small_tap_targets", 0)
            if small > 0:
                failure_reasons.append(f"Mobile usability defect: {small} interactive tap target(s) smaller than 24x24px")

    return len(failure_reasons) == 0, failure_reasons
