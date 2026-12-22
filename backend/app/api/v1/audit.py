import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.db.database import get_db, SessionLocal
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

router = APIRouter(prefix="/audit", tags=["Autonomous Audit Pipeline"])

# In-memory progress tracker for live UI polling
audit_jobs: Dict[str, Dict[str, Any]] = {}

class AuditRequest(BaseModel):
    url: str = Field(..., json_schema_extra={"example": "https://example.com"})
    domain: Optional[str] = None
    industry: str = Field("E-Commerce", json_schema_extra={"example": "E-Commerce"})
    mode: str = Field("READ_ONLY", pattern="^(READ_ONLY|SAFE_SYNTHETIC|FULL_TEST)$")
    max_pages: int = Field(5, ge=1, le=50)
    allow_local: bool = False

async def run_autonomous_audit(audit_id: str, payload: AuditRequest):
    """Executes the full 5-stage testing pipeline asynchronously."""
    db: Session = SessionLocal()
    job = audit_jobs.get(audit_id)
    if job is None:
        db.close()
        return
    try:
        job["status"] = "RUNNING"

        # STAGE 1: Scope & Security Guard
        job["stage"] = "RECONNAISSANCE"
        job["progress_pct"] = 15
        job["message"] = "Validating URL scheme, canonicalizing, and checking SSRF guardrails..."

        target_domain = payload.domain
        if not target_domain:
            from urllib.parse import urlparse
            p_url = urlparse(payload.url if "://" in payload.url else f"https://{payload.url}")
            target_domain = p_url.netloc.split(":")[0]

        canonical_url, resolved_ip = validate_target_url_and_dns(
            payload.url,
            target_domain,
            allow_subdomains=True,
            allow_local=payload.allow_local
        )

        user = db.query(models.User).filter_by(username="local_admin").first()
        if not user:
            user = models.User(username="local_admin", password_hash="secret", role="ADMIN")
            db.add(user)
            db.commit()

        project = models.Project(
            owner_user_id=user.id,
            name=f"{payload.industry} Audit - {target_domain}",
            base_url=canonical_url,
            approved_domain_scope=target_domain,
            mode=payload.mode,
            max_pages=payload.max_pages
        )
        db.add(project)
        db.commit()
        db.refresh(project)

        # STAGE 2: Discovery Crawl
        job["stage"] = "DISCOVERY"
        job["progress_pct"] = 35
        job["message"] = f"Crawling pages and extracting accessibility controls on {target_domain}..."

        static_crawler = StaticCrawler(target_domain, max_pages=payload.max_pages)
        discovered_pages = await static_crawler.crawl(canonical_url)

        browser_crawler = BrowserCrawler()
        for idx, p in enumerate(discovered_pages[:3], start=1):
            if not p.get("elements"):
                job["message"] = f"Rendering dynamic SPA page ({idx}/{min(3, len(discovered_pages))}): {p['url'][:40]}..."
                b_info = await browser_crawler.inspect_page(p["url"])
                if b_info.get("elements"):
                    p["elements"] = b_info.get("elements", [])
                p["title"] = b_info.get("title") or p["title"]

        # Persist discovered pages
        for p in discovered_pages:
            p_type = classify_page_type(p["url"], p.get("title", ""), p.get("elements", []), p.get("headings", []))
            fingerprint = compute_template_fingerprint(p.get("elements", []))
            db_page = models.Page(
                project_id=project.id,
                canonical_url=p["url"],
                page_type=p_type,
                status_code=p.get("status_code", 200),
                template_fingerprint=fingerprint,
                render_status="RENDERED"
            )
            db.add(db_page)
            db.commit()
            db.refresh(db_page)

            for el in p.get("elements", []):
                db_el = models.Element(
                    page_id=db_page.id,
                    stable_element_key=el.get("stable_key", "el"),
                    tag_name=el.get("tag_name", "div"),
                    role=el.get("role"),
                    accessible_name=el.get("accessible_name"),
                    locator_candidates=el.get("locator_candidates", []),
                    is_interactive=el.get("is_interactive", True),
                    risk_level=el.get("risk_level", "LOW")
                )
                db.add(db_el)
            db.commit()

        # STAGE 3: Test Scenario Generation
        job["stage"] = "SCENARIO_GENERATION"
        job["progress_pct"] = 55
        job["message"] = f"Synthesizing {payload.industry} test scenarios and INT-01..30 integration chains..."

        h_tests = generate_heuristic_test_cases(canonical_url, discovered_pages)
        ai_gen = LocalAIScenarioGenerator()
        ai_tests = await ai_gen.generate_domain_scenarios(canonical_url, payload.industry, discovered_pages)
        int_tests = synthesize_integration_tests(canonical_url, discovered_pages)

        all_tests = validate_and_prioritize_tests(h_tests + ai_tests + int_tests, project_mode=payload.mode)

        saved_tcs = []
        for tc in all_tests:
            db_tc = models.TestCase(
                project_id=project.id,
                title=tc["title"],
                category=tc["category"],
                source=tc["source"],
                preconditions=tc.get("preconditions", {}),
                steps=tc.get("steps", []),
                expected_results=tc.get("expected_results", {}),
                assertions=tc.get("assertions", []),
                risk_score=tc.get("risk_score", 0.0),
                safety_class=tc.get("safety_class", "READ_ONLY")
            )
            db.add(db_tc)
            db.commit()
            db.refresh(db_tc)
            saved_tcs.append(db_tc)

        # STAGE 4: Browser Execution
        job["stage"] = "EXECUTION"
        job["progress_pct"] = 70
        job["message"] = f"Executing {len(saved_tcs)} test scenarios with Playwright..."

        test_run = models.TestRun(
            project_id=project.id,
            initiated_by=user.id,
            status="RUNNING",
            browser_matrix=["chromium"],
            viewport_matrix=[{"width": 1365, "height": 768}],
            start_time=datetime.now(timezone.utc)
        )
        db.add(test_run)
        db.commit()
        db.refresh(test_run)

        worker = BrowserExecutionWorker()
        attempt_records: list[Dict[str, Any]] = []
        tc_map: Dict[str, Any] = {
            str(tc.id): {"category": tc.category, "title": tc.title, "preconditions": tc.preconditions}
            for tc in saved_tcs
        }

        passed_cnt = 0
        failed_cnt = 0
        not_run_cnt = 0
        evidence_screenshots = []

        try:
            await worker.initialize()
            for i, tc in enumerate(saved_tcs, start=1):
                job["message"] = f"Executing test ({i}/{len(saved_tcs)}): {tc.title[:50]}..."
                job["progress_pct"] = 70 + int((i / len(saved_tcs)) * 20)

                tc_dict = {
                    "id": tc.id,
                    "steps": tc.steps,
                    "assertions": tc.assertions,
                    "safety_class": tc.safety_class,
                    "preconditions": tc.preconditions or {}
                }
                res = await worker.execute_test(tc_dict, project_mode=payload.mode)

                status = res["status"]
                if status == "PASSED":
                    passed_cnt += 1
                elif status == "FAILED":
                    failed_cnt += 1
                elif status == "NOT RUN":
                    not_run_cnt += 1

                attempt = models.TestAttempt(
                    test_case_id=tc.id,
                    run_id=test_run.id,
                    attempt_number=1,
                    browser="chromium",
                    viewport="1365x768",
                    status=status,
                    not_run_reason=res.get("not_run_reason"),
                    execution_time_ms=res.get("execution_time_ms"),
                    error_message=res.get("error_message")
                )
                db.add(attempt)
                db.commit()
                db.refresh(attempt)

                # Store evidence artifacts
                from pathlib import Path as _Path
                for ev in res.get("evidence", []):
                    artifact = models.EvidenceArtifact(
                        attempt_id=attempt.id,
                        artifact_type=ev["artifact_type"],
                        storage_uri=ev["storage_uri"],
                        sha256_hash=ev["sha256_hash"],
                        redacted=True
                    )
                    db.add(artifact)
                    if ev["artifact_type"] == "SCREENSHOT":
                        evidence_screenshots.append({
                            "test_title": tc.title,
                            "status": status,
                            "url": f"/artifacts/{_Path(ev['storage_uri']).name}"
                        })
                db.commit()

                attempt_records.append({
                    "run_id": test_run.id,
                    "test_case_id": tc.id,
                    "status": status,
                    "error_message": res.get("error_message")
                })
        finally:
            await worker.close()

        # STAGE 5: Scoring and Reporting
        job["stage"] = "ANALYSIS_AND_REPORT"
        job["progress_pct"] = 95
        job["message"] = "Clustering defect signatures and generating audit scorecard..."

        findings = cluster_defects(attempt_records, tc_map)
        for f in findings:
            db_finding = models.Finding(
                run_id=test_run.id,
                test_case_id=f["test_case_id"],
                severity=f["severity"],
                title=f["title"],
                normalized_signature=f["normalized_signature"],
                reproducibility=f["reproducibility"],
                review_status=f["review_status"],
                affected_urls=f["affected_urls"],
                remediation_suggestion=f["remediation_suggestion"]
            )
            db.add(db_finding)
        db.commit()

        db.query(models.TestRun).filter_by(id=test_run.id).update({
            "end_time": datetime.now(timezone.utc),
            "status": "COMPLETED",
            "summary_counts": {
                "passed": passed_cnt,
                "failed": failed_cnt,
                "not_run": not_run_cnt,
                "total": len(saved_tcs),
            },
        })
        db.commit()

        overall_score, grade, category_scores = calculate_category_and_overall_score(
            attempt_records, tc_map, findings
        )

        report_payload = {
            "project_id": project.id,
            "project_name": project.name,
            "base_url": project.base_url,
            "approved_domain_scope": project.approved_domain_scope,
            "run_id": test_run.id,
            "scan_date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "overall_score": overall_score,
            "grade": grade,
            "total_tests": len(saved_tcs),
            "passed_tests": passed_cnt,
            "failed_tests": failed_cnt,
            "not_run_tests": not_run_cnt,
            "category_scores": category_scores,
            "findings": findings,
            "evidence_screenshots": evidence_screenshots,
            "limitations_and_exclusions": [
                f"Scope locked to {project.approved_domain_scope}.",
                "Read-only mode enforced; destructive flows skipped."
            ]
        }

        report_service = ReportGenerationService()
        html_out = report_service.generate_report(report_payload, output_format="html")
        json_out = report_service.generate_report(report_payload, output_format="json")

        job["status"] = "COMPLETED"
        job["progress_pct"] = 100
        job["message"] = "Audit completed successfully."
        job["run_id"] = test_run.id
        job["project_id"] = project.id
        job["report"] = report_payload
        job["html_path"] = html_out["file_path"]

    except Exception as e:
        logger.error(f"Audit job failed: {e}")
        job["status"] = "FAILED"
        job["progress_pct"] = 100
        job["message"] = f"Audit encountered an error: {str(e)}"
    finally:
        db.close()

@router.post("/start")
async def start_audit(payload: AuditRequest, background_tasks: BackgroundTasks):
    audit_id = str(uuid.uuid4())
    audit_jobs[audit_id] = {
        "id": audit_id,
        "status": "QUEUED",
        "stage": "INIT",
        "progress_pct": 5,
        "message": "Initializing autonomous testing pipeline...",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    background_tasks.add_task(run_autonomous_audit, audit_id, payload)
    return {"audit_id": audit_id, "status": "QUEUED"}

@router.get("/{audit_id}/status")
def get_audit_status(audit_id: str):
    if audit_id not in audit_jobs:
        raise HTTPException(status_code=404, detail="Audit job not found")
    return audit_jobs[audit_id]

@router.get("/history")
def get_audit_history(limit: int = 15, db: Session = Depends(get_db)):
    """Returns recent completed/running test runs from SQLite for the history view."""
    runs = (
        db.query(models.TestRun)
        .order_by(models.TestRun.start_time.desc())
        .limit(limit)
        .all()
    )
    history = []
    for r in runs:
        proj = db.query(models.Project).filter_by(id=r.project_id).first()
        if not proj:
            continue
        counts = r.summary_counts or {}
        findings_cnt = db.query(models.Finding).filter_by(run_id=r.id).count()
        history.append({
            "run_id": r.id,
            "project_id": proj.id,
            "project_name": proj.name,
            "base_url": proj.base_url,
            "approved_domain_scope": proj.approved_domain_scope,
            "status": r.status,
            "scan_date": (r.start_time or r.end_time).strftime("%Y-%m-%d %H:%M UTC") if (r.start_time or r.end_time) else "Unknown",
            "total_tests": counts.get("total", 0),
            "passed_tests": counts.get("passed", 0),
            "failed_tests": counts.get("failed", 0),
            "not_run_tests": counts.get("not_run", 0),
            "findings_count": findings_cnt
        })
    return {"history": history}
