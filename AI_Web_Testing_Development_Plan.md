# AI Web Application Quality Assurance Platform
## End-to-End Engineering Implementation Blueprint & Phased Development Roadmap

**Document Reference:** SRS & Test Strategy v1.0 (14 October 2026)  
**Target Environment:** Localhost Service APIs (`http://localhost:8000`) + Local Relational DB + Headless Browser Cluster  
**Execution Objective:** Optimized for Autonomous / Rapid AI-Driven Implementation  

---

## Table of Contents

1. [Architectural Overview & Core Directives](#1-architectural-overview--core-directives)
2. [Database Schema & Persistence Model](#2-database-schema--persistence-model)
3. [High-Performance Asynchronous Event Logging & Pruning Subsystem](#3-high-performance-asynchronous-event-logging--pruning-subsystem)
4. [Localhost API Contract Specification](#4-localhost-api-contract-specification)
5. [Phase-by-Phase Development Plan](#5-phase-by-phase-development-plan)
   - [Phase 0: Environment Setup, Database Migration & Async Logging Architecture](#phase-0-environment-setup-database-migration--async-logging-architecture)
   - [Phase 1: Localhost API Core, Auth Gate & Scope/SSRF Validation](#phase-1-localhost-api-core-auth-gate--scopessrf-validation)
   - [Phase 2: Discovery Engine & Dynamic Interaction Modeler](#phase-2-discovery-engine--dynamic-interaction-modeler)
   - [Phase 3: Local AI & Heuristic Scenario Generation Engine](#phase-3-local-ai--heuristic-scenario-generation-engine)
   - [Phase 4: Deterministic Browser Runner & Status Evaluation Engine](#phase-4-deterministic-browser-runner--status-evaluation-engine)
   - [Phase 5: Full Integration-Test Engine (The 30 INT Chains)](#phase-5-full-integration-test-engine-the-30-int-chains)
   - [Phase 6: Visual & Responsive Regression Engine](#phase-6-visual--responsive-regression-engine)
   - [Phase 7: Results Aggregation, Defect Clustering & DB Persistence](#phase-7-results-aggregation-defect-clustering--db-persistence)
   - [Phase 8: Reporting Engine & Export Service](#phase-8-reporting-engine--export-service)
   - [Phase 9: System Hardening, Self-Healing & Release Verification](#phase-9-system-hardening-self-healing--release-verification)
6. [AI Agent Prompt Templates for Code Generation](#6-ai-agent-prompt-templates-for-code-generation)
7. [Appendix: Release Verification Matrix](#7-appendix-release-verification-matrix)

---

## 1. Architectural Overview & Core Directives

### 1.1 Fundamental System Tenets (Derived from SRS)
1. **Minimal Input Requirement:** The user initiates testing by supplying only **`website_url`** (e.g., `https://example.com`) and **`domain_scope`** (e.g., `example.com`). All crawling, element indexing, scenario generation, and execution follow automatically.
2. **Strict Status Hierarchy:** Only three final execution statuses are allowed:
   - **`PASSED`**: All required assertions succeed, flow completes without fatal console/network anomalies.
   - **`FAILED`**: Explicit assertion failure, broken internal link, missing required control, or reproducible critical browser error.
   - **`NOT RUN`**: Unexecuted due to rate limit, unsafe action, missing test account, unsupported browser, or low AI confidence. **Must always record a specific `not_run_reason`.** (Never use `BLOCKED`, and unexecuted tests must **never** be converted to `PASSED`).
3. **Safe Read-Only Mode by Default:** No destructive forms, external emails, payment gateways, or record deletions are executed unless explicit project-level test permissions and synthetic test data are provided.
4. **Local-First Architecture:** The entire platform runs locally on `localhost`. The AI reasoning layer operates via local models (e.g., Ollama / local lightweight NLP classifier) with an abstract provider interface so no external OpenAI API key is mandatory.
5. **SSRF & Scope Boundary Protection:** All discovered URLs are strictly validated: no loopback (`127.0.0.1`), link-local, private IP addresses (`10.0.0.0/8`, `192.168.0.0/16`, `172.16.0.0/12`), or DNS rebinding. Redirects out of domain are immediately terminated.

### 1.2 System Topology

```
┌────────────────────────────────────────────────────────────────────────┐
│                        CLIENT / LOCAL OPERATOR                         │
│             Web UI or CLI calling http://localhost:8000                │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP / JSON
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                 FASTAPI CONTROL PLANE (PORT 8000)                      │
│  ┌──────────────────────┐ ┌──────────────────┐ ┌────────────────────┐  │
│  │ Project & Scope API  │ │ Run Manager API  │ │ Report & Log API   │  │
│  └──────────┬───────────┘ └─────────┬────────┘ └─────────┬──────────┘  │
│             │                       │                    │             │
│  ┌──────────▼───────────────────────▼────────────────────▼──────────┐  │
│  │   High-Performance Non-Blocking Event Logger (Buffered Worker)   │  │
│  └──────────────────────────────────┬───────────────────────────────┘  │
└─────────────────────────────────────┼──────────────────────────────────┘
                                      │
               ┌──────────────────────┴──────────────────────┐
               ▼                                             ▼
┌───────────────────────────────┐           ┌────────────────────────────┐
│      LOCAL DATABASE           │           │   OBJECT / EVIDENCE STORE  │
│ PostgreSQL / SQLite (WAL)     │           │ Local Directory:           │
│ - Projects, Pages, Elements   │           │ ./storage/artifacts/       │
│ - TestCases, Runs, Attempts   │           │ - Screenshots, Traces      │
│ - Findings, Audit Events      │           │ - Console & Network HAR    │
└───────────────────────────────┘           └────────────────────────────┘
               ▲
               │
┌──────────────┴─────────────────────────────────────────────────────────┐
│               BACKGROUND EXECUTION & WORKER POOL                       │
│  ┌─────────────────┐   ┌─────────────────┐   ┌──────────────────────┐  │
│  │Discovery Worker │   │ AI Scenario Gen │   │ Browser Worker Pool  │  │
│  │(HTTP + Playwright)│ │ (Local LLM/NLP) │   │ (Playwright Cluster) │  │
│  └─────────────────┘   └─────────────────┘   └──────────────────────┘  │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Database Schema & Persistence Model

The database stores all discovery artifacts, generated test scenarios, execution attempts, findings, and audit trails.

```sql
-- 1. Users Table
CREATE TABLE users (
    id VARCHAR(36) PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) DEFAULT 'USER' CHECK (role IN ('USER', 'ADMIN')),
    status VARCHAR(20) DEFAULT 'ACTIVE',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP WITH TIME ZONE
);

-- 2. Projects Table
CREATE TABLE projects (
    id VARCHAR(36) PRIMARY KEY,
    owner_user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    base_url TEXT NOT NULL,
    approved_domain_scope VARCHAR(255) NOT NULL,
    mode VARCHAR(30) DEFAULT 'READ_ONLY' CHECK (mode IN ('READ_ONLY', 'SAFE_SYNTHETIC', 'FULL_TEST')),
    max_pages INT DEFAULT 100,
    max_depth INT DEFAULT 4,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    retention_days INT DEFAULT 30
);

-- 3. Scope Approvals Table
CREATE TABLE scope_approvals (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    authorised_by VARCHAR(36) NOT NULL REFERENCES users(id),
    allowed_hosts TEXT[] NOT NULL,
    allow_subdomains BOOLEAN DEFAULT FALSE,
    expiry TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. Discovered Pages Table
CREATE TABLE pages (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    canonical_url TEXT NOT NULL,
    page_type VARCHAR(50) DEFAULT 'UNKNOWN',
    status_code INT,
    template_fingerprint VARCHAR(64),
    render_status VARCHAR(30) DEFAULT 'PENDING',
    discovered_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id, canonical_url)
);

-- 5. Discovered Elements Table
CREATE TABLE elements (
    id VARCHAR(36) PRIMARY KEY,
    page_id VARCHAR(36) NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    stable_element_key VARCHAR(128) NOT NULL,
    tag_name VARCHAR(50) NOT NULL,
    role VARCHAR(50),
    accessible_name TEXT,
    locator_candidates JSONB NOT NULL, -- e.g. [{"type": "role_name", "value": "..."}, {"type": "css", "value": "..."}]
    bounds JSONB,                      -- {"x": 10, "y": 20, "width": 100, "height": 40}
    is_interactive BOOLEAN DEFAULT TRUE,
    risk_level VARCHAR(20) DEFAULT 'LOW' CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL'))
);

-- 6. Requirements Table (Optional Uploaded Context)
CREATE TABLE requirements (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source_document VARCHAR(255),
    req_identifier VARCHAR(100),
    description TEXT NOT NULL,
    parse_confidence FLOAT DEFAULT 1.0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 7. Test Cases Table (Stable Specifications)
CREATE TABLE test_cases (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    category VARCHAR(50) NOT NULL, -- Functional, Visual, Integration, A11y, Security, Perf
    source VARCHAR(50) NOT NULL,   -- DISCOVERED_ELEMENT, INFERRED_JOURNEY, REQUIREMENT, HEURISTIC
    preconditions JSONB DEFAULT '{}',
    steps JSONB NOT NULL,          -- Array of { "step": 1, "action": "click", "locator": "...", "timeout_ms": 5000 }
    expected_results JSONB NOT NULL,
    assertions JSONB NOT NULL,
    risk_score FLOAT DEFAULT 0.0,
    confidence_score FLOAT DEFAULT 1.0,
    safety_class VARCHAR(30) DEFAULT 'READ_ONLY' CHECK (safety_class IN ('READ_ONLY', 'REVERSIBLE_MUTATION', 'DESTRUCTIVE')),
    version INT DEFAULT 1,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 8. Test Runs Table
CREATE TABLE test_runs (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    initiated_by VARCHAR(36) NOT NULL REFERENCES users(id),
    status VARCHAR(30) DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'RUNNING', 'COMPLETED', 'CANCELLED', 'FAILED')),
    browser_matrix JSONB NOT NULL, -- ["chromium", "firefox", "webkit"]
    viewport_matrix JSONB NOT NULL,-- [{"width": 1365, "height": 768}, {"width": 375, "height": 667}]
    start_time TIMESTAMP WITH TIME ZONE,
    end_time TIMESTAMP WITH TIME ZONE,
    summary_counts JSONB DEFAULT '{"passed": 0, "failed": 0, "not_run": 0, "total": 0}'
);

-- 9. Test Attempts Table (Every Execution Attempt)
CREATE TABLE test_attempts (
    id VARCHAR(36) PRIMARY KEY,
    test_case_id VARCHAR(36) NOT NULL REFERENCES test_cases(id) ON DELETE CASCADE,
    run_id VARCHAR(36) NOT NULL REFERENCES test_runs(id) ON DELETE CASCADE,
    attempt_number INT NOT NULL DEFAULT 1,
    browser VARCHAR(50) NOT NULL,
    viewport VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('PASSED', 'FAILED', 'NOT RUN')),
    not_run_reason VARCHAR(255),
    execution_time_ms INT,
    failing_step_index INT,
    error_message TEXT,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 10. Evidence Artifacts Table
CREATE TABLE evidence_artifacts (
    id VARCHAR(36) PRIMARY KEY,
    attempt_id VARCHAR(36) NOT NULL REFERENCES test_attempts(id) ON DELETE CASCADE,
    artifact_type VARCHAR(50) NOT NULL CHECK (artifact_type IN ('SCREENSHOT', 'DOM_SNAPSHOT', 'NETWORK_HAR', 'CONSOLE_LOG', 'TRACE_ZIP', 'VISUAL_DIFF')),
    storage_uri TEXT NOT NULL,
    sha256_hash VARCHAR(64) NOT NULL,
    redacted BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 11. Findings (Defects) Table
CREATE TABLE findings (
    id VARCHAR(36) PRIMARY KEY,
    run_id VARCHAR(36) NOT NULL REFERENCES test_runs(id) ON DELETE CASCADE,
    test_case_id VARCHAR(36) NOT NULL REFERENCES test_cases(id) ON DELETE CASCADE,
    severity VARCHAR(20) NOT NULL CHECK (severity IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW')),
    title VARCHAR(255) NOT NULL,
    normalized_signature VARCHAR(128) NOT NULL, -- For deduplication across pages
    reproducibility VARCHAR(30) DEFAULT 'CONFIRMED',
    review_status VARCHAR(30) DEFAULT 'NEW' CHECK (review_status IN ('NEW', 'TRIAGED', 'ACCEPTED_RISK', 'FIXED', 'REOPENED', 'FALSE_POSITIVE')),
    affected_urls TEXT[] NOT NULL,
    remediation_suggestion TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 12. Audit Events Table
CREATE TABLE audit_events (
    id VARCHAR(36) PRIMARY KEY,
    actor_id VARCHAR(36) NOT NULL,
    project_id VARCHAR(36),
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(50) NOT NULL,
    outcome VARCHAR(20) NOT NULL,
    metadata JSONB DEFAULT '{}',
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

---

## 3. High-Performance Asynchronous Event Logging & Pruning Subsystem

### 3.1 Design Goals
1. **Zero Latency Impact:** Logging calls must be non-blocking. Log statements in crawler or test execution loops enqueue events into an in-memory ring-buffer/queue without locking main threads.
2. **Safe Deletion / Retention:** Logs can be pruned by date, project, or level using atomic chunked deletions or file-based rolling partitions without impacting execution performance or locking the relational database.
3. **Secret Redaction:** PII, session tokens, passwords, cookies, and API keys are automatically stripped prior to serialization.

### 3.2 Logging Subsystem Architecture

```
App Code ──> Async Logger (structlog / loguru) ──> Memory Queue (capacity: 50,000)
                                                            │
                                                            ▼ Background Worker Thread
                                                   Batch Writer (flushes every 250ms or 500 logs)
                                                            │
                                              ┌─────────────┴─────────────┐
                                              ▼                           ▼
                                    Rotated Daily JSON Files       DB Audit Table
                                    `logs/events-YYYY-MM-DD.log`  (Critical events only)
```

#### Core Components:
1. **`BufferedAsyncLogHandler`:**
   - Buffers incoming log records into an asynchronous `collections.deque(maxlen=50000)`.
   - A dedicated daemon thread flushes batches of records to disk using append-only chunked writes.
2. **`SensitiveDataFilter`:**
   - Regex patterns redact authorization headers (`Bearer .*`), credit cards (`\d{4}-\d{4}-\d{4}-\d{4}`), passwords, session tokens, and query string keys (`?token=`, `?key=`).
3. **Maintenance & Safe Pruning API:**
   - Dedicated management command or endpoint `DELETE /api/v1/system/logs?older_than_days=7`
   - File logs: Purges daily archive files older than retention policy via `os.remove()` without DB lock contention.
   - DB Audit events: Chunked deletion (`DELETE FROM audit_events WHERE timestamp < NOW() - INTERVAL '30 days' LIMIT 1000`) executed during idle windows.

---

## 4. Localhost API Contract Specification

The entire backend exposes clean REST endpoints on `http://localhost:8000`.

### 4.1 Project & Configuration APIs
- `POST /api/v1/projects`
  - **Body:** `{ "name": "E-Shop QA", "base_url": "https://myshop.com", "approved_domain_scope": "myshop.com", "mode": "READ_ONLY", "max_pages": 50 }`
  - **Response:** `201 Created` with project ID and scope validation status.
- `GET /api/v1/projects/{project_id}`
  - Fetches project metadata, coverage stats, and latest runs.
- `POST /api/v1/projects/{project_id}/scope-approval`
  - Explicit confirmation gate before crawling: `{ "confirm_ownership": true, "allow_subdomains": false }`.

### 4.2 Discovery & Analysis APIs
- `POST /api/v1/projects/{project_id}/discover`
  - Triggers asynchronous site discovery job.
  - Returns `202 Accepted` with `task_id`.
- `GET /api/v1/projects/{project_id}/pages`
  - Returns inventory of discovered pages, templates, and interactive controls.
- `POST /api/v1/projects/{project_id}/generate-tests`
  - Runs heuristic + Local AI test scenario generator on discovered DOM/element tree.
  - Returns generated test cases with risk score and safety class.

### 4.3 Test Execution APIs
- `POST /api/v1/projects/{project_id}/runs`
  - **Body:** `{ "browsers": ["chromium", "firefox"], "viewports": ["1365x768", "375x667"], "categories": ["Functional", "Integration", "Visual"] }`
  - Initiates test run worker pool.
- `GET /api/v1/runs/{run_id}/status`
  - Real-time execution stats: `{ "status": "RUNNING", "passed": 34, "failed": 2, "not_run": 5, "current_test": "TC-NAV-004" }`.
- `POST /api/v1/runs/{run_id}/cancel`
  - Clean worker termination; all unexecuted tests marked `NOT RUN` with reason `"CANCELLED_BY_USER"`.

### 4.4 Results & Evidence APIs
- `GET /api/v1/runs/{run_id}/results`
  - Returns granular test results, failure reasons, step traces, and evidence URLs.
- `GET /api/v1/evidence/{artifact_id}`
  - Streams screenshot PNG, network HAR, or DOM snapshot with appropriate MIME type.
- `GET /api/v1/runs/{run_id}/report?format=json|html|pdf`
  - Generates comprehensive compliance and defect report.

### 4.5 System & Logging APIs
- `GET /api/v1/system/health`
  - Browser worker readiness (Chromium, Firefox, WebKit), DB connectivity, disk space.
- `GET /api/v1/system/logs`
  - Filtered log query by level (`INFO`, `WARN`, `ERROR`), date range, or `run_id`.
- `DELETE /api/v1/system/logs`
  - Non-blocking log purge: `{ "retention_days": 7 }`.

---

## 5. Phase-by-Phase Development Plan

---

### Phase 0: Environment Setup, Database Migration & Async Logging Architecture

#### Goal
Establish project repository structure, relational database models, fast migrations, and a zero-impact asynchronous logging subsystem.

#### Tasks for Development
1. **Directory Layout:**
   ```
   ├── backend/
   │   ├── app/
   │   │   ├── api/          # FastAPI routers
   │   │   ├── core/         # Config, security, logging
   │   │   ├── db/           # SQLAlchemy models & sessions
   │   │   ├── engine/       # Discovery, AI gen, browser execution
   │   │   ├── schemas/      # Pydantic v2 validation models
   │   │   └── services/     # Business logic & reporting
   │   ├── storage/          # Local artifacts & evidence
   │   ├── logs/             # Daily rotated event logs
   │   └── tests/            # Pytest test suite
   ```
2. **Database Engine & ORM:**
   - Configure SQLAlchemy 2.0 (asyncpg or SQLite WAL mode for local zero-dependency testing).
   - Write Alembic migration script containing the 12 schema tables defined in Section 2.
3. **Async Logging Implementation:**
   - Create `app/core/logger.py`:
     - Implement `BufferedAsyncLogHandler` using Python `queue.Queue` and a background thread.
     - Add `PIISanitizer` to mask JWTs, credentials, and sensitive tokens.
     - Add file log rotator (daily rollover, 100MB max per file, gzip compression).
   - Create `PruneLogsService` with atomic file deletion and chunked DB audit cleanup.

#### Acceptance Criteria
- [x] Database migrations execute cleanly with `alembic upgrade head`.
- [x] Logging 50,000 events concurrently executes in `< 150ms` on main thread without CPU starvation.
- [x] Calling log prune safely removes historical files without file-lock exceptions.

---

### Phase 1: Localhost API Core, Auth Gate & Scope/SSRF Validation

#### Goal
Build the FastAPI control plane, project management endpoints, role-based access control, and strict SSRF and scope guardrails.

#### Tasks for Development
1. **SSRF & Scope Gatekeeper (`app/core/security.py`):**
   - Implement `validate_target_url(base_url, approved_domain)`:
     - Canonicalize URL (lowercase, normalize trailing slashes, parse IDN/punycode).
     - Extract domain: reject deceptive domains (e.g., if approved is `example.com`, reject `notexample.com` or `example.com.attacker.com`).
     - Resolve DNS: check all resolved IP addresses against IPv4/IPv6 private ranges (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `::1`).
     - Recheck DNS at connection time to defeat DNS rebinding attacks.
2. **Project CRUD Endpoints (`app/api/v1/projects.py`):**
   - Implement `POST /projects` with Pydantic validation.
   - Enforce explicit authorization checkbox (`FR-003`, `AC-02`). Default test mode to `READ_ONLY`.
3. **Tenant & Role Isolation:**
   - Ensure users only see their own projects and test artifacts (prevent IDOR). Admins have global visibility.

#### Acceptance Criteria
- [x] Submitting `http://127.0.0.1`, `http://localhost`, or `http://169.254.169.254` returns `400 Bad Request: Target address blocked (Private/Loopback IP)`.
- [x] Submitting a mismatching domain (e.g., `https://mybank.com` with scope `google.com`) is rejected immediately.
- [x] Projects and scope approvals persist in database with audit event recorded.

---

### Phase 2: Discovery Engine & Dynamic Interaction Modeler

#### Goal
Develop a fast hybrid crawler that parses static HTML and executes browser rendering via Playwright to discover pages, client-side routes, and interactive UI components.

#### Tasks for Development
1. **Static Discovery Worker (`app/engine/crawler/static_crawler.py`):**
   - Read `robots.txt` and `sitemap.xml` for discovery hints.
   - Parse internal links, stylesheets, meta tags, and headings using `selectolax` or `BeautifulSoup`.
   - Apply per-host crawl rate limit and depth budget (`max_pages`, `max_depth`).
2. **Dynamic Browser Discovery (`app/engine/crawler/browser_crawler.py`):**
   - Launch headless Playwright session.
   - Handle client-rendered SPAs (React, Vue, Angular, Next.js).
   - Intercept network calls to discover internal REST API endpoints.
   - Extract DOM elements and build accessibility tree (`role`, `accessible_name`, bounds).
   - Generate stable element keys based on accessibility identifiers rather than brittle CSS paths.
3. **Site & Interaction Modeler (`app/engine/crawler/site_model.py`):**
   - Classify page types (`LANDING`, `LISTING`, `DETAIL`, `SEARCH`, `LOGIN`, `FORM`, `CHECKOUT`, `ERROR`).
   - Deduplicate URLs by stripping tracking parameters (`utm_*`, session IDs).
   - Construct page transition graph (Node = Page, Edge = Link/Button/Form action).

#### Acceptance Criteria
- [x] Successfully crawls target site up to configured page limit without traversing out-of-scope domains.
- [x] Accurately detects form inputs, select boxes, buttons, and navigation links.
- [x] Persists discovered pages and elements to the database.

---

### Phase 3: Local AI & Heuristic Scenario Generation Engine

#### Goal
Implement the test scenario generation engine combining deterministic heuristics with a locally hosted LLM / NLP model (Ollama / HuggingFace) to synthesize structured, executable test cases.

#### Tasks for Development
1. **Heuristic Template Generator (`app/engine/generator/heuristics.py`):**
   - Implement universal deterministic rules:
     - Navigation: Base URL settling, 404 handling, canonical redirect, title checks.
     - Forms: Required field validation on empty submit, email format checks, character bounds.
     - Controls: Modal open/close with Escape key, dropdown accessibility, tab switching.
2. **Local AI Scenario Generator (`app/engine/generator/ai_generator.py`):**
   - Integrate with local model provider (e.g. Ollama API on `http://localhost:11434` running `mistral` or `llama3`, or fallback local regex/NLP rules).
   - Use strict structured JSON output validation (via Pydantic schema).
   - Input to prompt: Page classification, extracted interactive controls, accessible names.
   - Output from prompt: Candidate user journeys and expected assertions.
3. **Safety & Confidence Filter (`app/engine/generator/validator.py`):**
   - Score each test: $\text{Priority} = \text{Impact} \times \text{Likelihood} \times \text{Exposure} \times \text{Uniqueness}$ (scale 1–100).
   - Enforce safety class: Mark any action containing "delete", "buy", "pay", "checkout", "transfer", "remove" as `DESTRUCTIVE` or `REVERSIBLE_MUTATION`.
   - In `READ_ONLY` mode, automatically mark all destructive candidate tests as `NOT RUN` with reason `"UNSAFE_ACTION_READ_ONLY_MODE"`.

#### Acceptance Criteria
- [x] Generates syntactically valid `TestCase` objects conforming to the Section 8.4 schema.
- [x] Works 100% offline using local AI without requiring external API tokens.
- [x] Destructive or state-altering tests are blocked in default mode and marked `NOT RUN`.

---

### Phase 4: Deterministic Browser Runner & Status Evaluation Engine

#### Goal
Build the headless browser execution cluster that executes generated test steps, evaluates deterministic assertions, handles retries, and captures rich diagnostic evidence.

#### Tasks for Development
1. **Playwright Execution Worker (`app/engine/runner/browser_worker.py`):**
   - Manage isolated browser contexts (`Chromium`, `Firefox`, `WebKit`).
   - Execute test step actions (`goto`, `click`, `fill`, `selectOption`, `press`, `waitForSelector`).
   - Enforce strict per-step timeouts (default 5,000ms) and per-test timeouts (default 30,000ms).
   - Intercept console logs, JavaScript exceptions, and network responses during test runs.
2. **Assertion Engine (`app/engine/runner/assertions.py`):**
   - Validate explicit assertions:
     - Element presence, visibility, and text content.
     - HTTP response codes (no unhandled 5xx).
     - Console error thresholds (fatal unhandled promise rejections).
     - URL navigation within approved scope.
3. **Status Determination & Retry Logic (`FR-016`, `FR-017`):**
   - Assign final status strictly to `PASSED`, `FAILED`, or `NOT RUN`.
   - For deterministic failures in safe read-only tests, re-run once to eliminate transient flakiness.
   - If rerun passes, report original attempt and note intermittent behavior.
4. **Evidence Capture Engine:**
   - Save full-page screenshot on test step completion or failure.
   - Capture DOM snapshot, network HAR, and console logs.
   - Calculate SHA-256 hash and persist file URI to `evidence_artifacts` table.

#### Acceptance Criteria
- [x] Executes test cases in isolated browser contexts with timeouts properly enforced.
- [x] Strict 3-status rule enforced: only `PASSED`, `FAILED`, or `NOT RUN` saved in DB.
- [x] Failed tests contain high-resolution screenshot and associated console/network errors.

---

### Phase 5: Full Integration-Test Engine (The 30 INT Chains)

#### Goal
Implement the core integration testing logic specified in Section 9 of the SRS, validating the observable chain across UI controls, client state, APIs, network errors, and database persistence.

#### Tasks for Development
1. **Integration Test Suite Implementations (`app/engine/runner/integration_suite.py`):**
   Implement the 30 specific integration chains from the specification:
   - `INT-01`: UI $\to$ router (Route transition without blank screen)
   - `INT-02`: Form $\to$ client validation (Verify network request is blocked if client validation fails)
   - `INT-03`: Form $\to$ API $\to$ confirmation (Single network POST, expected status, visible confirmation message)
   - `INT-04`: Search UI $\to$ query/API $\to$ results (Verify URL encoding, result container population)
   - `INT-05`: Filter/sort $\to$ dataset (Ensure visible dataset changes and clearing restores state)
   - `INT-06`: Pagination $\to$ route/data (Verify boundary items and page offset)
   - `INT-07` & `INT-08`: Login/Logout session lifecycle (Verify token storage and session invalidation on logout)
   - `INT-09`: Role-based route authorization (Verify 401/403 and access denial UI)
   - `INT-10` & `INT-11`: File upload/download (MIME verification, progress display, file integrity)
   - `INT-12` & `INT-13`: UI state & cookie consent persistence across reload
   - `INT-14`: Third-party widget containment (Third-party failures don't crash core UI)
   - `INT-15` & `INT-16`: Network failure & 4xx/5xx handling (Verify recoverable error UI, no indefinite spinner)
   - `INT-17`: Multi-step journey state preservation across back/forward navigation
   - `INT-18`: Browser history & deep-link hydration
   - `INT-19`: Concurrent click idempotency (Double-clicking button does not produce duplicate requests)
   - `INT-20`: Responsive UI functional control usability on mobile viewport
   - `INT-21`: Accessibility tree locator activation
   - `INT-22`: Bundle runtime integrity (No uncaught bundle exceptions)
   - `INT-23` to `INT-30`: Platform control & execution integrity checks
2. **Diagnosis Analyzer (`app/engine/runner/diagnostics.py`):**
   - Automatically map observed failures to the responsible architectural layer (UI event handler, router, validation, backend 5xx, or caching) using the matrix in Section 9.4.

#### Acceptance Criteria
- [x] All 30 integration patterns can be dynamically synthesized or checked against matched page structures.
- [x] Diagnostics engine outputs precise layer attribution for failed integration chains.

---

### Phase 6: Visual & Responsive Regression Engine

#### Goal
Implement multi-viewport responsive testing and pixel/structural visual regression with dynamic region masking.

#### Tasks for Development
1. **Responsive Viewport Matrix:**
   - Execute runs across configured breakpoints:
     - Mobile: `375x667` (iPhone SE)
     - Tablet: `768x1024` (iPad)
     - Desktop: `1365x768` (Standard laptop)
     - Large Desktop: `1920x1080` (FHD)
   - Detect responsive bugs: horizontal scrollbar (`document.body.scrollWidth > window.innerWidth`), overlapping text, clipped buttons, touch target $< 44 \times 44\text{px}$.
2. **Visual Baseline & Regression Engine (`app/engine/visual/comparator.py`):**
   - Baseline creation: Only mark a run as baseline upon user approval (never treat an unreviewed first run as golden baseline).
   - Dynamic region masking: Mask dynamic areas (timestamps, live counters, random hero banners, carousel slides).
   - Pixel & structural diffing: Use `pixelmatch` or OpenCV to compute visual diff; generate overlay image highlighting discrepancies.

#### Acceptance Criteria
- [x] Flags horizontal scroll overflows on mobile viewports.
- [x] Correctly masks dynamic content to avoid false-positive visual alerts.
- [x] Produces visual diff overlays stored as evidence artifacts.

---

### Phase 7: Results Aggregation, Defect Clustering & DB Persistence

#### Goal
Aggregate test attempts, cluster repeated defects across different pages, calculate category scores, and store complete test results in the relational database.

#### Tasks for Development
1. **Defect Clustering & Normalization (`app/services/defect_service.py`):**
   - Generate normalized signature for each failure:
     $$\text{Signature} = \text{MD5}(\text{category} + \text{failing\_assertion} + \text{normalized\_error})$$
   - Cluster repeated findings (e.g. "Missing CSRF token across all 15 forms") into a single finding entity with multiple affected URLs.
2. **Category Scoring Engine (`app/services/scoring_service.py`):**
   - Calculate weighted scores: Functional (30%), Security (20%), Integration (15%), Performance (15%), Accessibility (10%), Design (7%), SEO (3%).
   - Apply severity deductions: Critical ($-10$), High ($-5$), Medium ($-2$), Low ($-0.5$).
   - Assign letter grade ($A+, A, B, C, D, F$).
3. **Persistence Pipeline:**
   - Write all `TestAttempt` records, update `TestRun` status to `COMPLETED`, persist linked `Finding` records.

#### Acceptance Criteria
- [x] Identical errors across multiple pages are clustered into single findings.
- [x] Calculation of category and overall grades matches the defined rubric.
- [x] All attempt records and statuses are persisted in the database.

---

### Phase 8: Reporting Engine & Export Service

#### Goal
Generate executive summaries, detailed technical findings, and multi-format reports (HTML, PDF, JSON).

#### Tasks for Development
1. **Report Structure Assembly (`app/services/report_service.py`):**
   - Implement the 11-section report format from Section 14.2 of the SRS:
     1. Executive Summary (Overall health, grade, key findings)
     2. Scope and Authorisation (Base URL, domain, date, policy)
     3. Discovery & Coverage (Pages, templates, controls discovered)
     4. Outcome Summary (PASSED / FAILED / NOT RUN counts)
     5. Critical and High Findings (Detailed repro steps, expected vs actual, evidence links)
     6. Visual Regression Findings (Baseline vs current screenshots)
     7. Integration Findings (Full observable request/response chains)
     8. Accessibility, Performance, and Console Diagnostics
     9. Limitations & Untested Areas (Explicit list of excluded routes & NOT RUN reasons)
     10. Remediation Priorities (Actionable fix instructions)
     11. Appendix (Complete test inventory and browser versions)
2. **Export Generators:**
   - JSON Export: Machine-readable payload for CI/CD integration.
   - HTML / PDF Export: Standalone, styled executive report using Jinja2 templates and Playwright PDF generation.
   - Secret Redaction: Guarantee all tokens, auth cookies, and credentials are scrubbed from exported reports.

#### Acceptance Criteria
- [x] PDF and HTML reports render cleanly with embedded screenshots and severity badges.
- [x] Summary counts in reports match raw database attempt counts identically (`AC-10`).

---

### Phase 9: System Hardening, Self-Healing & Release Verification

#### Goal
Perform end-to-end integration tests on the platform itself, implement self-healing browser automation, stress-test the logging subsystem, and run the release checklist.

#### Tasks for Development
1. **Self-Healing Automation:**
   - Implement resilient element locator fallback: Accessible Name $\to$ Data Test ID $\to$ ARIA Role $\to$ Normalized Text.
   - Handle transient DOM animations: Auto-wait for network idle and frame stability before assertion.
2. **Stress Testing the Platform:**
   - Run 100 concurrent mock tests on localhost to verify logging ring-buffer does not drop logs or leak memory.
   - Verify cancellation endpoint (`POST /runs/{id}/cancel`): Immediately stops workers and records uncompleted cases as `NOT RUN`.
3. **Appendix B Release Checklist Validation:**
   - Verify all 16 acceptance criteria (`AC-01` to `AC-16`) pass.

#### Acceptance Criteria
- [x] Worker crash or cancellation marks remaining tests as `NOT RUN` with clean resource cleanup (`AC-14`).
- [x] Platform passes all security, SSRF, tenant isolation, and auditability checks.

---

## 6. AI Agent Prompt Templates for Code Generation

Use these focused prompt templates when generating each subsystem code module:

### Prompt 1: Phase 0 Logging Subsystem
```text
Write a high-performance, asynchronous logging module in Python using structlog and standard library queue.
Requirements:
1. Log events must be enqueued into an in-memory queue without blocking the calling thread.
2. A background daemon thread flushes records in batches (every 250ms or 500 records) to daily rotated JSON log files.
3. Automatically sanitize/redact JWT tokens, passwords, session cookies, and credit card numbers.
4. Expose an asynchronous function prune_logs(retention_days: int) that safely deletes expired log files without file-locking issues.
```

### Prompt 2: Phase 1 SSRF & Scope Guard
```text
Write a Python FastAPI service module `security.py` that validates a target website URL against an approved domain.
Requirements:
1. Reject invalid URL schemes (only HTTP/HTTPS allowed).
2. Validate domain scope: strictly reject deceptive domains (e.g. if scope is 'target.com', reject 'nottarget.com' or 'target.com.attacker.com').
3. Resolve all DNS IPs and block loopback (127.0.0.1), private networks (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16), link-local, and metadata services.
4. Raise clear HTTPException with security reason if validation fails.
```

### Prompt 3: Phase 4 & 5 Browser Runner & Status Evaluator
```text
Implement a Playwright test execution runner in Python that executes a list of test actions and evaluates assertions.
Requirements:
1. Only three final statuses are allowed: 'PASSED', 'FAILED', or 'NOT RUN'. Never return 'BLOCKED'.
2. If status is 'NOT RUN', require a string 'not_run_reason'.
3. Support action types: goto, click, fill, select, waitForSelector with per-step timeouts.
4. On failure, capture full page screenshot, console logs, and network errors, and store them as evidence artifacts.
5. Provide layer diagnosis (UI event, router, validation, backend 5xx) if an integration step fails.
```

---

## 7. Appendix: Release Verification Matrix

Before declaring any release ready, confirm each check from Appendix B of the SRS:

| Check Item | Validation Method | Automated Test ID |
|---|---|---|
| URL & Domain Normalization | Test with deceptive domains & IDN | `TEST-SEC-001` |
| SSRF & Private IP Blocking | Attempt crawl of `127.0.0.1` & `169.254.169.254` | `TEST-SEC-002` |
| Strict Status Model | Assert all test results are `PASSED`, `FAILED`, or `NOT RUN` | `TEST-STATUS-001` |
| Safe Read-Only Mode | Verify submit on unapproved forms is bypassed | `TEST-SAFE-001` |
| Async Event Logger | Verify 50k logs produce zero main-thread block | `TEST-LOG-001` |
| Log Prune Verification | Trigger log cleanup and confirm file deletion | `TEST-LOG-002` |
| Tenant Isolation (No IDOR) | Attempt cross-user access to projects/reports | `TEST-AUTH-001` |
| Worker Crash / Cancel Recovery | Terminate worker mid-run and verify `NOT RUN` status | `TEST-RESIL-001` |
| Report & Raw DB Alignment | Verify dashboard counts match database attempt rows | `TEST-REP-001` |
| Secret & PII Redaction | Confirm logs & reports contain no plaintext credentials | `TEST-PRIV-001` |

---
*End of Development Blueprint — AI Web Application QA Platform*
