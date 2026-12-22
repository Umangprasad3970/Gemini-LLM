import hashlib
from typing import List, Dict, Any

def normalize_error_signature(category: str, title: str, error_message: str) -> str:
    """Computes a stable hash signature to cluster duplicate errors across pages."""
    raw = f"{category.strip().lower()}:{title.strip().lower()}:{error_message.strip().lower()[:100]}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()

def cluster_defects(test_attempts: List[Dict[str, Any]], test_cases_map: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Groups failing attempts into deduplicated Finding records,
    aggregating all affected URLs under a single defect.
    """
    findings_by_sig = {}

    for attempt in test_attempts:
        if attempt.get("status") != "FAILED":
            continue

        tc_id = attempt.get("test_case_id")
        tc = test_cases_map.get(tc_id, {})
        category = tc.get("category", "Functional")
        title = tc.get("title", "Test Failure")
        error_msg = attempt.get("error_message", "Assertion failed")

        sig = normalize_error_signature(category, title, error_msg)
        page_url = tc.get("preconditions", {}).get("url") or tc.get("preconditions", {}).get("base_url", "unknown")

        # Determine severity
        severity = "MEDIUM"
        err_lower = error_msg.lower()
        if "500" in err_lower or "crash" in err_lower or "security" in err_lower or category == "Security":
            severity = "CRITICAL"
        elif "fatal" in err_lower or "404" in err_lower or "login" in err_lower:
            severity = "HIGH"
        elif "overflow" in err_lower or "spacing" in err_lower or category == "Visual":
            severity = "LOW"

        if sig not in findings_by_sig:
            findings_by_sig[sig] = {
                "run_id": attempt.get("run_id"),
                "test_case_id": tc_id,
                "severity": severity,
                "title": f"Defect: {title}",
                "normalized_signature": sig,
                "reproducibility": "CONFIRMED",
                "review_status": "NEW",
                "affected_urls": [page_url],
                "remediation_suggestion": f"Investigate {category} assertion failure in: {error_msg}"
            }
        else:
            if page_url not in findings_by_sig[sig]["affected_urls"]:
                findings_by_sig[sig]["affected_urls"].append(page_url)

    return list(findings_by_sig.values())
