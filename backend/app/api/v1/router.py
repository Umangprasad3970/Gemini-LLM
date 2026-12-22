from fastapi import APIRouter
from app.api.v1.projects import router as projects_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.runs import router as runs_router
from app.api.v1.reports import router as reports_router
from app.api.v1.system import router as system_router
from app.api.v1.audit import router as audit_router

api_v1_router = APIRouter()
api_v1_router.include_router(projects_router)
api_v1_router.include_router(discovery_router)
api_v1_router.include_router(runs_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(system_router)
api_v1_router.include_router(audit_router)
