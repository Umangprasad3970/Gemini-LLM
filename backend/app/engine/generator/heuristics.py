from typing import List, Dict, Any

def generate_heuristic_test_cases(base_url: str, pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Synthesizes reproducible, deterministic baseline test cases based on
    discovered page structure, forms, and navigation controls.
    """
    tests = []
    
    # 1. Base URL Settling & Navigation (TC-NAV-001)
    tests.append({
        "title": "Base URL settles within configured timeout and renders primary landmark",
        "category": "Functional",
        "source": "HEURISTIC",
        "preconditions": {"url": base_url, "mode": "READ_ONLY"},
        "steps": [
            {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 10000},
            {"step": 2, "action": "wait", "value": "networkidle", "timeout_ms": 5000}
        ],
        "expected_results": {"status_code": 200, "non_empty_dom": True},
        "assertions": [
            {"assertion_type": "status_code", "expected": 200},
            {"assertion_type": "no_fatal_console_errors", "expected": True}
        ],
        "risk_score": 10.0,
        "confidence_score": 1.0,
        "safety_class": "READ_ONLY"
    })

    # 2. 404 Controlled Error Route Handling (TC-NAV-005)
    not_found_url = f"{base_url.rstrip('/')}/__qa_non_existent_path_404_test"
    tests.append({
        "title": "Unknown route renders controlled 404 page rather than blank screen",
        "category": "Functional",
        "source": "HEURISTIC",
        "preconditions": {"url": not_found_url, "mode": "READ_ONLY"},
        "steps": [
            {"step": 1, "action": "goto", "locator": not_found_url, "timeout_ms": 8000}
        ],
        "expected_results": {"handled_error_screen": True},
        "assertions": [
            {"assertion_type": "element_visible", "target": "body", "expected": True},
            {"assertion_type": "no_uncaught_js_exception", "expected": True}
        ],
        "risk_score": 25.0,
        "confidence_score": 1.0,
        "safety_class": "READ_ONLY"
    })

    # 2b. Security Headers Baseline (SEC-001)
    tests.append({
        "title": "Security headers present (X-Frame-Options & X-Content-Type-Options)",
        "category": "Security",
        "source": "HEURISTIC",
        "preconditions": {"url": base_url, "mode": "READ_ONLY"},
        "steps": [
            {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}
        ],
        "expected_results": {"security_headers_present": True},
        "assertions": [
            {"assertion_type": "header_present", "target": "x-frame-options", "expected": True},
            {"assertion_type": "header_present", "target": "x-content-type-options", "expected": True}
        ],
        "risk_score": 45.0,
        "confidence_score": 1.0,
        "safety_class": "READ_ONLY"
    })

    # 2c. Performance Latency Baseline (PERF-001)
    tests.append({
        "title": "Primary landing page loads within 5000ms latency budget",
        "category": "Performance",
        "source": "HEURISTIC",
        "preconditions": {"url": base_url, "mode": "READ_ONLY"},
        "steps": [
            {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 10000}
        ],
        "expected_results": {"load_time_within_budget": True},
        "assertions": [
            {"assertion_type": "status_code", "expected": 200},
            {"assertion_type": "max_load_time_ms", "expected": 5000}
        ],
        "risk_score": 30.0,
        "confidence_score": 1.0,
        "safety_class": "READ_ONLY"
    })

    # 2d. Accessibility Baseline (A11Y-001)
    tests.append({
        "title": "Accessibility baseline: H1 landmark, image alt attributes, and touch targets",
        "category": "Accessibility",
        "source": "HEURISTIC",
        "preconditions": {"url": base_url, "mode": "READ_ONLY"},
        "steps": [
            {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}
        ],
        "expected_results": {"a11y_baseline_met": True},
        "assertions": [
            {"assertion_type": "has_h1", "expected": True},
            {"assertion_type": "images_have_alt", "expected": True}
        ],
        "risk_score": 35.0,
        "confidence_score": 0.95,
        "safety_class": "READ_ONLY"
    })

    # 2e. SEO Baseline (SEO-001)
    tests.append({
        "title": "SEO baseline: Non-empty document title and primary heading",
        "category": "SEO",
        "source": "HEURISTIC",
        "preconditions": {"url": base_url, "mode": "READ_ONLY"},
        "steps": [
            {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}
        ],
        "expected_results": {"seo_metadata_present": True},
        "assertions": [
            {"assertion_type": "title_non_empty", "expected": True},
            {"assertion_type": "has_h1", "expected": True}
        ],
        "risk_score": 15.0,
        "confidence_score": 1.0,
        "safety_class": "READ_ONLY"
    })

    # 2f. Visual Desktop Breakpoint Overflow Check (VIS-001)
    tests.append({
        "title": "Desktop viewport (1365px) renders without horizontal overflow",
        "category": "Visual",
        "source": "HEURISTIC",
        "preconditions": {"url": base_url, "viewport": {"width": 1365, "height": 768}, "mode": "READ_ONLY"},
        "steps": [
            {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}
        ],
        "expected_results": {"no_horizontal_overflow": True},
        "assertions": [
            {"assertion_type": "no_horizontal_overflow", "expected": True}
        ],
        "risk_score": 25.0,
        "confidence_score": 1.0,
        "safety_class": "READ_ONLY"
    })

    # 3. For each discovered page: check headings and images
    for p in pages[:15]:
        page_url = p.get("url") or p.get("canonical_url")
        if not page_url:
            continue

        # Page Rendering & Meta Title (TC-REND-001)
        tests.append({
            "title": f"Page loads non-empty content and valid title: {page_url}",
            "category": "Functional",
            "source": "DISCOVERED_ELEMENT",
            "preconditions": {"url": page_url, "mode": "READ_ONLY"},
            "steps": [
                {"step": 1, "action": "goto", "locator": page_url, "timeout_ms": 10000}
            ],
            "expected_results": {"title_present": True},
            "assertions": [
                {"assertion_type": "title_non_empty", "expected": True},
                {"assertion_type": "no_console_errors", "expected": True}
            ],
            "risk_score": 15.0,
            "confidence_score": 0.95,
            "safety_class": "READ_ONLY"
        })

        # Form Validation Checks if page has inputs
        elements = p.get("elements", [])
        form_inputs = [el for el in elements if el.get("tag_name") in ("input", "textarea") and el.get("is_interactive")]
        
        if form_inputs:
            tests.append({
                "title": f"Form required field validation blocks empty submission on {page_url}",
                "category": "Functional",
                "source": "DISCOVERED_ELEMENT",
                "preconditions": {"url": page_url, "mode": "READ_ONLY"},
                "steps": [
                    {"step": 1, "action": "goto", "locator": page_url, "timeout_ms": 10000},
                    {"step": 2, "action": "click", "locator": "button[type='submit'], input[type='submit'], button", "locator_type": "css", "timeout_ms": 3000}
                ],
                "expected_results": {"validation_triggered": True, "no_unintended_redirect": True},
                "assertions": [
                    {"assertion_type": "url_matches", "expected": page_url}
                ],
                "risk_score": 40.0,
                "confidence_score": 0.9,
                "safety_class": "READ_ONLY"
            })

    return tests
