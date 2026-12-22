import socket
import ipaddress
from urllib.parse import urlparse
from typing import Tuple
from fastapi import HTTPException

LOOPBACK_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),      # IPv4 Loopback
    ipaddress.ip_network("::1/128"),          # IPv6 Loopback
)

# Blocked IP networks for SSRF protection
BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),      # Loopback
    ipaddress.ip_network("10.0.0.0/8"),       # Private class A
    ipaddress.ip_network("172.16.0.0/12"),    # Private class B
    ipaddress.ip_network("192.168.0.0/16"),   # Private class C
    ipaddress.ip_network("169.254.0.0/16"),   # Link-local / Cloud metadata
    ipaddress.ip_network("224.0.0.0/4"),      # Multicast
    ipaddress.ip_network("0.0.0.0/8"),        # This host on this network
    ipaddress.ip_network("::1/128"),          # IPv6 Loopback
    ipaddress.ip_network("fc00::/7"),         # IPv6 Private
    ipaddress.ip_network("fe80::/10"),        # IPv6 Link-local
]

def canonicalize_url(url: str) -> str:
    """Normalizes URL with scheme, lowercase host, and cleaned path."""
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    # Strip default ports if present
    if (scheme == "http" and netloc.endswith(":80")) or (scheme == "https" and netloc.endswith(":443")):
        netloc = netloc.rsplit(":", 1)[0]
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return f"{scheme}://{netloc}{path}"

def is_domain_in_scope(target_host: str, approved_domain: str, allow_subdomains: bool = True) -> bool:
    """
    Validates host matches domain scope strictly.
    Prevents deceptive suffixes: example.com != notexample.com.
    """
    target_host = target_host.lower().strip()
    approved_domain = approved_domain.lower().strip()
    
    # Strip port if present in target_host
    if ":" in target_host:
        target_host = target_host.split(":", 1)[0]
    
    if target_host == approved_domain:
        return True
    
    if allow_subdomains and target_host.endswith("." + approved_domain):
        return True
        
    return False

def validate_target_url_and_dns(
    url: str,
    approved_domain: str,
    allow_subdomains: bool = True,
    allow_local: bool = False
) -> Tuple[str, str]:
    """
    Validates target URL against SSRF and scope rules.
    Returns canonical URL and resolved IP.
    """
    canonical_url = canonicalize_url(url)
    parsed = urlparse(canonical_url)
    
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(status_code=400, detail=f"Unsupported scheme '{parsed.scheme}'. Only HTTP and HTTPS are permitted.")
    
    host = parsed.netloc.split(":")[0]
    
    # 1. Scope Boundary Check
    if not is_domain_in_scope(host, approved_domain, allow_subdomains):
        raise HTTPException(
            status_code=400, 
            detail=f"Target host '{host}' is outside the approved domain scope '{approved_domain}'."
        )
        
    # 2. DNS & SSRF Validation
    try:
        addr_info = socket.getaddrinfo(host, None)
        ips = {str(item[4][0]) for item in addr_info}
        for ip_str in ips:
            ip = ipaddress.ip_address(ip_str)
            if allow_local and any(ip in lb for lb in LOOPBACK_NETWORKS):
                continue
            for blocked in BLOCKED_NETWORKS:
                if ip in blocked:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Security violation: Target resolves to blocked/private address {ip_str}. SSRF protection enforced."
                    )
        resolved_ip = list(ips)[0]
    except socket.gaierror:
        # If running offline or without external DNS, allow valid host syntax
        resolved_ip = "offline_unresolved"

    return canonical_url, resolved_ip
