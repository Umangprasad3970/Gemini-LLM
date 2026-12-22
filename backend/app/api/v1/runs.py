from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.db.database import get_db, SessionLocal
from app.db import models
from app.schemas.run import RunTriggerRequest, RunStatusResponse, TestAttemptResponse, FindingResponse
from app.engine.runner.browser_worker import BrowserExecutionWorker
from app.services.defect_service import cluster_defects
from app.services.scoring_service import calculate_category_and_overall_score
from app.core.logger import logger

router = APIRouter(tags=["Test Execution & Runs"])

async def execute_run_task(run_id: str, project_id: str):
    """Background execution task for a test run."""
    db: Session = SessionLocal()
    try:
        run = db.query(models.TestRun).filter_by(id=run_id).first()
        project = db.query(models.Project).filter_by(id=project_id).first()
        test_cases = db.query(models.TestCase).filter_by(project_id=project_id).all()

        if not run or not project or not test_cases:
            return

        run.status = "RUNNING"
        run.start_time = datetime.now(timezone.utc)
        db.commit()

        worker = BrowserExecutionWorker()
        attempt_records = []
        tc_map = {tc.id: {"category": tc.category, "title": tc.title, "preconditions": tc.preconditions} for tc in test_cases}

        passed_cnt = 0
        failed_cnt = 0
        not_run_cnt = 0

        for tc in test_cases:
            # Check if run was cancelled mid-flight
            db.refresh(run)
            if run.status == "CANCELLED":
                attempt = models.TestAttempt(
                    test_case_id=tc.id,
                    run_id=run.id,
                    browser="chromium",
                    viewport="1365x768",
                    status="NOT RUN",
                    not_run_reason="CANCELLED_BY_USER"
                )
                db.add(attempt)
                db.commit()
                not_run_cnt += 1
                continue

            tc_dict = {
                "id": tc.id,
                "steps": tc.steps,
                "assertions": tc.assertions,
                "safety_class": tc.safety_class,
                "preconditions": tc.preconditions or {}
            }
            exec_result = await worker.execute_test(tc_dict, project_mode=project.mode)

            status = exec_result["status"]
            if status == "PASSED":
                passed_cnt += 1
            elif status == "FAILED":
                failed_cnt += 1
            elif status == "NOT RUN":
                not_run_cnt += 1

            attempt = models.TestAttempt(
                test_case_id=tc.id,
                run_id=run.id,
                attempt_number=1,
                browser="chromium",
                viewport="1365x768",
                status=status,
                not_run_reason=exec_result.get("not_run_reason"),
                execution_time_ms=exec_result.get("execution_time_ms"),
                failing_step_index=exec_result.get("failing_step_index"),
                error_message=exec_result.get("error_message")
            )
            db.add(attempt)
            db.commit()
            db.refresh(attempt)

            # Save Evidence Artifacts
            for ev in exec_result.get("evidence", []):
                artifact = models.EvidenceArtifact(
                    attempt_id=attempt.id,
                    artifact_type=ev["artifact_type"],
                    storage_uri=ev["storage_uri"],
                    sha256_hash=ev["sha256_hash"],
                    redacted=True
                )
                db.add(artifact)
            db.commit()

            attempt_records.append({
                "run_id": run.id,
                "test_case_id": tc.id,
                "status": status,
                "error_message": exec_result.get("error_message")
            })

        # Cluster defects and save Findings
        findings_data = cluster_defects(attempt_records, tc_map)
        for f in findings_data:
            db_finding = models.Finding(
                run_id=run.id,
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

        # Update Run summary counts and status
        run.end_time = datetime.now(timezone.utc)
        run.status = "COMPLETED" if run.status != "CANCELLED" else "CANCELLED"
        run.summary_counts = {
            "passed": passed_cnt,
            "failed": failed_cnt,
            "not_run": not_run_cnt,
            "total": len(test_cases)
        }
        db.commit()

        logger.info(
            f"Run {run.id} finished: {passed_cnt} passed, {failed_cnt} failed, {not_run_cnt} not run",
            project_id=project.id,
            run_id=run.id
        )
    finally:
        db.close()

@router.post("/projects/{project_id}/runs", response_model=RunStatusResponse)
async def trigger_run(project_id: str, payload: RunTriggerRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter_by(id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    test_cases_count = db.query(models.TestCase).filter_by(project_id=project_id).count()
    if test_cases_count == 0:
        raise HTTPException(status_code=400, detail="No test cases found. Run discovery & generation first.")

    run = models.TestRun(
        project_id=project.id,
        initiated_by=project.owner_user_id,
        status="PENDING",
        browser_matrix=payload.browsers,
        viewport_matrix=payload.viewports,
        summary_counts={"passed": 0, "failed": 0, "not_run": 0, "total": test_cases_count}
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    # Launch execution task in background
    background_tasks.add_task(execute_run_task, run.id, project.id)

    logger.info(f"Triggered test run {run.id} for project {project.id}", project_id=project.id, run_id=run.id)
    return run

@router.get("/runs/{run_id}/status", response_model=RunStatusResponse)
def get_run_status(run_id: str, db: Session = Depends(get_db)):
    run = db.query(models.TestRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run

@router.get("/runs/{run_id}/results", response_model=List[TestAttemptResponse])
def get_run_results(run_id: str, db: Session = Depends(get_db)):
    attempts = db.query(models.TestAttempt).filter_by(run_id=run_id).all()
    results = []
    for att in attempts:
        artifacts = db.query(models.EvidenceArtifact).filter_by(attempt_id=att.id).all()
        results.append(TestAttemptResponse(
            id=att.id,
            test_case_id=att.test_case_id,
            run_id=att.run_id,
            attempt_number=att.attempt_number,
            browser=att.browser,
            viewport=att.viewport,
            status=att.status,
            not_run_reason=att.not_run_reason,
            execution_time_ms=att.execution_time_ms,
            error_message=att.error_message,
            started_at=att.started_at,
            evidence_uris=[a.storage_uri for a in artifacts]
        ))
    return results

@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(models.TestRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    run.status = "CANCELLED"
    db.commit()
    logger.info(f"Run {run_id} cancelled by user", run_id=run.id)
    return {"status": "CANCELLED", "run_id": run.id}
