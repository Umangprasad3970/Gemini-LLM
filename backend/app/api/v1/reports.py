from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db import models
from app.services.scoring_service import calculate_category_and_overall_score
from app.services.report_service import ReportGenerationService

router = APIRouter(prefix="/runs/{run_id}/report", tags=["Reports"])

@router.get("")
def get_report(run_id: str, format: str = Query("json", pattern="^(json|html)$"), db: Session = Depends(get_db)):
    run = db.query(models.TestRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    project = db.query(models.Project).filter_by(id=run.project_id).first()
    attempts = db.query(models.TestAttempt).filter_by(run_id=run.id).all()
    findings = db.query(models.Finding).filter_by(run_id=run.id).all()
    test_cases = db.query(models.TestCase).filter_by(project_id=project.id).all()

    tc_map = {tc.id: {"category": tc.category, "title": tc.title} for tc in test_cases}
    attempts_data = [{"test_case_id": a.test_case_id, "status": a.status} for a in attempts]
    findings_data = [{
        "severity": f.severity,
        "title": f.title,
        "affected_urls": f.affected_urls,
        "remediation_suggestion": f.remediation_suggestion
    } for f in findings]

    evidence_screenshots = []
    for a in attempts:
        artifacts = db.query(models.EvidenceArtifact).filter_by(attempt_id=a.id, artifact_type="SCREENSHOT").all()
        tc_info = tc_map.get(a.test_case_id, {})
        for art in artifacts:
            evidence_screenshots.append({
                "test_title": tc_info.get("title", "Test Case"),
                "status": a.status,
                "url": f"/artifacts/{Path(art.storage_uri).name}"
            })

    overall_score, grade, category_scores = calculate_category_and_overall_score(
        attempts_data, tc_map, findings_data
    )

    passed_cnt = run.summary_counts.get("passed", 0)
    failed_cnt = run.summary_counts.get("failed", 0)
    not_run_cnt = run.summary_counts.get("not_run", 0)
    total_cnt = run.summary_counts.get("total", len(test_cases))

    report_payload = {
        "project_id": project.id,
        "project_name": project.name,
        "base_url": project.base_url,
        "approved_domain_scope": project.approved_domain_scope,
        "run_id": run.id,
        "scan_date": run.start_time.isoformat() if run.start_time else str(run.created_at or ""),
        "overall_score": overall_score,
        "grade": grade,
        "total_tests": total_cnt,
        "passed_tests": passed_cnt,
        "failed_tests": failed_cnt,
        "not_run_tests": not_run_cnt,
        "category_scores": category_scores,
        "findings": findings_data,
        "evidence_screenshots": evidence_screenshots,
        "limitations_and_exclusions": [
            f"Scope limited strictly to {project.approved_domain_scope}.",
            "Authenticated paywalled and MFA routes excluded in read-only mode.",
            "Destructive actions blocked by safety policy."
        ]
    }

    report_service = ReportGenerationService()
    generated = report_service.generate_report(report_payload, output_format=format)

    if format == "html":
        return HTMLResponse(content=generated["content"])
    return JSONResponse(content=generated["data"])
