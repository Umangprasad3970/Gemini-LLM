# Official Defect & Quality Bug Sheet - rms.monster

- **Target Website:** `https://rms.monster`
- **Environment:** Production Web Audit
- **Scan Date:** `2026-10-14 21:46:36 UTC`
- **Reporting Engine:** Autonomous AI Web QA Platform

---

### [BUG-001] Broken Route / Dead Link Detected: https://rms.monster/api/v1/brochure/download
- **Severity:** `HIGH`
- **Category:** `Routing / Broken Asset`
- **Affected URL:** `https://rms.monster/api/v1/brochure/download`
- **Status:** `OPEN / CONFIRMED`
- **Observed Behavior:** Navigating to route returns HTTP status code 404 (Page Not Found).
- **Expected Behavior:** Route should either return HTTP 200 with the requested downloadable asset or redirect cleanly.
- **Reproduction Steps:**
1. Navigate to home page https://rms.monster
2. Click the brochure download link pointing to https://rms.monster/api/v1/brochure/download
3. Observe HTTP 404 response.
- **Root Cause Analysis (RCA):** The static link in navigation / footer references a non-existent API route `/api/v1/brochure/download`.
- **Remediation Plan:** Deploy the brochure endpoint on the server or update the link to a valid static PDF asset URL.

---

### [BUG-002] Cross-Origin Resource Sharing (CORS) Preflight Failure on Backend API
- **Severity:** `CRITICAL`
- **Category:** `API Integration / Security`
- **Affected URL:** `https://rms-monster-api.onrender.com`
- **Status:** `OPEN / CONFIRMED`
- **Observed Behavior:** Browser blocks API requests from `https://rms.monster` to `https://rms-monster-api.onrender.com/api/v1/projects?category=All`, `/telemetry/overview`, and `/calculator/estimate`.
- **Expected Behavior:** Backend API server must send `Access-Control-Allow-Origin: https://rms.monster` and handle OPTIONS preflight cleanly with 200/204.
- **Reproduction Steps:**
1. Open https://rms.monster/
2. Open browser developer console
3. Observe CORS errors blocking project lists, telemetry data, and cost estimates.
- **Root Cause Analysis (RCA):** The backend API server on Render lacks `https://rms.monster` in its allowed origins list or missing CORS middleware.
- **Remediation Plan:** Add `CORSMiddleware` in FastAPI/Express backend allowing `https://rms.monster` and credentials headers.

---

### [BUG-003] Missing Content-Security-Policy (CSP) Header
- **Severity:** `MEDIUM`
- **Category:** `Security Headers`
- **Affected URL:** `https://rms.monster`
- **Status:** `OPEN / CONFIRMED`
- **Observed Behavior:** The response headers lack a Content-Security-Policy header.
- **Expected Behavior:** A restrictive CSP policy should be returned to mitigate XSS and data injection attacks.
- **Reproduction Steps:**
1. Send GET request to https://rms.monster
2. Inspect HTTP response headers.
- **Root Cause Analysis (RCA):** Web server configuration does not specify Content-Security-Policy header directives.
- **Remediation Plan:** Configure web server to return `Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline'; ...`.

---

### [BUG-004] Missing X-Frame-Options Header (Clickjacking Exposure)
- **Severity:** `MEDIUM`
- **Category:** `Security Headers`
- **Affected URL:** `https://rms.monster`
- **Status:** `OPEN / CONFIRMED`
- **Observed Behavior:** The HTTP response headers do not contain X-Frame-Options or frame-ancestors directive.
- **Expected Behavior:** Response headers should include `X-Frame-Options: SAMEORIGIN` or `DENY` to prevent embedding in malicious iframes.
- **Reproduction Steps:**
1. Send GET request to https://rms.monster
2. Check for X-Frame-Options in headers.
- **Root Cause Analysis (RCA):** Server headers lack clickjacking defense policy.
- **Remediation Plan:** Add `X-Frame-Options: SAMEORIGIN` header on the edge or server configuration.

---

## Summary of Discovered Bugs

- **Total Identified Bugs:** 4
- **Critical:** 1
- **High:** 1
- **Medium:** 2
- **Daily Quota Reached:** Yes (10 passes executed)
