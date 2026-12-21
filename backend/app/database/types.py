from typing import Any, List, Optional

from sqlalchemy import JSON, TypeDecorator
from sqlalchemy.engine import Dialect

try:
    from pgvector.sqlalchemy import Vector as PgVector
except ImportError:  # pragma: no cover
    PgVector = None


class EmbeddingVector(TypeDecorator):
    """Stores 384-d embeddings as pgvector `vector(384)` on PostgreSQL and JSON on SQLite."""

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = 384):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect: Dialect):
        if dialect.name == "postgresql" and PgVector is not None:
            return dialect.type_descriptor(PgVector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(
        self, value: Optional[List[float]], dialect: Dialect
    ) -> Any:
        if value is None:
            return None
        return [float(x) for x in value]

    def process_result_value(
        self, value: Any, dialect: Dialect
    ) -> Optional[List[float]]:
        if value is None:
            return None
        if isinstance(value, str):
            # Defensive parse if pgvector string format appears
            stripped = value.strip("[]")
            if not stripped:
                return []
            return [float(x) for x in stripped.split(",")]
        return [float(x) for x in value]
