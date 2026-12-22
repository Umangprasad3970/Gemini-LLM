// AegisQA Interactive Frontend Logic

document.addEventListener("DOMContentLoaded", () => {
    const targetUrlInput = document.getElementById("target-url");
    const domainScopeInput = document.getElementById("domain-scope");
    const industrySelect = document.getElementById("domain-industry");
    const crawlDepthInput = document.getElementById("crawl-depth");
    const pagesValSpan = document.getElementById("pages-val");
    const safetyModeSelect = document.getElementById("safety-mode");
    const allowLocalCheckbox = document.getElementById("allow-local");
    const auditForm = document.getElementById("audit-form");
    const startBtn = document.getElementById("start-audit-btn");

    const launchpadSection = document.getElementById("launchpad-section");
    const progressSection = document.getElementById("progress-section");
    const reportSection = document.getElementById("report-section");

    const liveAuditId = document.getElementById("live-audit-id");
    const progressFill = document.getElementById("progress-fill");
    const progressPercentage = document.getElementById("progress-percentage");
    const progressMessage = document.getElementById("progress-message");
    const tickerText = document.getElementById("ticker-text");

    let currentPollInterval = null;
    let currentReportData = null;

    // 1. Auto-infer domain scope from URL as user types
    targetUrlInput.addEventListener("input", (e) => {
        let val = e.target.value.trim();
        try {
            if (!val.startsWith("http://") && !val.startsWith("https://")) {
                val = "https://" + val;
            }
            const parsed = new URL(val);
            if (parsed.hostname && !domainScopeInput.value_touched) {
                domainScopeInput.value = parsed.hostname;
            }
            if (allowLocalCheckbox && !allowLocalCheckbox.user_touched) {
                const h = parsed.hostname.toLowerCase();
                allowLocalCheckbox.checked = (h === "localhost" || h === "127.0.0.1" || h === "::1" || h === "[::1]");
            }
        } catch (_) {
            // Ignore partial typing
        }
    });

    domainScopeInput.addEventListener("input", () => {
        domainScopeInput.value_touched = true;
    });

    if (allowLocalCheckbox) {
        allowLocalCheckbox.addEventListener("change", () => {
            allowLocalCheckbox.user_touched = true;
        });
    }

    // 2. Slider depth updates
    crawlDepthInput.addEventListener("input", (e) => {
        pagesValSpan.textContent = e.target.value;
    });

    // 3. Form Submission
    auditForm.addEventListener("submit", async (e) => {
        e.preventDefault();

        const url = targetUrlInput.value.trim();
        const domain = domainScopeInput.value.trim() || new URL(url).hostname;
        const industry = industrySelect.value;
        const mode = safetyModeSelect.value;
        const maxPages = parseInt(crawlDepthInput.value, 10);
        const allowLocal = allowLocalCheckbox ? allowLocalCheckbox.checked : false;

        if (!url || !domain) {
            alert("Please enter a valid website URL and domain scope.");
            return;
        }

        // Switch view to progress
        launchpadSection.style.display = "none";
        reportSection.style.display = "none";
        progressSection.style.display = "block";
        window.scrollTo({ top: 0, behavior: "smooth" });

        startBtn.disabled = true;

        try {
            const resp = await fetch("/api/v1/audit/start", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    url: url,
                    domain: domain,
                    industry: industry,
                    mode: mode,
                    max_pages: maxPages,
                    allow_local: allowLocal
                })
            });

            if (!resp.ok) {
                const errData = await resp.json();
                throw new Error(errData.detail || "Failed to initiate audit.");
            }

            const data = await resp.json();
            const auditId = data.audit_id;
            liveAuditId.textContent = `Job ID: ${auditId.slice(0, 8)}`;

            // Start polling progress
            startPollingProgress(auditId);

        } catch (err) {
            alert(`Audit Error: ${err.message}`);
            launchpadSection.style.display = "block";
            progressSection.style.display = "none";
            startBtn.disabled = false;
        }
    });

    // 4. Polling Progress Loop
    function startPollingProgress(auditId) {
        if (currentPollInterval) clearInterval(currentPollInterval);

        currentPollInterval = setInterval(async () => {
            try {
                const res = await fetch(`/api/v1/audit/${auditId}/status`);
                if (!res.ok) return;

                const job = await res.json();
                const pct = job.progress_pct || 10;
                progressFill.style.width = `${pct}%`;
                progressPercentage.textContent = `${pct}%`;
                progressMessage.textContent = job.message || "Processing...";
                tickerText.textContent = `[${job.stage || "INIT"}] ${job.message || "Running step..."}`;

                updateStepper(job.stage, pct);

                if (job.status === "COMPLETED") {
                    clearInterval(currentPollInterval);
                    currentReportData = job.report;
                    setTimeout(() => renderReport(job.report), 600);
                } else if (job.status === "FAILED") {
                    clearInterval(currentPollInterval);
                    alert(`Audit halted: ${job.message}`);
                    launchpadSection.style.display = "block";
                    progressSection.style.display = "none";
                    startBtn.disabled = false;
                }
            } catch (err) {
                console.error("Poll error:", err);
            }
        }, 900);
    }

    function updateStepper(stage, pct) {
        const stageMap = {
            "INIT": 1,
            "RECONNAISSANCE": 1,
            "DISCOVERY": 2,
            "SCENARIO_GENERATION": 3,
            "EXECUTION": 4,
            "ANALYSIS_AND_REPORT": 5
        };
        const currentStageNum = stageMap[stage] || 1;

        for (let i = 1; i <= 5; i++) {
            const node = document.getElementById(`step-node-${i}`);
            const conn = document.getElementById(`step-conn-${i}`);

            if (node) {
                if (i <= currentStageNum) {
                    node.classList.add("active");
                } else {
                    node.classList.remove("active");
                }
            }
            if (conn) {
                if (i < currentStageNum) {
                    conn.classList.add("active");
                } else {
                    conn.classList.remove("active");
                }
            }
        }
    }

    // 5. Render Executive Report
    function renderReport(report) {
        progressSection.style.display = "none";
        reportSection.style.display = "block";
        window.scrollTo({ top: 0, behavior: "smooth" });

        document.getElementById("rep-project-name").textContent = report.project_name;
        const targetLink = document.getElementById("rep-target-url");
        targetLink.href = report.base_url;
        targetLink.textContent = report.base_url;
        document.getElementById("rep-scope").textContent = report.approved_domain_scope;
        document.getElementById("rep-date").textContent = report.scan_date;

        // Grade badge
        const gradeBadge = document.getElementById("rep-grade-badge");
        gradeBadge.textContent = report.grade;
        document.getElementById("rep-score-num").textContent = report.overall_score;

        // Color grade circle
        if (report.grade.startsWith("A")) {
            gradeBadge.style.background = "linear-gradient(135deg, #10b981 0%, #059669 100%)";
            gradeBadge.style.boxShadow = "0 0 24px rgba(16, 185, 129, 0.4)";
        } else if (report.grade === "B") {
            gradeBadge.style.background = "linear-gradient(135deg, #38bdf8 0%, #2563eb 100%)";
        } else if (report.grade === "C") {
            gradeBadge.style.background = "linear-gradient(135deg, #f59e0b 0%, #d97706 100%)";
        } else {
            gradeBadge.style.background = "linear-gradient(135deg, #f43f5e 0%, #dc2626 100%)";
        }

        // Stats
        document.getElementById("stat-total").textContent = report.total_tests;
        document.getElementById("stat-passed").textContent = report.passed_tests;
        document.getElementById("stat-failed").textContent = report.failed_tests;
        document.getElementById("stat-notrun").textContent = report.not_run_tests;

        // Category scorecard table
        const tbody = document.getElementById("category-tbody");
        tbody.innerHTML = "";
        (report.category_scores || []).forEach(cs => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><strong>${cs.category}</strong></td>
                <td>${cs.weight_pct}%</td>
                <td>
                    <div class="mini-progress-bar">
                        <div class="mini-progress-fill" style="width: ${cs.score}%;"></div>
                    </div>
                </td>
                <td style="color: var(--pass); font-weight: 600;">${cs.passed_count}</td>
                <td style="color: var(--fail); font-weight: 600;">${cs.failed_count}</td>
                <td style="color: var(--notrun); font-weight: 600;">${cs.not_run_count}</td>
                <td><strong>${cs.score}%</strong></td>
            `;
            tbody.appendChild(tr);
        });

        // Findings
        const findingsContainer = document.getElementById("findings-container");
        const countPill = document.getElementById("findings-count-pill");
        findingsContainer.innerHTML = "";

        const findingsList = report.findings || [];
        countPill.textContent = `${findingsList.length} Issues`;

        if (findingsList.length === 0) {
            findingsContainer.innerHTML = `
                <div style="padding: 1.5rem; text-align: center; color: var(--pass);">
                    ✨ Excellent! No functional or security defects identified in this run.
                </div>
            `;
        } else {
            findingsList.forEach(f => {
                const item = document.createElement("div");
                item.className = "finding-item";
                item.innerHTML = `
                    <div class="finding-top">
                        <span class="finding-title">${f.title}</span>
                        <span class="severity-tag sev-${f.severity}">${f.severity}</span>
                    </div>
                    <div class="finding-urls">Affected URLs: ${(f.affected_urls || []).join(", ")}</div>
                    <div class="remediation-box">
                        <div class="remediation-title">Suggested Remediation:</div>
                        <div>${f.remediation_suggestion}</div>
                    </div>
                `;
                findingsContainer.appendChild(item);
            });
        }

        // Evidence Screenshots
        const evidenceCard = document.getElementById("evidence-card");
        const evidenceGrid = document.getElementById("evidence-grid");
        const evidencePill = document.getElementById("evidence-count-pill");
        const screenshots = report.evidence_screenshots || [];
        if (evidenceCard && evidenceGrid && screenshots.length > 0) {
            evidenceCard.style.display = "block";
            evidencePill.textContent = `${screenshots.length} Screenshots`;
            evidenceGrid.innerHTML = "";
            screenshots.slice(0, 8).forEach(ev => {
                const card = document.createElement("div");
                card.className = "evidence-item";
                const color = ev.status === "PASSED" ? "var(--pass)" : "var(--fail)";
                card.innerHTML = `
                    <a href="${ev.url}" target="_blank">
                        <img src="${ev.url}" alt="${ev.test_title}" loading="lazy">
                    </a>
                    <div class="evidence-caption">
                        <span title="${ev.test_title}">${ev.test_title}</span>
                        <span style="color: ${color}; font-weight: 600;">${ev.status}</span>
                    </div>
                `;
                evidenceGrid.appendChild(card);
            });
        } else if (evidenceCard) {
            evidenceCard.style.display = "none";
        }

        // Exclusions
        const exclList = document.getElementById("exclusions-list");
        exclList.innerHTML = "";
        (report.limitations_and_exclusions || []).forEach(ex => {
            const li = document.createElement("li");
            li.textContent = ex;
            exclList.appendChild(li);
        });
    }

    // 6. Action Handlers
    document.getElementById("btn-audit-another").addEventListener("click", () => {
        reportSection.style.display = "none";
        launchpadSection.style.display = "block";
        startBtn.disabled = false;
        loadAuditHistory();
        window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // 7. Recent Audits History
    async function loadAuditHistory() {
        const historyCard = document.getElementById("history-card");
        const historyBody = document.getElementById("history-tbody");
        if (!historyCard || !historyBody) return;
        try {
            const resp = await fetch("/api/v1/audit/history?limit=8");
            if (!resp.ok) return;
            const data = await resp.json();
            const items = data.history || [];
            if (items.length === 0) {
                historyCard.style.display = "none";
                return;
            }
            historyCard.style.display = "block";
            historyBody.innerHTML = "";
            items.forEach(item => {
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td><strong>${item.approved_domain_scope}</strong></td>
                    <td>${item.scan_date}</td>
                    <td>${item.passed_tests}/${item.total_tests} passed</td>
                    <td>${item.findings_count} issues</td>
                    <td><button type="button" class="btn-secondary btn-sm view-run-btn" data-run-id="${item.run_id}">View Report</button></td>
                `;
                historyBody.appendChild(tr);
            });
            historyBody.querySelectorAll(".view-run-btn").forEach(btn => {
                btn.addEventListener("click", async () => {
                    const runId = btn.getAttribute("data-run-id");
                    const repResp = await fetch(`/api/v1/runs/${runId}/report?format=json`);
                    if (repResp.ok) {
                        const rep = await repResp.json();
                        currentReportData = rep;
                        launchpadSection.style.display = "none";
                        progressSection.style.display = "none";
                        renderReport(rep);
                    }
                });
            });
        } catch (err) {
            console.error("Failed to load audit history:", err);
        }
    }

    const refreshHistBtn = document.getElementById("btn-refresh-history");
    if (refreshHistBtn) refreshHistBtn.addEventListener("click", loadAuditHistory);
    loadAuditHistory();

    // 8. System Logs Modal
    const logsModal = document.getElementById("logs-modal");
    const logsList = document.getElementById("logs-list");
    const btnViewLogs = document.getElementById("btn-view-logs");
    const btnCloseLogs = document.getElementById("btn-close-logs");

    if (btnViewLogs && logsModal) {
        btnViewLogs.addEventListener("click", async () => {
            logsModal.style.display = "flex";
            logsList.textContent = "Loading logs...";
            try {
                const resp = await fetch("/api/v1/system/logs?limit=50");
                const data = await resp.json();
                const logs = data.logs || [];
                if (logs.length === 0) {
                    logsList.textContent = "No recent log entries.";
                    return;
                }
                logsList.innerHTML = "";
                logs.forEach(entry => {
                    const div = document.createElement("div");
                    div.className = "log-row";
                    const lvl = entry.level || "INFO";
                    div.innerHTML = `<span class="log-lvl-${lvl}">[${lvl}]</span> <span>${entry.timestamp || ""}</span> — ${entry.message || ""}`;
                    logsList.appendChild(div);
                });
            } catch (err) {
                logsList.textContent = `Error loading logs: ${err.message}`;
            }
        });
    }
    if (btnCloseLogs && logsModal) {
        btnCloseLogs.addEventListener("click", () => {
            logsModal.style.display = "none";
        });
    }

    document.getElementById("btn-download-html").addEventListener("click", () => {
        if (!currentReportData || !currentReportData.run_id) return;
        window.open(`/api/v1/runs/${currentReportData.run_id}/report?format=html`, "_blank");
    });

    document.getElementById("btn-download-json").addEventListener("click", () => {
        if (!currentReportData) return;
        const blob = new Blob([JSON.stringify(currentReportData, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `qa_report_${currentReportData.run_id}.json`;
        a.click();
        URL.revokeObjectURL(url);
    });
});
