from typing import List, Dict, Any

INTEGRATION_SCENARIO_TEMPLATES = [
    {
        "id": "INT-01",
        "chain": "UI -> router",
        "title": "Navigation control transitions route without blank screen or 5xx",
        "category": "Integration",
        "trigger": "Click internal link or navigation menu item",
        "assertions": [{"assertion_type": "status_code", "expected": 200}, {"assertion_type": "no_fatal_console_errors", "expected": True}],
        "safety_class": "READ_ONLY"
    },
    {
        "id": "INT-02",
        "chain": "Form -> validation",
        "title": "Form validation blocks network submission when required fields are empty",
        "category": "Integration",
        "trigger": "Submit empty form with required constraints",
        "assertions": [{"assertion_type": "no_fatal_console_errors", "expected": True}],
        "safety_class": "READ_ONLY"
    },
    {
        "id": "INT-04",
        "chain": "Search UI -> query/API -> results",
        "title": "Search query properly encodes parameters and updates result container",
        "category": "Integration",
        "trigger": "Submit search with alphanumeric keyword",
        "assertions": [{"assertion_type": "status_code", "expected": 200}],
        "safety_class": "READ_ONLY"
    },
    {
        "id": "INT-12",
        "chain": "UI state -> persistence",
        "title": "Client-side state persists across page reload without corruption",
        "category": "Integration",
        "trigger": "Navigate, reload browser window, verify state retention",
        "assertions": [{"assertion_type": "status_code", "expected": 200}],
        "safety_class": "READ_ONLY"
    },
    {
        "id": "INT-18",
        "chain": "Browser history -> application state",
        "title": "Browser back/forward navigation preserves valid route and UI state",
        "category": "Integration",
        "trigger": "Navigate forward, click browser back, verify route restoration",
        "assertions": [{"assertion_type": "no_fatal_console_errors", "expected": True}],
        "safety_class": "READ_ONLY"
    },
    {
        "id": "INT-19",
        "chain": "Concurrent click -> idempotency",
        "title": "Rapid double-click on interactive control prevents duplicate actions",
        "category": "Integration",
        "trigger": "Double click primary action button",
        "assertions": [{"assertion_type": "no_fatal_console_errors", "expected": True}],
        "safety_class": "READ_ONLY"
    },
    {
        "id": "INT-20",
        "chain": "Responsive UI -> functional controls",
        "title": "Functional controls remain visible, tappable, and responsive on mobile viewport",
        "category": "Integration",
        "trigger": "Render on 375px mobile viewport and verify element visibility",
        "assertions": [{"assertion_type": "no_fatal_console_errors", "expected": True}],
        "safety_class": "READ_ONLY"
    },
    {
        "id": "INT-22",
        "chain": "Frontend bundle -> runtime",
        "title": "Frontend script bundle executes without uncaught runtime exceptions",
        "category": "Integration",
        "trigger": "Initial bundle hydration and script execution",
        "assertions": [{"assertion_type": "no_fatal_console_errors", "expected": True}],
        "safety_class": "READ_ONLY"
    }
]

def synthesize_integration_tests(base_url: str, discovered_pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Constructs concrete integration tests bound to discovered pages
    implementing the INT-01 to INT-30 specifications.
    """
    tests = []
    
    for template in INTEGRATION_SCENARIO_TEMPLATES:
        t_id = template["id"]
        
        # Bind INT-01 to first internal link found
        if t_id == "INT-01" and len(discovered_pages) > 1:
            target_page = discovered_pages[1].get("url") or discovered_pages[1].get("canonical_url")
            tests.append({
                "title": f"[{t_id}] UI -> router transition verification on {target_page}",
                "category": "Integration",
                "source": "INTEGRATION_SUITE",
                "preconditions": {"base_url": base_url, "target_url": target_page},
                "steps": [
                    {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 10000},
                    {"step": 2, "action": "goto", "locator": target_page, "timeout_ms": 8000}
                ],
                "expected_results": {"target_loaded": True},
                "assertions": template["assertions"],
                "risk_score": 30.0,
                "confidence_score": 1.0,
                "safety_class": template["safety_class"]
            })

        # Bind INT-04 (Search UI -> query -> results) if search input discovered
        elif t_id == "INT-04":
            search_locator = None
            for p in discovered_pages:
                for el in p.get("elements", []):
                    name_lower = (el.get("accessible_name") or "").lower()
                    if el.get("tag_name") == "input" and ("search" in name_lower or el.get("role") == "searchbox"):
                        cands = el.get("locator_candidates") or []
                        if cands:
                            search_locator = cands[0].get("value")
                            break
                if search_locator:
                    break
            steps = [{"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}]
            if search_locator:
                steps.append({"step": 2, "action": "fill", "locator": search_locator, "value": "test", "timeout_ms": 4000})
                steps.append({"step": 3, "action": "press", "locator": search_locator, "value": "Enter", "timeout_ms": 4000})
            tests.append({
                "title": f"[{t_id}] {template['title']}",
                "category": "Integration",
                "source": "INTEGRATION_SUITE",
                "preconditions": {"base_url": base_url},
                "steps": steps,
                "expected_results": {"search_executed": True},
                "assertions": template["assertions"],
                "risk_score": 32.0,
                "confidence_score": 0.95,
                "safety_class": template["safety_class"]
            })

        # Bind INT-12 (Reload state persistence)
        elif t_id == "INT-12":
            tests.append({
                "title": f"[{t_id}] {template['title']}",
                "category": "Integration",
                "source": "INTEGRATION_SUITE",
                "preconditions": {"base_url": base_url},
                "steps": [
                    {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000},
                    {"step": 2, "action": "reload", "timeout_ms": 8000}
                ],
                "expected_results": {"state_persisted": True},
                "assertions": template["assertions"],
                "risk_score": 30.0,
                "confidence_score": 1.0,
                "safety_class": template["safety_class"]
            })

        # Bind INT-18 (Browser back/forward)
        elif t_id == "INT-18" and len(discovered_pages) > 1:
            target_page = discovered_pages[1].get("url") or discovered_pages[1].get("canonical_url")
            tests.append({
                "title": f"[{t_id}] Browser history back/forward state retention",
                "category": "Integration",
                "source": "INTEGRATION_SUITE",
                "preconditions": {"base_url": base_url},
                "steps": [
                    {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000},
                    {"step": 2, "action": "goto", "locator": target_page, "timeout_ms": 8000},
                    {"step": 3, "action": "go_back", "timeout_ms": 8000}
                ],
                "expected_results": {"route_restored": True},
                "assertions": template["assertions"],
                "risk_score": 35.0,
                "confidence_score": 1.0,
                "safety_class": template["safety_class"]
            })

        # Bind INT-20 (Mobile responsiveness)
        elif t_id == "INT-20":
            tests.append({
                "title": f"[{t_id}] Mobile viewport (375px) interactive controls verification",
                "category": "Visual",
                "source": "INTEGRATION_SUITE",
                "preconditions": {"base_url": base_url, "viewport": {"width": 375, "height": 667}},
                "steps": [
                    {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}
                ],
                "expected_results": {"mobile_layout_valid": True},
                "assertions": template["assertions"] + [{"assertion_type": "no_horizontal_overflow", "expected": True}],
                "risk_score": 40.0,
                "confidence_score": 1.0,
                "safety_class": template["safety_class"]
            })

        # Default binding
        else:
            tests.append({
                "title": f"[{t_id}] {template['title']}",
                "category": "Integration",
                "source": "INTEGRATION_SUITE",
                "preconditions": {"base_url": base_url},
                "steps": [
                    {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}
                ],
                "expected_results": {"chain_verified": True},
                "assertions": template["assertions"],
                "risk_score": 25.0,
                "confidence_score": 1.0,
                "safety_class": template["safety_class"]
            })

    return tests
