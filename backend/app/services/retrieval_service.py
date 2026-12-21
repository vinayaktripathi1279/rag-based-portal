import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.services.embedding_service import embedding_service


logger = logging.getLogger("app.services.retrieval")

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "in", "on", "at", "to", "for", "of", "with", "by", "from", "as", "or",
    "and", "but", "if", "then", "else", "when", "what", "which", "who",
    "whom", "this", "that", "these", "those", "it", "its", "do", "does",
    "did", "have", "has", "had", "can", "could", "will", "would", "should",
    "may", "might", "about", "into", "through", "over", "after", "before",
    "how", "why", "where", "tell", "me", "explain", "describe", "please",
}
_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


@dataclass
class RetrievedChunk:
    chunk_id: int
    document_id: int
    document_name: str
    file_type: str
    page_number: Optional[int]
    chunk_index: int
    chunk_text: str
    similarity: float
    keyword_score: float = 0.0
    rerank_score: Optional[float] = None
    retrieval_method: str = "semantic"


def _tokenize_keywords(text: str) -> List[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS]


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def _keyword_score_bm25_lite(
    query_tokens: List[str],
    doc_tokens: List[str],
    idf: Dict[str, float],
    avg_len: float,
    k1: float = 1.5,
    b: float = 0.75,
) -> float:
    if not query_tokens or not doc_tokens:
        return 0.0
    tf = Counter(doc_tokens)
    dl = len(doc_tokens)
    score = 0.0
    for term in set(query_tokens):
        if term not in tf:
            continue
        freq = tf[term]
        denom = freq + k1 * (1 - b + b * (dl / max(avg_len, 1.0)))
        score += idf.get(term, 1.0) * (freq * (k1 + 1)) / denom
    return score


def _compute_idf(query_tokens: List[str], corpus_tokens: List[List[str]]) -> Dict[str, float]:
    n = max(len(corpus_tokens), 1)
    idf: Dict[str, float] = {}
    for term in set(query_tokens):
        df = sum(1 for doc_t in corpus_tokens if term in doc_t)
        idf[term] = math.log((n - df + 0.5) / (df + 0.5) + 1.0)
    return idf


def _base_chunk_query(
    db: Session,
    user_id: int,
    document_ids: Optional[List[int]] = None,
    file_type: Optional[str] = None,
):
    q = (
        db.query(DocumentChunk, Document)
        .join(Document, DocumentChunk.document_id == Document.id)
        .filter(
            Document.user_id == user_id,
            Document.upload_status == "indexed",
            DocumentChunk.embedding.isnot(None),
        )
    )
    if document_ids:
        q = q.filter(Document.id.in_(document_ids))
    if file_type:
        q = q.filter(Document.file_type == file_type.lower().lstrip("."))
    return q


def semantic_search(
    db: Session,
    user_id: int,
    query_embedding: List[float],
    top_k: int = 15,
    document_ids: Optional[List[int]] = None,
    file_type: Optional[str] = None,
) -> List[RetrievedChunk]:
    """Perform semantic cosine similarity search using pgvector on PostgreSQL (or cosine fallback on SQLite)."""
    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"

    if dialect_name == "postgresql":
        distance_expr = DocumentChunk.embedding.cosine_distance(query_embedding).label(
            "distance"
        )
        rows = (
            _base_chunk_query(db, user_id, document_ids, file_type)
            .add_columns(distance_expr)
            .order_by(distance_expr.asc())
            .limit(top_k)
            .all()
        )
        results: List[RetrievedChunk] = []
        for chunk, doc, distance in rows:
            sim = max(0.0, min(1.0, 1.0 - float(distance)))
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=doc.id,
                    document_name=doc.filename,
                    file_type=doc.file_type,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    chunk_text=chunk.chunk_text,
                    similarity=round(sim, 4),
                    retrieval_method="semantic",
                )
            )
        return results

    # SQLite fallback for local dev/testing (real cosine similarity on 384-d vectors)
    rows = _base_chunk_query(db, user_id, document_ids, file_type).all()
    scored: List[Tuple[float, DocumentChunk, Document]] = []
    for chunk, doc in rows:
        if not chunk.embedding:
            continue
        sim = _cosine_similarity(query_embedding, chunk.embedding)
        scored.append((sim, chunk, doc))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            document_id=doc.id,
            document_name=doc.filename,
            file_type=doc.file_type,
            page_number=chunk.page_number,
            chunk_index=chunk.chunk_index,
            chunk_text=chunk.chunk_text,
            similarity=round(max(0.0, min(1.0, sim)), 4),
            retrieval_method="semantic",
        )
        for sim, chunk, doc in scored[:top_k]
    ]


def _keyword_search_candidates(
    db: Session,
    user_id: int,
    query: str,
    top_k: int = 15,
    document_ids: Optional[List[int]] = None,
    file_type: Optional[str] = None,
) -> List[Tuple[int, float, DocumentChunk, Document]]:
    query_tokens = _tokenize_keywords(query)
    if not query_tokens:
        return []

    rows = _base_chunk_query(db, user_id, document_ids, file_type).all()
    if not rows:
        return []

    corpus_tokens = [_tokenize_keywords(chunk.chunk_text) for chunk, _ in rows]
    avg_len = sum(len(t) for t in corpus_tokens) / max(len(corpus_tokens), 1)
    idf = _compute_idf(query_tokens, corpus_tokens)

    scored = []
    for (chunk, doc), d_tokens in zip(rows, corpus_tokens):
        score = _keyword_score_bm25_lite(query_tokens, d_tokens, idf, avg_len)
        if score > 0.0:
            scored.append((chunk.id, score, chunk, doc))

    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_k]


def _rerank_chunks(query: str, candidates: List[RetrievedChunk]) -> List[RetrievedChunk]:
    """Lightweight cross-signal reranker combining semantic similarity, term coverage, and phrase overlap."""
    query_lower = query.lower().strip()
    query_tokens = set(_tokenize_keywords(query))
    query_words = [w for w in _TOKEN_RE.findall(query_lower) if len(w) > 2]
    bigrams = {
        f"{query_words[i]} {query_words[i + 1]}" for i in range(max(0, len(query_words) - 1))
    }

    for item in candidates:
        text_lower = item.chunk_text.lower()
        text_tokens = set(_tokenize_keywords(text_lower))

        coverage = (
            len(query_tokens & text_tokens) / len(query_tokens) if query_tokens else 0.0
        )
        bigram_bonus = 0.0
        if bigrams:
            matches = sum(1 for bg in bigrams if bg in text_lower)
            bigram_bonus = min(0.15, (matches / len(bigrams)) * 0.15)
        exact_bonus = 0.08 if len(query_lower) >= 8 and query_lower in text_lower else 0.0

        raw_rerank = (
            0.65 * item.similarity
            + 0.25 * coverage
            + 0.10 * min(1.0, item.keyword_score)
            + bigram_bonus
            + exact_bonus
        )
        item.rerank_score = round(min(1.0, raw_rerank), 4)

    candidates.sort(
        key=lambda c: (c.rerank_score if c.rerank_score is not None else c.similarity),
        reverse=True,
    )
    return candidates


def retrieve_relevant_chunks(
    db: Session,
    user_id: int,
    query: str,
    top_k: Optional[int] = None,
    similarity_threshold: Optional[float] = None,
    use_hybrid: Optional[bool] = None,
    document_ids: Optional[List[int]] = None,
    file_type: Optional[str] = None,
    query_embedding: Optional[List[float]] = None,
) -> List[RetrievedChunk]:
    """Retrieve and rerank the most relevant chunks belonging strictly to `user_id`."""
    final_k = top_k or settings.retrieval_top_k
    threshold = (
        settings.similarity_threshold
        if similarity_threshold is None
        else similarity_threshold
    )
    hybrid = settings.hybrid_search_enabled if use_hybrid is None else use_hybrid
    candidate_k = max(settings.retrieval_candidate_k, final_k * 3)

    q_vec = (
        query_embedding
        if query_embedding is not None
        else embedding_service.embed_query(query)
    )

    sem_results = semantic_search(
        db=db,
        user_id=user_id,
        query_embedding=q_vec,
        top_k=candidate_k,
        document_ids=document_ids,
        file_type=file_type,
    )

    if not hybrid:
        filtered = [c for c in sem_results if c.similarity >= threshold]
        if settings.rerank_enabled:
            filtered = _rerank_chunks(query, filtered)
        return filtered[:final_k]

    kw_results = _keyword_search_candidates(
        db=db,
        user_id=user_id,
        query=query,
        top_k=candidate_k,
        document_ids=document_ids,
        file_type=file_type,
    )

    # Combine via Reciprocal Rank Fusion + normalized keyword score
    rrf_k = 60.0
    combined: Dict[int, RetrievedChunk] = {}
    rrf_scores: Dict[int, float] = {}

    for rank, item in enumerate(sem_results, start=1):
        combined[item.chunk_id] = item
        rrf_scores[item.chunk_id] = rrf_scores.get(item.chunk_id, 0.0) + (
            settings.hybrid_vector_weight / (rrf_k + rank)
        )

    max_kw = max((s[1] for s in kw_results), default=1.0) or 1.0
    for rank, (chunk_id, kw_score, chunk, doc) in enumerate(kw_results, start=1):
        norm_kw = kw_score / max_kw
        if chunk_id not in combined:
            sim = (
                _cosine_similarity(q_vec, chunk.embedding) if chunk.embedding else 0.0
            )
            combined[chunk_id] = RetrievedChunk(
                chunk_id=chunk.id,
                document_id=doc.id,
                document_name=doc.filename,
                file_type=doc.file_type,
                page_number=chunk.page_number,
                chunk_index=chunk.chunk_index,
                chunk_text=chunk.chunk_text,
                similarity=round(max(0.0, min(1.0, sim)), 4),
                keyword_score=round(norm_kw, 4),
                retrieval_method="hybrid",
            )
        else:
            combined[chunk_id].keyword_score = round(norm_kw, 4)
            combined[chunk_id].retrieval_method = "hybrid"

        rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + (
            settings.hybrid_keyword_weight / (rrf_k + rank)
        )

    # Apply relevance threshold: accept chunk if vector similarity >= threshold OR strong keyword match
    eligible: List[RetrievedChunk] = []
    for chunk_id, item in combined.items():
        if item.similarity >= threshold or item.keyword_score >= 0.75:
            eligible.append(item)

    if settings.rerank_enabled:
        eligible = _rerank_chunks(query, eligible)
    else:
        eligible.sort(key=lambda c: rrf_scores.get(c.chunk_id, 0.0), reverse=True)

    logger.info(
        "Retrieved chunks",
        extra={
            "user_id": user_id,
            "retrieved_count": len(eligible[:final_k]),
        },
    )
    return eligible[:final_k]
