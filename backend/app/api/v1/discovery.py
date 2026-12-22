from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db import models
from app.schemas.discovery import DiscoveredPageResponse, DiscoveryTriggerResponse
from app.schemas.test_case import TestCaseResponse
from app.engine.crawler.static_crawler import StaticCrawler
from app.engine.crawler.browser_crawler import BrowserCrawler
from app.engine.crawler.site_model import classify_page_type, compute_template_fingerprint
from app.engine.generator.heuristics import generate_heuristic_test_cases
from app.engine.generator.local_ai import LocalAIScenarioGenerator
from app.engine.generator.validator import validate_and_prioritize_tests
from app.engine.integration.integration_suite import synthesize_integration_tests
from app.core.logger import logger

router = APIRouter(prefix="/projects/{project_id}", tags=["Discovery & Generation"])

@router.post("/discover", response_model=DiscoveryTriggerResponse)
async def trigger_discovery(project_id: str, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter_by(id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    logger.info(f"Initiating discovery for project {project.name}", project_id=project.id)

    # 1. Static Crawl
    static_crawler = StaticCrawler(
        approved_domain=project.approved_domain_scope,
        max_pages=project.max_pages,
        max_depth=project.max_depth
    )
    discovered_static = await static_crawler.crawl(project.base_url)

    # 2. Browser Dynamic Crawl for key entry pages
    browser_crawler = BrowserCrawler()
    for item in discovered_static[:5]:
        page_url = item["url"]
        browser_info = await browser_crawler.inspect_page(page_url)
        item["elements"] = browser_info.get("elements", [])
        item["title"] = browser_info.get("title") or item["title"]

    # 3. Persist Pages and Elements to DB
    for item in discovered_static:
        page_url = item["url"]
        page_type = classify_page_type(page_url, item.get("title", ""), item.get("elements", []), item.get("headings", []))
        fingerprint = compute_template_fingerprint(item.get("elements", []))

        page = db.query(models.Page).filter_by(project_id=project.id, canonical_url=page_url).first()
        if not page:
            page = models.Page(
                project_id=project.id,
                canonical_url=page_url,
                page_type=page_type,
                status_code=item.get("status_code", 200),
                template_fingerprint=fingerprint,
                render_status="RENDERED"
            )
            db.add(page)
            db.commit()
            db.refresh(page)

        for el in item.get("elements", []):
            element_rec = models.Element(
                page_id=page.id,
                stable_element_key=el.get("stable_key", "el"),
                tag_name=el.get("tag_name", "div"),
                role=el.get("role"),
                accessible_name=el.get("accessible_name"),
                locator_candidates=el.get("locator_candidates", []),
                bounds=el.get("bounds"),
                is_interactive=el.get("is_interactive", True),
                risk_level=el.get("risk_level", "LOW")
            )
            db.add(element_rec)
        db.commit()

    logger.info(f"Discovery completed for {project.id}. Found {len(discovered_static)} pages.", project_id=project.id)
    return {
        "project_id": project.id,
        "status": "COMPLETED",
        "message": f"Discovered {len(discovered_static)} pages and extracted interactive controls."
    }

@router.get("/pages", response_model=List[DiscoveredPageResponse])
def get_pages(project_id: str, db: Session = Depends(get_db)):
    pages = db.query(models.Page).filter_by(project_id=project_id).all()
    results = []
    for p in pages:
        el_count = db.query(models.Element).filter_by(page_id=p.id).count()
        results.append(DiscoveredPageResponse(
            id=p.id,
            project_id=p.project_id,
            canonical_url=p.canonical_url,
            page_type=p.page_type,
            status_code=p.status_code,
            template_fingerprint=p.template_fingerprint,
            render_status=p.render_status,
            discovered_at=p.discovered_at,
            element_count=el_count
        ))
    return results

@router.post("/generate-tests", response_model=List[TestCaseResponse])
async def generate_tests(project_id: str, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter_by(id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    pages = db.query(models.Page).filter_by(project_id=project.id).all()
    page_dicts = []
    for p in pages:
        elements = db.query(models.Element).filter_by(page_id=p.id).all()
        page_dicts.append({
            "url": p.canonical_url,
            "title": p.canonical_url,
            "elements": [{"tag_name": el.tag_name, "role": el.role, "accessible_name": el.accessible_name, "is_interactive": el.is_interactive} for el in elements]
        })

    # 1. Generate Heuristic Tests
    heuristic_tests = generate_heuristic_test_cases(project.base_url, page_dicts)

    # 2. Generate Local AI Domain Scenarios
    ai_gen = LocalAIScenarioGenerator()
    ai_tests = await ai_gen.generate_domain_scenarios(project.base_url, project.name, page_dicts)

    # 3. Generate Integration INT Chains
    integration_tests = synthesize_integration_tests(project.base_url, page_dicts)

    # Combine and validate
    all_candidate_tests = heuristic_tests + ai_tests + integration_tests
    validated_tests = validate_and_prioritize_tests(all_candidate_tests, project_mode=project.mode)

    saved_test_cases = []
    for tc in validated_tests:
        db_tc = models.TestCase(
            project_id=project.id,
            title=tc["title"],
            category=tc["category"],
            source=tc["source"],
            preconditions=tc.get("preconditions", {}),
            steps=tc.get("steps", []),
            expected_results=tc.get("expected_results", {}),
            assertions=tc.get("assertions", []),
            risk_score=tc.get("risk_score", 0.0),
            confidence_score=tc.get("confidence_score", 1.0),
            safety_class=tc.get("safety_class", "READ_ONLY")
        )
        db.add(db_tc)
        db.commit()
        db.refresh(db_tc)
        saved_test_cases.append(db_tc)

    logger.info(f"Generated {len(saved_test_cases)} test cases for {project.id}", project_id=project.id)
    return saved_test_cases

@router.get("/test-cases", response_model=List[TestCaseResponse])
def get_test_cases(project_id: str, db: Session = Depends(get_db)):
    return db.query(models.TestCase).filter_by(project_id=project_id).order_by(models.TestCase.risk_score.desc()).all()
