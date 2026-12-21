from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class DocumentChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    chunk_text: str
    page_number: Optional[int] = None
    chunk_index: int
    token_count: int
    created_at: datetime


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    filename: str
    file_type: str
    file_size: int
    upload_status: str
    chunk_count: int = 0
    page_count: int = 0
    error_message: Optional[str] = None
    created_at: datetime


class DocumentListResponse(BaseModel):
    documents: List[DocumentResponse]
    total: int


class DocumentUploadResponse(BaseModel):
    document: DocumentResponse
    duplicate: bool = False
    message: str


class DocumentDeleteResponse(BaseModel):
    id: int
    message: str
