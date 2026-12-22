import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check_endpoint():
    response = client.get("/api/v1/system/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ("HEALTHY", "DEGRADED")
    assert "version" in data

def test_create_project_and_scope_rejection():
    # Attempting to create project with out-of-scope or private IP target
    bad_payload = {
        "name": "Localhost Attack Attempt",
        "base_url": "http://127.0.0.1:8000",
        "approved_domain_scope": "127.0.0.1",
        "mode": "READ_ONLY"
    }
    response = client.post("/api/v1/projects", json=bad_payload)
    assert response.status_code == 400
    assert "SSRF" in response.json()["detail"] or "blocked" in response.json()["detail"]

def test_prune_logs_endpoint():
    response = client.delete("/api/v1/system/logs?older_than_days=14")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert "deleted_log_files_count" in data
