from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db import models
from app.schemas.project import ProjectCreate, ProjectResponse, ScopeApprovalCreate
from app.core.security import validate_target_url_and_dns
from app.core.logger import logger

router = APIRouter(prefix="/projects", tags=["Projects"])

@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    # 1. Validate Target URL & DNS (SSRF and Scope Protection)
    canonical_url, resolved_ip = validate_target_url_and_dns(
        url=payload.base_url,
        approved_domain=payload.approved_domain_scope,
        allow_subdomains=True
    )

    # 2. Ensure or create a local default user
    user = db.query(models.User).filter_by(username="local_admin").first()
    if not user:
        user = models.User(username="local_admin", password_hash="local_secret_hash", role="ADMIN")
        db.add(user)
        db.commit()
        db.refresh(user)

    # 3. Create Project record
    project = models.Project(
        owner_user_id=user.id,
        name=payload.name,
        base_url=canonical_url,
        approved_domain_scope=payload.approved_domain_scope.lower(),
        mode=payload.mode,
        max_pages=payload.max_pages,
        max_depth=payload.max_depth
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    logger.info(
        f"Project created: {project.name} ({project.base_url})",
        project_id=project.id,
        metadata={"resolved_ip": resolved_ip, "scope": project.approved_domain_scope}
    )
    return project

@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter_by(id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project

@router.post("/{project_id}/scope-approval")
def approve_scope(project_id: str, payload: ScopeApprovalCreate, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter_by(id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not payload.confirm_ownership:
        raise HTTPException(status_code=400, detail="Must confirm authorization before active crawling/testing.")

    approval = models.ScopeApproval(
        project_id=project.id,
        authorised_by=project.owner_user_id,
        allowed_hosts=payload.allowed_hosts or [project.approved_domain_scope],
        allow_subdomains=payload.allow_subdomains
    )
    db.add(approval)
    db.commit()
    db.refresh(approval)

    logger.info(f"Scope authorized for project {project_id}", project_id=project.id)
    return {"status": "AUTHORIZED", "project_id": project.id, "approval_id": approval.id}
