from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.models.user import User
from app.schemas.chat import ChatSessionResponse
from app.schemas.dashboard import DashboardStatsResponse
from app.schemas.document import DocumentResponse


router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse, summary="Get real dashboard metrics for current user")
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    total_documents = (
        db.query(func.count(Document.id))
        .filter(Document.user_id == current_user.id)
        .scalar()
        or 0
    )
    indexed_documents = (
        db.query(func.count(Document.id))
        .filter(
            Document.user_id == current_user.id,
            Document.upload_status == "indexed",
        )
        .scalar()
        or 0
    )
    total_chunks = (
        db.query(func.count(DocumentChunk.id))
        .join(Document, DocumentChunk.document_id == Document.id)
        .filter(Document.user_id == current_user.id)
        .scalar()
        or 0
    )
    total_sessions = (
        db.query(func.count(ChatSession.id))
        .filter(ChatSession.user_id == current_user.id)
        .scalar()
        or 0
    )
    total_messages = (
        db.query(func.count(ChatMessage.id))
        .join(ChatSession, ChatMessage.session_id == ChatSession.id)
        .filter(ChatSession.user_id == current_user.id)
        .scalar()
        or 0
    )

    recent_docs = (
        db.query(Document)
        .filter(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .limit(5)
        .all()
    )
    recent_session_rows = (
        db.query(ChatSession, func.count(ChatMessage.id).label("msg_count"))
        .outerjoin(ChatMessage, ChatMessage.session_id == ChatSession.id)
        .filter(ChatSession.user_id == current_user.id)
        .group_by(ChatSession.id)
        .order_by(ChatSession.updated_at.desc())
        .limit(5)
        .all()
    )

    return DashboardStatsResponse(
        total_documents=int(total_documents),
        indexed_documents=int(indexed_documents),
        total_chunks=int(total_chunks),
        total_sessions=int(total_sessions),
        total_messages=int(total_messages),
        recent_documents=[DocumentResponse.model_validate(d) for d in recent_docs],
        recent_sessions=[
            ChatSessionResponse(
                id=sess.id,
                title=sess.title,
                message_count=int(msg_count or 0),
                created_at=sess.created_at,
                updated_at=sess.updated_at,
            )
            for sess, msg_count in recent_session_rows
        ],
    )
