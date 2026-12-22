import pytest
from fastapi import HTTPException
from app.core.security import canonicalize_url, is_domain_in_scope, validate_target_url_and_dns

def test_canonicalize_url():
    assert canonicalize_url("example.com") == "https://example.com/"
    assert canonicalize_url("http://example.com:80/path/") == "http://example.com/path"
    assert canonicalize_url("https://example.com:443/") == "https://example.com/"

def test_domain_scope_matching():
    assert is_domain_in_scope("example.com", "example.com") is True
    assert is_domain_in_scope("app.example.com", "example.com", allow_subdomains=True) is True
    assert is_domain_in_scope("notexample.com", "example.com") is False
    assert is_domain_in_scope("example.com.attacker.com", "example.com") is False

def test_ssrf_blocking_loopback():
    with pytest.raises(HTTPException) as exc:
        validate_target_url_and_dns("http://127.0.0.1:8000", "127.0.0.1")
    assert "SSRF protection" in exc.value.detail or "Target host" in exc.value.detail

def test_allow_local_loopback_opt_in():
    canonical, ip = validate_target_url_and_dns("http://127.0.0.1:3000", "127.0.0.1", allow_local=True)
    assert canonical == "http://127.0.0.1:3000/"
    assert ip == "127.0.0.1"
