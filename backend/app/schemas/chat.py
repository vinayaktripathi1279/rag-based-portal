from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SourceCitation(BaseModel):
    chunk_id: int
    document_id: int
    document_name: str
    page_number: Optional[int] = None
    chunk_index: int
    similarity: float
    rerank_score: Optional[float] = None
    excerpt: str
    retrieval_method: str = "hybrid"


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    session_id: Optional[int] = None
    top_k: Optional[int] = Field(default=None, ge=1, le=20)
    similarity_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    use_hybrid: Optional[bool] = None
    document_ids: Optional[List[int]] = None
    file_type: Optional[str] = Field(default=None, pattern=r"^(pdf|docx|txt)$")


class ChatResponse(BaseModel):
    answer: str
    session_id: int
    session_title: str
    sources: List[SourceCitation]
    document_name: Optional[str] = None
    page_number: Optional[int] = None
    retrieved_chunks: List[SourceCitation]
    grounded: bool = True
    no_answer: bool = False
    model: str
    latency_ms: float
    token_usage: Optional[Dict[str, Any]] = None


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    role: str
    content: str
    sources: Optional[List[Dict[str, Any]]] = None
    latency_ms: Optional[float] = None
    token_usage: Optional[Dict[str, Any]] = None
    created_at: datetime


class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ChatSessionListResponse(BaseModel):
    sessions: List[ChatSessionResponse]
    total: int


class ChatHistoryResponse(BaseModel):
    session_id: int
    title: str
    messages: List[ChatMessageResponse]
