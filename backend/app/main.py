import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, auth, chat, dashboard, documents, health
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.database.session import init_db
from app.services.embedding_service import embedding_service


configure_logging(settings.log_level)
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    init_db()
    if settings.preload_embedding_model:
        try:
            embedding_service.preload()
        except Exception as exc:
            logger.warning("Embedding preload skipped: %s", type(exc).__name__)
    logger.info(
        "Application started",
        extra={"model": settings.groq_model},
    )
    yield
    logger.info("Application shutting down")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Enterprise Retrieval-Augmented Generation (RAG) Knowledge Assistant API "
        "powered by FastAPI, PostgreSQL + pgvector, Sentence Transformers (all-MiniLM-L6-v2), "
        "and Groq LLM."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(dashboard.router)
app.include_router(admin.router)


@app.get("/", tags=["Root"])
def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health",
    }
