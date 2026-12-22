import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from app.db.database import Base

def generate_uuid() -> str:
    return str(uuid.uuid4())

def utc_now():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = "users"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    username = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="USER")  # USER, ADMIN
    status = Column(String(20), default="ACTIVE")
    created_at = Column(DateTime, default=utc_now)
    last_login = Column(DateTime, nullable=True)

    projects = relationship("Project", back_populates="owner", cascade="all, delete-orphan")

class Project(Base):
    __tablename__ = "projects"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    owner_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(200), nullable=False)
    base_url = Column(Text, nullable=False)
    approved_domain_scope = Column(String(255), nullable=False)
    mode = Column(String(30), default="READ_ONLY")  # READ_ONLY, SAFE_SYNTHETIC, FULL_TEST
    max_pages = Column(Integer, default=50)
    max_depth = Column(Integer, default=4)
    created_at = Column(DateTime, default=utc_now)
    retention_days = Column(Integer, default=30)

    owner = relationship("User", back_populates="projects")
    scope_approvals = relationship("ScopeApproval", back_populates="project", cascade="all, delete-orphan")
    pages = relationship("Page", back_populates="project", cascade="all, delete-orphan")
    test_cases = relationship("TestCase", back_populates="project", cascade="all, delete-orphan")
    test_runs = relationship("TestRun", back_populates="project", cascade="all, delete-orphan")

class ScopeApproval(Base):
    __tablename__ = "scope_approvals"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    authorised_by = Column(String(36), nullable=False)
    allowed_hosts = Column(JSON, nullable=False)  # List of allowed hosts
    allow_subdomains = Column(Boolean, default=False)
    expiry = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="scope_approvals")

class Page(Base):
    __tablename__ = "pages"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    canonical_url = Column(Text, nullable=False)
    page_type = Column(String(50), default="UNKNOWN")
    status_code = Column(Integer, nullable=True)
    template_fingerprint = Column(String(64), nullable=True)
    render_status = Column(String(30), default="PENDING")
    discovered_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="pages")
    elements = relationship("Element", back_populates="page", cascade="all, delete-orphan")

class Element(Base):
    __tablename__ = "elements"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    page_id = Column(String(36), ForeignKey("pages.id", ondelete="CASCADE"), nullable=False)
    stable_element_key = Column(String(128), nullable=False)
    tag_name = Column(String(50), nullable=False)
    role = Column(String(50), nullable=True)
    accessible_name = Column(Text, nullable=True)
    locator_candidates = Column(JSON, nullable=False)  # List of candidate locators
    bounds = Column(JSON, nullable=True)  # {x, y, width, height}
    is_interactive = Column(Boolean, default=True)
    risk_level = Column(String(20), default="LOW")  # LOW, MEDIUM, HIGH, CRITICAL

    page = relationship("Page", back_populates="elements")

class Requirement(Base):
    __tablename__ = "requirements"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    source_document = Column(String(255), nullable=True)
    req_identifier = Column(String(100), nullable=True)
    description = Column(Text, nullable=False)
    parse_confidence = Column(Float, default=1.0)
    created_at = Column(DateTime, default=utc_now)

class TestCase(Base):
    __tablename__ = "test_cases"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    category = Column(String(50), nullable=False)  # Functional, Integration, Visual, A11y, Security, Perf
    source = Column(String(50), nullable=False)    # DISCOVERED_ELEMENT, INFERRED_JOURNEY, HEURISTIC
    preconditions = Column(JSON, default=dict)
    steps = Column(JSON, nullable=False)           # Ordered steps
    expected_results = Column(JSON, nullable=False)
    assertions = Column(JSON, nullable=False)
    risk_score = Column(Float, default=0.0)
    confidence_score = Column(Float, default=1.0)
    safety_class = Column(String(30), default="READ_ONLY")  # READ_ONLY, REVERSIBLE_MUTATION, DESTRUCTIVE
    version = Column(Integer, default=1)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="test_cases")
    attempts = relationship("TestAttempt", back_populates="test_case", cascade="all, delete-orphan")
    findings = relationship("Finding", back_populates="test_case", cascade="all, delete-orphan")

class TestRun(Base):
    __tablename__ = "test_runs"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    initiated_by = Column(String(36), nullable=False)
    status = Column(String(30), default="PENDING")  # PENDING, RUNNING, COMPLETED, CANCELLED, FAILED
    browser_matrix = Column(JSON, nullable=False)   # ["chromium"]
    viewport_matrix = Column(JSON, nullable=False)  # [{"width": 1365, "height": 768}]
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    summary_counts = Column(JSON, default=lambda: {"passed": 0, "failed": 0, "not_run": 0, "total": 0})

    project = relationship("Project", back_populates="test_runs")
    attempts = relationship("TestAttempt", back_populates="test_run", cascade="all, delete-orphan")
    findings = relationship("Finding", back_populates="test_run", cascade="all, delete-orphan")

class TestAttempt(Base):
    __tablename__ = "test_attempts"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    test_case_id = Column(String(36), ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False)
    run_id = Column(String(36), ForeignKey("test_runs.id", ondelete="CASCADE"), nullable=False)
    attempt_number = Column(Integer, default=1)
    browser = Column(String(50), nullable=False)
    viewport = Column(String(50), nullable=False)
    status = Column(String(20), nullable=False)  # PASSED, FAILED, NOT RUN
    not_run_reason = Column(String(255), nullable=True)
    execution_time_ms = Column(Integer, nullable=True)
    failing_step_index = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, default=utc_now)

    test_case = relationship("TestCase", back_populates="attempts")
    test_run = relationship("TestRun", back_populates="attempts")
    evidence_artifacts = relationship("EvidenceArtifact", back_populates="attempt", cascade="all, delete-orphan")

class EvidenceArtifact(Base):
    __tablename__ = "evidence_artifacts"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    attempt_id = Column(String(36), ForeignKey("test_attempts.id", ondelete="CASCADE"), nullable=False)
    artifact_type = Column(String(50), nullable=False)  # SCREENSHOT, DOM_SNAPSHOT, CONSOLE_LOG, HAR, VISUAL_DIFF
    storage_uri = Column(Text, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    redacted = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utc_now)

    attempt = relationship("TestAttempt", back_populates="evidence_artifacts")

class Finding(Base):
    __tablename__ = "findings"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    run_id = Column(String(36), ForeignKey("test_runs.id", ondelete="CASCADE"), nullable=False)
    test_case_id = Column(String(36), ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False)
    severity = Column(String(20), nullable=False)  # CRITICAL, HIGH, MEDIUM, LOW
    title = Column(String(255), nullable=False)
    normalized_signature = Column(String(128), nullable=False, index=True)
    reproducibility = Column(String(30), default="CONFIRMED")
    review_status = Column(String(30), default="NEW")  # NEW, TRIAGED, ACCEPTED_RISK, FIXED, FALSE_POSITIVE
    affected_urls = Column(JSON, nullable=False)       # List of affected URLs
    remediation_suggestion = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    test_run = relationship("TestRun", back_populates="findings")
    test_case = relationship("TestCase", back_populates="findings")

class AuditEvent(Base):
    __tablename__ = "audit_events"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    actor_id = Column(String(36), nullable=False)
    project_id = Column(String(36), nullable=True)
    action = Column(String(100), nullable=False)
    resource_type = Column(String(50), nullable=False)
    outcome = Column(String(20), nullable=False)
    metadata_json = Column(JSON, default=dict)
    timestamp = Column(DateTime, default=utc_now)
