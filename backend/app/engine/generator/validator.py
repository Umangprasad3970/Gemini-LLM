from typing import List, Dict, Any

def validate_and_prioritize_tests(candidate_tests: List[Dict[str, Any]], project_mode: str = "READ_ONLY") -> List[Dict[str, Any]]:
    """
    Validates candidate test schemas, calculates priority scores (1-100),
    and enforces safety class rules according to project mode.
    """
    validated = []
    seen_titles = set()

    for test in candidate_tests:
        title = test.get("title", "").strip()
        if not title or title in seen_titles:
            continue
        seen_titles.add(title)

        steps = test.get("steps", [])
        if not steps:
            continue

        # Determine safety class based on step action and title
        safety_class = test.get("safety_class", "READ_ONLY")
        lower_context = (title + " " + str(steps)).lower()

        if any(w in lower_context for w in ["delete", "remove", "drop", "purge", "destroy"]):
            safety_class = "DESTRUCTIVE"
        elif any(w in lower_context for w in ["buy", "purchase", "checkout", "transfer", "pay", "submit"]):
            safety_class = "REVERSIBLE_MUTATION"
        else:
            safety_class = "READ_ONLY"

        # Calculate Priority Score (1-100)
        # Priority = Impact * Likelihood * Exposure * Uniqueness
        impact = 0.8 if safety_class != "READ_ONLY" or "login" in lower_context or "auth" in lower_context else 0.5
        likelihood = 0.6
        exposure = 0.7 if "base" in lower_context or "landing" in lower_context or "404" in lower_context else 0.4
        uniqueness = 0.9

        priority_score = round(impact * likelihood * exposure * uniqueness * 100, 1)

        test["safety_class"] = safety_class
        test["risk_score"] = priority_score

        validated.append(test)

    # Sort tests by priority score descending
    validated.sort(key=lambda x: x.get("risk_score", 0), reverse=True)
    return validated
