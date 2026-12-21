from typing import List

from pydantic import BaseModel

from app.schemas.chat import ChatSessionResponse
from app.schemas.document import DocumentResponse


class DashboardStatsResponse(BaseModel):
    total_documents: int
    indexed_documents: int
    total_chunks: int
    total_sessions: int
    total_messages: int
    recent_documents: List[DocumentResponse]
    recent_sessions: List[ChatSessionResponse]
