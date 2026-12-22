import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List
from jinja2 import Template
from app.core.config import settings

HTML_REPORT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>QA Audit Report - {{ project_name }}</title>
    <style>
        :root {
            --bg: #0f172a;
            --surface: #1e293b;
            --border: #334155;
            --text: #f8fafc;
            --text-muted: #94a3b8;
            --primary: #38bdf8;
            --pass: #22c55e;
            --fail: #ef4444;
            --notrun: #f59e0b;
        }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 2rem; }
        .container { max-width: 1100px; margin: 0 auto; }
        .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 1.5rem; margin-bottom: 2rem; }
        .badge { display: inline-block; padding: 0.25rem 0.75rem; border-radius: 9999px; font-weight: bold; font-size: 0.875rem; }
        .badge-grade { font-size: 1.5rem; padding: 0.5rem 1.25rem; background: var(--primary); color: #000; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 1rem; margin-bottom: 2rem; }
        .card { background: var(--surface); padding: 1.25rem; border-radius: 0.5rem; border: 1px solid var(--border); }
        .card h3 { margin: 0 0 0.5rem 0; font-size: 0.875rem; color: var(--text-muted); text-transform: uppercase; }
        .card .stat { font-size: 1.75rem; font-weight: bold; }
        table { width: 100%; border-collapse: collapse; margin-top: 1rem; }
        th, td { text-align: left; padding: 0.75rem 1rem; border-bottom: 1px solid var(--border); }
        th { background: #0b1120; color: var(--text-muted); }
        .sev-CRITICAL { color: #f87171; font-weight: bold; }
        .sev-HIGH { color: #fb923c; font-weight: bold; }
        .sev-MEDIUM { color: #facc15; }
        .sev-LOW { color: #38bdf8; }
        .remedy { background: #111827; padding: 0.5rem; border-radius: 4px; font-family: monospace; font-size: 0.85rem; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>Quality Assurance Executive Report</h1>
                <p style="color: var(--text-muted); margin: 0;">Target: <a href="{{ base_url }}" style="color: var(--primary);">{{ base_url }}</a> | Scope: {{ approved_domain_scope }}</p>
                <p style="color: var(--text-muted); font-size: 0.85rem; margin-top: 4px;">Run ID: {{ run_id }} | Generated: {{ scan_date }}</p>
            </div>
            <div>
                <span class="badge badge-grade">Grade: {{ grade }} ({{ overall_score }}/100)</span>
            </div>
        </div>

        <div class="grid">
            <div class="card">
                <h3>Total Executed Tests</h3>
                <div class="stat">{{ total_tests }}</div>
            </div>
            <div class="card">
                <h3>Passed</h3>
                <div class="stat" style="color: var(--pass);">{{ passed_tests }}</div>
            </div>
            <div class="card">
                <h3>Failed</h3>
                <div class="stat" style="color: var(--fail);">{{ failed_tests }}</div>
            </div>
            <div class="card">
                <h3>Not Run</h3>
                <div class="stat" style="color: var(--notrun);">{{ not_run_tests }}</div>
            </div>
        </div>

        <h2>Category Scorecard</h2>
        <table>
            <thead>
                <tr>
                    <th>Category</th>
                    <th>Weight</th>
                    <th>Passed</th>
                    <th>Failed</th>
                    <th>Not Run</th>
                    <th>Category Score</th>
                </tr>
            </thead>
            <tbody>
                {% for cs in category_scores %}
                <tr>
                    <td><strong>{{ cs.category }}</strong></td>
                    <td>{{ cs.weight_pct }}%</td>
                    <td style="color: var(--pass);">{{ cs.passed_count }}</td>
                    <td style="color: var(--fail);">{{ cs.failed_count }}</td>
                    <td style="color: var(--notrun);">{{ cs.not_run_count }}</td>
                    <td><strong>{{ cs.score }}%</strong></td>
                </tr>
                {% endfor %}
            </tbody>
        </table>

        <h2 style="margin-top: 2.5rem;">Defect Findings & Traceability</h2>
        {% if findings %}
        <table>
            <thead>
                <tr>
                    <th>Severity</th>
                    <th>Defect Title</th>
                    <th>Affected URLs</th>
                    <th>Remediation Suggestion</th>
                </tr>
            </thead>
            <tbody>
                {% for f in findings %}
                <tr>
                    <td><span class="sev-{{ f.severity }}">{{ f.severity }}</span></td>
                    <td>{{ f.title }}</td>
                    <td>
                        {% for url in f.affected_urls %}
                        <div>{{ url }}</div>
                        {% endfor %}
                    </td>
                    <td><div class="remedy">{{ f.remediation_suggestion }}</div></td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        {% else %}
        <p style="color: var(--pass);">No critical or functional defects identified during this run.</p>
        {% endif %}

        <h2 style="margin-top: 2.5rem;">Limitations and Scope Boundaries</h2>
        <ul>
            {% for item in limitations_and_exclusions %}
            <li style="color: var(--text-muted);">{{ item }}</li>
            {% endfor %}
        </ul>
    </div>
</body>
</html>
"""

class ReportGenerationService:
    """
    Renders structured audit reports in JSON and HTML formats.
    """
    def generate_report(self, report_data: Dict[str, Any], output_format: str = "json") -> Dict[str, Any]:
        run_id = report_data.get("run_id", "run")
        
        if output_format == "html":
            template = Template(HTML_REPORT_TEMPLATE)
            rendered_html = template.render(**report_data)
            out_file = settings.REPORTS_DIR / f"report_{run_id}.html"
            with open(out_file, "w", encoding="utf-8") as f:
                f.write(rendered_html)
            return {"format": "html", "file_path": str(out_file), "content": rendered_html}

        # Default JSON format
        out_file = settings.REPORTS_DIR / f"report_{run_id}.json"
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2, default=str)
        return {"format": "json", "file_path": str(out_file), "data": report_data}
