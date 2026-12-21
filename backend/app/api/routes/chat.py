import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession
from app.models.user import User
from app.schemas.chat import (
    ChatHistoryResponse,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionListResponse,
    ChatSessionResponse,
)
from app.services.groq_service import GroqServiceError
from app.services.rag_service import run_rag_chat


logger = logging.getLogger("app.routes.chat")
router = APIRouter(prefix="/api/chat", tags=["Chat & RAG"])


@router.post("", response_model=ChatResponse, summary="Ask a question using RAG + Groq")
async def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    try:
        return await run_rag_chat(
            db=db,
            user_id=current_user.id,
            question=payload.question,
            session_id=payload.session_id,
            top_k=payload.top_k,
            similarity_threshold=payload.similarity_threshold,
            use_hybrid=payload.use_hybrid,
            document_ids=payload.document_ids,
            file_type=payload.file_type,
        )
    except LookupError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/sessions", response_model=ChatSessionListResponse, summary="List user's chat sessions")
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatSessionListResponse:
    rows = (
        db.query(
            ChatSession,
            func.count(ChatMessage.id).label("msg_count"),
        )
        .outerjoin(ChatMessage, ChatMessage.session_id == ChatSession.id)
        .filter(ChatSession.user_id == current_user.id)
        .group_by(ChatSession.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    sessions = [
        ChatSessionResponse(
            id=sess.id,
            title=sess.title,
            message_count=int(msg_count or 0),
            created_at=sess.created_at,
            updated_at=sess.updated_at,
        )
        for sess, msg_count in rows
    ]
    return ChatSessionListResponse(sessions=sessions, total=len(sessions))


@router.get("/history", response_model=ChatHistoryResponse, summary="Get message history for a chat session")
def get_history(
    session_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatHistoryResponse:
    if session_id is not None:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
            .first()
        )
    else:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.user_id == current_user.id)
            .order_by(ChatSession.updated_at.desc())
            .first()
        )

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )

    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return ChatHistoryResponse(
        session_id=session.id,
        title=session.title,
        messages=[
            ChatMessageResponse(
                id=m.id,
                session_id=m.session_id,
                role=m.role,
                content=m.content,
                sources=m.sources_json,
                latency_ms=m.latency_ms,
                token_usage=m.token_usage_json,
                created_at=m.created_at,
            )
            for m in messages
        ],
    )


@router.delete("/sessions/{session_id}", summary="Delete a chat session and its messages")
def delete_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )
    db.delete(session)
    db.commit()
    return {"id": session_id, "message": "Chat session deleted."}
