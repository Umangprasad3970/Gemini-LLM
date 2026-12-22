from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class StepSchema(BaseModel):
    step: int
    action: str  # goto, click, fill, selectOption, press, wait
    locator: Optional[str] = None
    locator_type: Optional[str] = "role_name"  # role_name, css, text
    value: Optional[str] = None
    timeout_ms: int = 5000

class AssertionSchema(BaseModel):
    assertion_type: str  # url_matches, element_visible, text_contains, no_console_errors, status_code
    target: Optional[str] = None
    expected: Any = None

class TestCaseCreate(BaseModel):
    title: str
    category: str  # Functional, Integration, Visual, A11y, Security, Perf
    source: str
    preconditions: Dict[str, Any] = Field(default_factory=dict)
    steps: List[StepSchema]
    expected_results: Dict[str, Any]
    assertions: List[AssertionSchema]
    risk_score: float = 0.0
    confidence_score: float = 1.0
    safety_class: str = "READ_ONLY"

class TestCaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    title: str
    category: str
    source: str
    preconditions: Dict[str, Any]
    steps: List[Dict[str, Any]]
    expected_results: Dict[str, Any]
    assertions: List[Dict[str, Any]]
    risk_score: float
    confidence_score: float
    safety_class: str
    version: int
    created_at: datetime
