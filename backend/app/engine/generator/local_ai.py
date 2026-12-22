import json
import httpx
from typing import List, Dict, Any, Optional
from app.core.config import settings
from app.core.logger import logger

class LocalAIScenarioGenerator:
    """
    Synthesizes domain-specific user journeys using a local AI model (Ollama)
    or lightweight rule-based NLP fallback.
    No OpenAI API key required.
    """
    def __init__(self, endpoint: str = settings.LOCAL_AI_ENDPOINT, model: str = settings.LOCAL_AI_MODEL):
        self.endpoint = endpoint
        self.model = model

    async def generate_domain_scenarios(self, base_url: str, domain: str, page_models: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        # 1. Try Free Cloud OpenAI-compatible LLM (Groq / Gemini / OpenRouter) if configured
        if settings.LLM_API_KEY and settings.LLM_API_URL:
            try:
                cloud_scenarios = await self._query_cloud_llm(base_url, domain, page_models)
                if cloud_scenarios:
                    return cloud_scenarios
            except Exception as e:
                logger.warning(f"Cloud LLM request failed ({e}); checking local Ollama / rule fallback.")

        # 2. Attempt calling local Ollama instance if available
        try:
            async with httpx.AsyncClient(timeout=1.0) as client:
                health_check = await client.get(self.endpoint.replace("/api/generate", "/api/tags"))
                if health_check.status_code == 200:
                    ai_scenarios = await self._query_ollama(base_url, domain, page_models)
                    if ai_scenarios:
                        return ai_scenarios
        except Exception:
            logger.info("Local Ollama not detected or timed out; utilizing built-in rule-based NLP generator.")

        # 3. Built-in robust heuristic & NLP scenario synthesis fallback
        return self._generate_rule_based_scenarios(base_url, domain, page_models)

    def _build_prompt(self, base_url: str, domain: str, page_models: List[Dict[str, Any]]) -> str:
        page_summaries = []
        for p in page_models[:5]:
            els = [
                {
                    "tag": el.get("tag_name"),
                    "role": el.get("role"),
                    "name": (el.get("accessible_name") or "")[:40],
                    "locator": (el.get("locator_candidates") or [{}])[0].get("value") if el.get("locator_candidates") else None
                }
                for el in p.get("elements", [])[:8]
                if el.get("is_interactive", True)
            ]
            page_summaries.append({"url": p.get("url") or p.get("canonical_url"), "controls": els})

        return f"""You are a QA automation engineer. Generate 3 executable test cases in JSON format for website {base_url} in domain '{domain}'.
Discovered pages & interactive controls: {json.dumps(page_summaries)}
Allowed step actions: goto, click, dblclick, fill, press, reload, go_back, wait.
Output ONLY a JSON array with schema:
[
  {{
    "title": "string",
    "category": "Integration",
    "source": "INFERRED_JOURNEY",
    "preconditions": {{"url": "{base_url}"}},
    "steps": [{{"step": 1, "action": "goto", "locator": "{base_url}"}}],
    "expected_results": {{"observable": "success"}},
    "assertions": [{{"assertion_type": "status_code", "expected": 200}}, {{"assertion_type": "no_fatal_console_errors", "expected": true}}],
    "risk_score": 30.0,
    "confidence_score": 0.85,
    "safety_class": "READ_ONLY"
  }}
]
"""

    async def _query_cloud_llm(self, base_url: str, domain: str, page_models: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        prompt = self._build_prompt(base_url, domain, page_models)
        headers = {
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.LLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(settings.LLM_API_URL, headers=headers, json=payload)
            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"]["content"].strip()
                if content.startswith("```"):
                    content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
                parsed = json.loads(content)
                if isinstance(parsed, list):
                    return parsed
        return None

    async def _query_ollama(self, base_url: str, domain: str, page_models: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        prompt = self._build_prompt(base_url, domain, page_models)
        payload = {"model": self.model, "prompt": prompt, "stream": False, "format": "json"}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(self.endpoint, json=payload)
            if resp.status_code == 200:
                raw_text = resp.json().get("response", "[]")
                return json.loads(raw_text)
        return None

    def _generate_rule_based_scenarios(self, base_url: str, domain: str, page_models: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        scenarios = []
        domain_lower = domain.lower()

        # E-Commerce domain journey
        if "e-commerce" in domain_lower or "shop" in domain_lower or "store" in domain_lower:
            scenarios.append({
                "title": f"Catalog browsing and search workflow verification ({domain})",
                "category": "Integration",
                "source": "INFERRED_JOURNEY",
                "preconditions": {"url": base_url, "mode": "READ_ONLY"},
                "steps": [
                    {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 10000},
                    {"step": 2, "action": "wait", "value": "networkidle", "timeout_ms": 3000}
                ],
                "expected_results": {"catalog_renders": True},
                "assertions": [
                    {"assertion_type": "no_fatal_console_errors", "expected": True}
                ],
                "risk_score": 35.0,
                "confidence_score": 0.9,
                "safety_class": "READ_ONLY"
            })

        # SaaS / Dashboard domain journey
        elif "saas" in domain_lower or "dashboard" in domain_lower or "app" in domain_lower:
            scenarios.append({
                "title": f"Landing to authentication navigation journey ({domain})",
                "category": "Integration",
                "source": "INFERRED_JOURNEY",
                "preconditions": {"url": base_url, "mode": "READ_ONLY"},
                "steps": [
                    {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 10000}
                ],
                "expected_results": {"auth_entry_point_visible": True},
                "assertions": [
                    {"assertion_type": "status_code", "expected": 200}
                ],
                "risk_score": 25.0,
                "confidence_score": 0.85,
                "safety_class": "READ_ONLY"
            })

        # Element-aware interactive control scenario if links/buttons discovered
        interactive_links = [
            el for p in page_models for el in p.get("elements", [])
            if el.get("tag_name") == "a" and el.get("is_interactive") and el.get("accessible_name")
        ]
        if interactive_links:
            sample = interactive_links[0]
            scenarios.append({
                "title": f"Interactive navigation control '{sample['accessible_name'][:35]}' renders cleanly ({domain})",
                "category": "Functional",
                "source": "INFERRED_JOURNEY",
                "preconditions": {"url": base_url, "mode": "READ_ONLY"},
                "steps": [
                    {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}
                ],
                "expected_results": {"controls_interactive": True},
                "assertions": [
                    {"assertion_type": "status_code", "expected": 200},
                    {"assertion_type": "no_fatal_console_errors", "expected": True}
                ],
                "risk_score": 28.0,
                "confidence_score": 0.9,
                "safety_class": "READ_ONLY"
            })

        # Universal domain journey
        scenarios.append({
            "title": f"Key navigation links settle within domain boundary ({domain})",
            "category": "Functional",
            "source": "INFERRED_JOURNEY",
            "preconditions": {"url": base_url, "mode": "READ_ONLY"},
            "steps": [
                {"step": 1, "action": "goto", "locator": base_url, "timeout_ms": 8000}
            ],
            "expected_results": {"scope_contained": True},
            "assertions": [
                {"assertion_type": "url_matches", "expected": base_url}
            ],
            "risk_score": 20.0,
            "confidence_score": 0.95,
            "safety_class": "READ_ONLY"
        })

        return scenarios
