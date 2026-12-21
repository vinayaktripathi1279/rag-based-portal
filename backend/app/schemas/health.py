from typing import Dict

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    environment: str
    database: str
    pgvector: str
    llm_configured: bool
    embedding_model: str
    checks: Dict[str, str]
