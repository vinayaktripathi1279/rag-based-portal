import logging
import threading
from typing import List

from app.core.config import settings


logger = logging.getLogger("app.services.embedding")


class EmbeddingService:
    """Thread-safe lazy singleton wrapper around SentenceTransformers all-MiniLM-L6-v2."""

    def __init__(
        self,
        model_name: str = settings.embedding_model_name,
        batch_size: int = settings.embedding_batch_size,
    ):
        self.model_name = model_name
        self.batch_size = batch_size
        self.dimension = settings.embedding_dimension
        self._model = None
        self._lock = threading.Lock()

    def _load_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    logger.info(
                        "Loading embedding model",
                        extra={"model": self.model_name},
                    )
                    self._model = SentenceTransformer(self.model_name)
                    if hasattr(self._model, "get_embedding_dimension"):
                        self.dimension = self._model.get_embedding_dimension()
                    else:
                        self.dimension = self._model.get_sentence_embedding_dimension()
        return self._model

    def preload(self) -> None:
        self._load_model()

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate normalized 384-dimensional embeddings in batches."""
        if not texts:
            return []
        model = self._load_model()
        vectors = model.encode(
            texts,
            batch_size=self.batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return [vec.astype("float32").tolist() for vec in vectors]

    def embed_query(self, query: str) -> List[float]:
        """Generate a normalized 384-dimensional embedding for a single user query."""
        cleaned = (query or "").strip()
        if not cleaned:
            return [0.0] * self.dimension
        return self.embed_texts([cleaned])[0]


embedding_service = EmbeddingService()
