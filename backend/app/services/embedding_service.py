import logging
import threading
from typing import List

import numpy as np

from app.core.config import settings


logger = logging.getLogger("app.services.embedding")


class EmbeddingService:
    """Thread-safe lazy singleton supporting ONNX Runtime (low-RAM prod) and SentenceTransformers.

    Both backends run the exact same `sentence-transformers/all-MiniLM-L6-v2` weights and
    produce L2-normalized 384-dimensional embeddings.
    """

    def __init__(
        self,
        model_name: str = settings.embedding_model_name,
        batch_size: int = settings.embedding_batch_size,
    ):
        self.model_name = model_name
        self.batch_size = batch_size
        self.dimension = settings.embedding_dimension
        self._st_model = None
        self._onnx_session = None
        self._tokenizer = None
        self._backend: str | None = None
        self._lock = threading.Lock()

    def _repo_id(self) -> str:
        if "/" in self.model_name:
            return self.model_name
        return f"sentence-transformers/{self.model_name}"

    def _ensure_loaded(self) -> None:
        if self._backend is not None:
            return
        with self._lock:
            if self._backend is not None:
                return

            # Prefer lightweight ONNX Runtime in production / when sentence-transformers isn't installed
            try:
                import onnxruntime as ort
                from huggingface_hub import hf_hub_download
                from tokenizers import Tokenizer

                repo_id = self._repo_id()
                try:
                    model_path = hf_hub_download(
                        repo_id=repo_id,
                        filename="onnx/model.onnx",
                        local_files_only=True,
                    )
                    tok_path = hf_hub_download(
                        repo_id=repo_id,
                        filename="tokenizer.json",
                        local_files_only=True,
                    )
                except Exception:
                    model_path = hf_hub_download(
                        repo_id=repo_id, filename="onnx/model.onnx"
                    )
                    tok_path = hf_hub_download(
                        repo_id=repo_id, filename="tokenizer.json"
                    )

                sess_opts = ort.SessionOptions()
                sess_opts.intra_op_num_threads = 1
                sess_opts.inter_op_num_threads = 1

                tokenizer = Tokenizer.from_file(tok_path)
                tokenizer.enable_truncation(max_length=256)
                tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

                self._onnx_session = ort.InferenceSession(
                    model_path,
                    sess_options=sess_opts,
                    providers=["CPUExecutionProvider"],
                )
                self._tokenizer = tokenizer
                self._backend = "onnx"
                logger.info(
                    "Loaded ONNX embedding model",
                    extra={"model": repo_id},
                )
                return
            except Exception as exc:
                logger.exception(
                    "ONNX embedding backend unavailable (%s: %s); falling back to SentenceTransformers",
                    type(exc).__name__,
                    exc,
                )

            from sentence_transformers import SentenceTransformer

            logger.info(
                "Loading SentenceTransformers embedding model",
                extra={"model": self.model_name},
            )
            st_model = SentenceTransformer(self.model_name)
            if hasattr(st_model, "get_embedding_dimension"):
                self.dimension = st_model.get_embedding_dimension()
            else:
                self.dimension = st_model.get_sentence_embedding_dimension()
            self._st_model = st_model
            self._backend = "st"

    def preload(self) -> None:
        self._ensure_loaded()

    def _encode_onnx_batch(self, batch: List[str]) -> np.ndarray:
        encodings = self._tokenizer.encode_batch(batch)
        input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
        attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        token_type_ids = np.zeros_like(input_ids, dtype=np.int64)

        input_names = {inp.name for inp in self._onnx_session.get_inputs()}
        feed = {"input_ids": input_ids, "attention_mask": attention_mask}
        if "token_type_ids" in input_names:
            feed["token_type_ids"] = token_type_ids

        outputs = self._onnx_session.run(None, feed)[0]  # (B, seq_len, hidden)
        mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
        summed = np.sum(outputs * mask_expanded, axis=1)
        counts = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
        pooled = summed / counts

        # L2 normalize
        norms = np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), a_min=1e-9, a_max=None)
        return (pooled / norms).astype(np.float32)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate normalized 384-dimensional embeddings in batches."""
        if not texts:
            return []
        self._ensure_loaded()

        if self._backend == "onnx":
            results: List[List[float]] = []
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start : start + self.batch_size]
                vecs = self._encode_onnx_batch(batch)
                results.extend(v.tolist() for v in vecs)
            return results

        vectors = self._st_model.encode(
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
