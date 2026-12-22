import sys
import argparse
import asyncio
from pathlib import Path

# Ensure stdout handles UTF-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.db.database import init_db, SessionLocal
from app.db import models
from app.core.security import validate_target_url_and_dns
from app.core.logger import logger
from app.engine.crawler.static_crawler import StaticCrawler
from app.engine.crawler.browser_crawler import BrowserCrawler
from app.engine.crawler.site_model import classify_page_type, compute_template_fingerprint
from app.engine.generator.heuristics import generate_heuristic_test_cases
from app.engine.generator.local_ai import LocalAIScenarioGenerator
from app.engine.generator.validator import validate_and_prioritize_tests
from app.engine.integration.integration_suite import synthesize_integration_tests
from app.engine.runner.browser_worker import BrowserExecutionWorker
from app.services.defect_service import cluster_defects
from app.services.scoring_service import calculate_category_and_overall_score
from app.services.report_service import ReportGenerationService

async def main():
    parser = argparse.ArgumentParser(description="Autonomous AI Web Testing CLI")
    parser.add_argument("--url", required=True, help="Website base URL (e.g. https://example.com)")
    parser.add_argument("--domain", required=True, help="Approved domain scope (e.g. example.com)")
    parser.add_argument("--mode", default="READ_ONLY", choices=["READ_ONLY", "SAFE_SYNTHETIC", "FULL_TEST"])
    parser.add_argument("--pages", type=int, default=5, help="Maximum pages to crawl")
    args = parser.parse_args()

    print(f"\n========================================================")
    print(f"[*] AI Web QA Platform - Autonomous Pipeline")
    print(f"Target: {args.url} | Domain Scope: {args.domain} | Mode: {args.mode}")
    print(f"========================================================\n")

    init_db()
    db = SessionLocal()

    # Step 1: Scope & SSRF Validation
    print("[>] Step 1: Validating scope and SSRF rules...")
    canonical_url, resolved_ip = validate_target_url_and_dns(args.url, args.domain)
    print(f"  [OK] Validated: {canonical_url} (Resolved: {resolved_ip})")

    # Ensure admin user
    user = db.query(models.User).filter_by(username="local_admin").first()
    if not user:
        user = models.User(username="local_admin", password_hash="secret", role="ADMIN")
        db.add(user)
        db.commit()

    # Create Project in DB
    project = models.Project(
        owner_user_id=user.id,
        name=f"Audit: {args.domain}",
        base_url=canonical_url,
        approved_domain_scope=args.domain,
        mode=args.mode,
        max_pages=args.pages
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    # Step 2: Discovery Crawl
    print("\n[>] Step 2: Crawling pages and interactive elements...")
    crawler = StaticCrawler(args.domain, max_pages=args.pages)
    pages = await crawler.crawl(canonical_url)
    print(f"  [OK] Found {len(pages)} in-scope pages")

    browser_crawler = BrowserCrawler()
    for p in pages[:3]:
        b_info = await browser_crawler.inspect_page(p["url"])
        p["elements"] = b_info.get("elements", [])
        print(f"  [OK] Indexed {p['url']}: {len(p['elements'])} interactive controls")

    # Step 3: Test Scenario Generation
    print("\n[>] Step 3: Generating deterministic, AI, and integration test scenarios...")
    h_tests = generate_heuristic_test_cases(canonical_url, pages)
    ai_gen = LocalAIScenarioGenerator()
    ai_tests = await ai_gen.generate_domain_scenarios(canonical_url, args.domain, pages)
    int_tests = synthesize_integration_tests(canonical_url, pages)

    all_tests = validate_and_prioritize_tests(h_tests + ai_tests + int_tests, project_mode=args.mode)
    print(f"  [OK] Synthesized {len(all_tests)} prioritized test cases")

    # Step 4: Execute Test Runner
    print("\n[>] Step 4: Running browser automation and evaluating assertions...")
    worker = BrowserExecutionWorker()
    attempts = []
    tc_map = {}

    try:
        await worker.initialize()
        for idx, tc in enumerate(all_tests, start=1):
            tc_map[str(idx)] = tc
            tc["id"] = str(idx)
            res = await worker.execute_test(tc, project_mode=args.mode)
            attempts.append({
                "test_case_id": str(idx),
                "status": res["status"],
                "not_run_reason": res.get("not_run_reason"),
                "error_message": res.get("error_message")
            })
            clean_title = tc['title'][:55].encode('ascii', errors='replace').decode('ascii')
            print(f"  [{idx}/{len(all_tests)}] {clean_title}... -> {res['status']}")
    finally:
        await worker.close()

    # Step 5: Scoring and Reporting
    print("\n[>] Step 5: Clustering defects and generating audit report...")
    findings = cluster_defects(attempts, tc_map)
    score, grade, cat_scores = calculate_category_and_overall_score(attempts, tc_map, findings)

    passed_cnt = sum(1 for a in attempts if a["status"] == "PASSED")
    failed_cnt = sum(1 for a in attempts if a["status"] == "FAILED")
    not_run_cnt = sum(1 for a in attempts if a["status"] == "NOT RUN")

    report_payload = {
        "project_id": project.id,
        "project_name": project.name,
        "base_url": project.base_url,
        "approved_domain_scope": project.approved_domain_scope,
        "run_id": f"cli_run_{project.id[:8]}",
        "scan_date": "Now",
        "overall_score": score,
        "grade": grade,
        "total_tests": len(attempts),
        "passed_tests": passed_cnt,
        "failed_tests": failed_cnt,
        "not_run_tests": not_run_cnt,
        "category_scores": cat_scores,
        "findings": findings,
        "limitations_and_exclusions": [
            f"Strict scope enforcement on {args.domain}",
            "Destructive actions blocked by safety policy"
        ]
    }

    report_service = ReportGenerationService()
    html_rep = report_service.generate_report(report_payload, output_format="html")
    json_rep = report_service.generate_report(report_payload, output_format="json")

    print(f"\n========================================================")
    print(f"[*] Audit Summary:")
    print(f"Grade: {grade} | Score: {score}/100")
    print(f"Passed: {passed_cnt} | Failed: {failed_cnt} | Not Run: {not_run_cnt}")
    print(f"HTML Report generated at: {html_rep['file_path']}")
    print(f"JSON Report generated at: {json_rep['file_path']}")
    print(f"========================================================\n")

if __name__ == "__main__":
    asyncio.run(main())
