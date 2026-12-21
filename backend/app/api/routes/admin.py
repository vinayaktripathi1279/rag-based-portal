from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.database.session import get_db
from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.models.user import User


router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/overview", summary="Admin-only system aggregate metrics (no user content exposed)")
def admin_overview(
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    return {
        "total_users": int(db.query(func.count(User.id)).scalar() or 0),
        "total_documents": int(db.query(func.count(Document.id)).scalar() or 0),
        "total_chunks": int(db.query(func.count(DocumentChunk.id)).scalar() or 0),
        "total_chat_sessions": int(db.query(func.count(ChatSession.id)).scalar() or 0),
        "total_chat_messages": int(db.query(func.count(ChatMessage.id)).scalar() or 0),
    }
