from typing import List, Dict, Any, Tuple

CATEGORY_WEIGHTS = {
    "Functional": 30,
    "Security": 20,
    "Integration": 15,
    "Performance": 15,
    "Accessibility": 10,
    "Visual": 7,
    "SEO": 3
}

def calculate_category_and_overall_score(attempts: List[Dict[str, Any]], test_cases_map: Dict[str, Any], findings: List[Dict[str, Any]]) -> Tuple[float, str, List[Dict[str, Any]]]:
    """
    Computes weighted category scores, severity deductions, and overall letter grade (A+ to F).
    """
    category_buckets: Dict[str, Dict[str, int]] = {}

    for cat in CATEGORY_WEIGHTS.keys():
        category_buckets[cat] = {"passed": 0, "failed": 0, "not_run": 0, "total": 0}

    for attempt in attempts:
        tc = test_cases_map.get(attempt.get("test_case_id"), {})
        cat = tc.get("category", "Functional")
        if cat not in category_buckets:
            cat = "Functional"

        status = attempt.get("status")
        category_buckets[cat]["total"] += 1
        if status == "PASSED":
            category_buckets[cat]["passed"] += 1
        elif status == "FAILED":
            category_buckets[cat]["failed"] += 1
        elif status == "NOT RUN":
            category_buckets[cat]["not_run"] += 1

    # Base score per category based on pass rate
    category_scores = []
    weighted_total = 0.0

    for cat, weight in CATEGORY_WEIGHTS.items():
        data = category_buckets[cat]
        tot = data["total"]
        if tot == 0:
            score = 100.0  # No tests run or failed in this category
        else:
            executed = data["passed"] + data["failed"]
            score = (data["passed"] / executed * 100.0) if executed > 0 else 100.0

        category_scores.append({
            "category": cat,
            "weight_pct": weight,
            "score": round(score, 1),
            "passed_count": data["passed"],
            "failed_count": data["failed"],
            "not_run_count": data["not_run"],
            "total_count": tot
        })

        weighted_total += (score * (weight / 100.0))

    # Apply Severity Deductions
    deduction = 0.0
    for finding in findings:
        sev = finding.get("severity")
        if sev == "CRITICAL":
            deduction += 10.0
        elif sev == "HIGH":
            deduction += 5.0
        elif sev == "MEDIUM":
            deduction += 2.0
        elif sev == "LOW":
            deduction += 0.5

    final_score = max(0.0, min(100.0, round(weighted_total - deduction, 1)))

    # Assign Grade
    if final_score >= 95:
        grade = "A+"
    elif final_score >= 90:
        grade = "A"
    elif final_score >= 80:
        grade = "B"
    elif final_score >= 70:
        grade = "C"
    elif final_score >= 60:
        grade = "D"
    else:
        grade = "F"

    return final_score, grade, category_scores
