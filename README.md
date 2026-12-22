# Autonomous AI Web Application Quality Assurance Platform

An AI-driven testing system built according to the **v1.0 Software Requirements Specification & Test Strategy (14 October 2026)**.

The system accepts only **`website_url`** and **`approved_domain_scope`** as user inputs. It autonomously maps pages, identifies interactive elements, generates test cases, executes browser runs, and persists results and audit logs in a local database.

---

## 🗂️ Project Directory Structure

```
.
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── projects.py       # Project setup, scope & SSRF validation
│   │   │       ├── discovery.py      # Page/element discovery & test generation
│   │   │       ├── runs.py           # Browser test execution & defect clustering
│   │   │       ├── reports.py        # Executive HTML & JSON report generation
│   │   │       ├── system.py         # Health checks & safe non-blocking log pruning
│   │   │       └── router.py         # Consolidated API v1 router
│   │   ├── core/
│   │   │   ├── config.py             # Settings, paths, thresholds, timeouts
│   │   │   ├── logger.py             # Async ring-buffer logger + PII redaction + prune
│   │   │   └── security.py           # SSRF, private IP blocking, DNS rebinding guard
│   │   ├── db/
│   │   │   ├── database.py           # SQLite connection with WAL mode & foreign keys
│   │   │   └── models.py             # 12 core tables: User, Project, Page, Element, TestCase, etc.
│   │   ├── engine/
│   │   │   ├── crawler/
│   │   │   │   ├── static_crawler.py # robots.txt, sitemaps, HTML links
│   │   │   │   ├── browser_crawler.py# Playwright SPA renderer & accessibility indexer
│   │   │   │   └── site_model.py     # Archetype classification & fingerprinting
│   │   │   ├── generator/
│   │   │   │   ├── heuristics.py     # Deterministic navigation & form checks
│   │   │   │   ├── local_ai.py       # Local Ollama / NLP domain scenario generator
│   │   │   │   └── validator.py      # Schema validation, priority scoring, safety rules
│   │   │   ├── runner/
│   │   │   │   ├── browser_worker.py # Playwright execution worker (PASSED/FAILED/NOT RUN)
│   │   │   │   ├── assertions.py     # Deterministic assertion engine
│   │   │   │   └── diagnostics.py    # Architectural failure layer diagnosis
│   │   │   ├── integration/
│   │   │   │   └── integration_suite.py # The 30 observable integration chains (INT-01 to INT-30)
│   │   │   └── visual/
│   │   │       └── comparator.py     # Responsive breakpoint matrix & overflow detector
│   │   ├── schemas/
│   │   │   ├── project.py
│   │   │   ├── discovery.py
│   │   │   ├── test_case.py
│   │   │   ├── run.py
│   │   │   └── report.py
│   │   ├── services/
│   │   │   ├── defect_service.py     # Normalized signature clustering across pages
│   │   │   ├── scoring_service.py    # Category-weighted scoring & letter grading (A+ to F)
│   │   │   └── report_service.py     # HTML/JSON executive audit report builder
│   │   └── main.py                   # FastAPI application entrypoint
│   └── tests/
│       ├── test_security.py          # SSRF & domain scope verification tests
│       ├── test_logger.py            # High-throughput async logging & prune tests
│       └── test_api.py               # REST API endpoint integration tests
├── storage/
│   ├── artifacts/                    # Screenshots, network HAR, DOM snapshots
│   └── reports/                      # Generated HTML and JSON report files
├── logs/                             # Daily rotated JSON event logs (events-YYYY-MM-DD.jsonl)
├── AI_Web_Testing_Development_Plan.md# Complete 10-phase specification blueprint
├── run_backend.py                    # Server launch script
└── pytest.ini                        # Automated test configuration
```

---

## ⚡ Quick Start

### 1. Start the API Server
```bash
.venv\Scripts\python run_backend.py
```
The server will start at:
- **API Base:** `http://localhost:8000`
- **Interactive Swagger Docs:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/api/v1/system/health`

### 2. Run Automated Tests
```bash
.venv\Scripts\pytest -v
```

---

## 🔒 Key Security & Performance Features

1. **Zero-Latency Event Logging:**
   - Enqueues events into an in-memory queue (`collections.deque(maxlen=50000)`).
   - Flushes in batches (every 250ms or 500 records) to daily rotated JSON files.
   - PII, passwords, Bearer tokens, and cookies are automatically redacted before disk write.
   - **Non-blocking log prune:** `DELETE /api/v1/system/logs?older_than_days=7` removes old files via atomic file unlinks without database table locks.
2. **SSRF & Scope Gatekeeper:**
   - Validates all target URLs against approved domain boundaries.
   - Resolves DNS and blocks loopback (`127.0.0.1`), private RFC1918 ranges, and AWS metadata addresses (`169.254.169.254`).
3. **Strict 3-Status Result Model:**
   - Restricts execution results strictly to **`PASSED`**, **`FAILED`**, or **`NOT RUN`** (with an explicit `not_run_reason`).
4. **Safe Read-Only Default:**
   - Any state-mutating actions (purchase, delete, checkout) are blocked and tagged `NOT RUN` unless explicit test environment authorization is provided.
