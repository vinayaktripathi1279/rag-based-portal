import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_db
from app.schemas.health import HealthResponse
from app.services.groq_service import groq_service


logger = logging.getLogger("app.routes.health")
router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Application health check")
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    db_status = "ok"
    pgvector_status = "not_applicable_sqlite"
    checks = {}

    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
        dialect = db.bind.dialect.name if db.bind is not None else "unknown"
        if dialect == "postgresql":
            row = db.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            ).fetchone()
            pgvector_status = "enabled" if row else "missing"
            checks["pgvector"] = pgvector_status
        else:
            checks["pgvector"] = f"fallback ({dialect})"
    except Exception as exc:
        logger.error("Health check DB failure: %s", type(exc).__name__)
        db_status = "error"
        pgvector_status = "unknown"
        checks["database"] = "error"

    llm_ok = groq_service.is_configured()
    checks["groq_api_key"] = "configured" if llm_ok else "missing"
    overall = "healthy" if db_status == "ok" else "degraded"

    return HealthResponse(
        status=overall,
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=db_status,
        pgvector=pgvector_status,
        llm_configured=llm_ok,
        embedding_model=settings.embedding_model_name,
        checks=checks,
    )
