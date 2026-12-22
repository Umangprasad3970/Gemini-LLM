import re
import hashlib
from typing import Dict, Any, List

def classify_page_type(url: str, title: str, elements: List[Dict[str, Any]], headings: List[str]) -> str:
    """
    Infers page template archetype:
    LANDING, LOGIN, REGISTRATION, FORM, SEARCH, DETAIL, LISTING, DASHBOARD, CHECKOUT, ERROR
    """
    text_corpus = f"{url} {title} {' '.join(headings)}".lower()
    
    # Check for error pages
    if "404" in text_corpus or "not found" in text_corpus or "500" in text_corpus:
        return "ERROR"
    
    # Check for login / auth
    has_pwd = any(el.get("tag_name") == "input" and "password" in str(el).lower() for el in elements)
    if "login" in text_corpus or "sign in" in text_corpus or has_pwd:
        if "register" in text_corpus or "sign up" in text_corpus:
            return "REGISTRATION"
        return "LOGIN"
        
    # Check for checkout / cart
    if "checkout" in text_corpus or "cart" in text_corpus or "payment" in text_corpus:
        return "CHECKOUT"
        
    # Check for search
    if "search" in text_corpus or any("search" in el.get("accessible_name", "").lower() for el in elements):
        return "SEARCH"

    # Check for dashboard
    if "dashboard" in text_corpus or "analytics" in text_corpus or "overview" in text_corpus:
        return "DASHBOARD"

    # Check for forms / contact
    has_inputs = sum(1 for el in elements if el.get("tag_name") in ("input", "textarea", "select"))
    if "contact" in text_corpus or has_inputs >= 3:
        return "FORM"

    # Check for listing vs detail
    if "product" in text_corpus or "item" in text_corpus or "detail" in text_corpus:
        return "DETAIL"
    
    if url.rstrip("/").count("/") <= 3:
        return "LANDING"

    return "LISTING"

def compute_template_fingerprint(elements: List[Dict[str, Any]]) -> str:
    """Generates structural fingerprint from tag and role distribution to detect duplicate templates."""
    structure = [f"{el.get('tag_name')}:{el.get('role', '')}" for el in elements[:30]]
    raw = "|".join(structure)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
