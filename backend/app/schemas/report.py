from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel

class CategoryScoreSchema(BaseModel):
    category: str
    weight_pct: int
    score: float
    passed_count: int
    failed_count: int
    not_run_count: int
    total_count: int

class ExecutiveReportResponse(BaseModel):
    project_id: str
    project_name: str
    base_url: str
    approved_domain_scope: str
    run_id: str
    scan_date: datetime
    overall_score: float
    grade: str  # A+, A, B, C, D, F
    total_tests: int
    passed_tests: int
    failed_tests: int
    not_run_tests: int
    execution_coverage_pct: float
    category_scores: List[CategoryScoreSchema]
    critical_findings: List[Dict[str, Any]]
    high_findings: List[Dict[str, Any]]
    medium_findings: List[Dict[str, Any]]
    low_findings: List[Dict[str, Any]]
    remediation_priorities: List[Dict[str, Any]]
    limitations_and_exclusions: List[str]
