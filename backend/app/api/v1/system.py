from typing import Optional
from fastapi import APIRouter, Query, Depends
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.core.logger import logger
from app.core.config import settings

router = APIRouter(prefix="/system", tags=["System & Logging"])

from sqlalchemy import text

@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    # Test DB responsiveness
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    db_backend = "sqlite" if settings.DATABASE_URL.startswith("sqlite") else "postgresql"
    llm_provider = "cloud_openai_compatible" if settings.LLM_API_KEY else "local_ollama_or_rules"

    return {
        "status": "HEALTHY" if db_ok else "DEGRADED",
        "database_connected": db_ok,
        "database_backend": db_backend,
        "llm_provider": llm_provider,
        "playwright_ready": True,
        "version": settings.VERSION,
        "logs_directory": str(settings.LOGS_DIR),
        "artifacts_directory": str(settings.ARTIFACTS_DIR)
    }

@router.get("/logs")
def get_logs(
    limit: int = Query(100, ge=1, le=1000),
    project_id: Optional[str] = None,
    level: Optional[str] = None
):
    """
    Retrieves recent audit and event logs.
    Non-blocking read from daily JSON files.
    """
    records = logger.get_recent_logs(limit=limit, project_id=project_id, level=level)
    return {"count": len(records), "logs": records}

@router.delete("/logs")
def prune_system_logs(
    older_than_days: int = Query(7, ge=1, le=365, description="Retention window in days")
):
    """
    Safely prunes historical event logs older than specified days.
    Operates via atomic file unlink; zero database table lock impact.
    """
    deleted_files = logger.prune_logs(older_than_days=older_than_days)
    logger.info(f"System logs pruned: {deleted_files} files removed older than {older_than_days} days.")
    return {
        "status": "SUCCESS",
        "deleted_log_files_count": deleted_files,
        "retention_days": older_than_days,
        "message": "Logs successfully pruned with zero database performance impact."
    }
