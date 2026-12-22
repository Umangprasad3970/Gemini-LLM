from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class RunTriggerRequest(BaseModel):
    browsers: List[str] = Field(default=["chromium"])
    viewports: List[Dict[str, int]] = Field(default=[{"width": 1365, "height": 768}, {"width": 375, "height": 667}])
    categories: Optional[List[str]] = None

class TestAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    test_case_id: str
    run_id: str
    attempt_number: int
    browser: str
    viewport: str
    status: str  # PASSED, FAILED, NOT RUN
    not_run_reason: Optional[str]
    execution_time_ms: Optional[int]
    error_message: Optional[str]
    started_at: datetime
    evidence_uris: List[str] = []

class FindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str
    test_case_id: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    title: str
    reproducibility: str
    review_status: str
    affected_urls: List[str]
    remediation_suggestion: Optional[str]
    created_at: datetime

class RunStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    status: str
    browser_matrix: List[str]
    viewport_matrix: List[Dict[str, int]]
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    summary_counts: Dict[str, int]
