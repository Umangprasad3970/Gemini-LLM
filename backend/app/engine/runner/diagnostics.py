from typing import Dict, Any

def diagnose_failure_layer(error_message: str, run_context: Dict[str, Any]) -> Dict[str, str]:
    """
    Maps observed runtime failures to the responsible architectural layer
    according to SRS Section 9.4 (Integration failure diagnosis matrix).
    """
    msg_lower = error_message.lower()
    status_code = run_context.get("status_code", 0)

    if "500" in msg_lower or "502" in msg_lower or "503" in msg_lower or status_code >= 500:
        return {
            "layer": "Backend or Dependency",
            "suggestion": "Check backend application logs and downstream service health."
        }

    if "401" in msg_lower or "403" in msg_lower or status_code in (401, 403):
        return {
            "layer": "Authentication & Authorization Gateway",
            "suggestion": "Ensure valid test session credentials and server-side route authorization rules."
        }

    if "timeout" in msg_lower or "navigation timeout" in msg_lower:
        return {
            "layer": "Network / Backend Latency",
            "suggestion": "Endpoint or page asset settling exceeded SLA threshold."
        }

    if "syntaxerror" in msg_lower or "typeerror" in msg_lower or "uncaught" in msg_lower:
        return {
            "layer": "Client-Side Frontend Bundle",
            "suggestion": "Uncaught JavaScript runtime exception occurred during rendering or event handling."
        }

    if "url mismatch" in msg_lower or "redirect" in msg_lower:
        return {
            "layer": "Client Router / Redirect Chain",
            "suggestion": "Router or server redirect led to unexpected route destination."
        }

    return {
        "layer": "UI Event Handler / Presentation Layer",
        "suggestion": "Verify element selector, visibility, and client-side validation logic."
    }
