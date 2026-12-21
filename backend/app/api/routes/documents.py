import logging
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.models.user import User
from app.schemas.document import (
    DocumentChunkResponse,
    DocumentDeleteResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.services.document_processor import DocumentProcessingError, extract_and_chunk
from app.services.embedding_service import embedding_service
from app.utils.file_validation import (
    generate_safe_stored_filename,
    resolve_safe_upload_path,
    validate_and_read_upload,
)


logger = logging.getLogger("app.routes.documents")
router = APIRouter(prefix="/api/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index a PDF, DOCX, or TXT document",
)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    display_name, ext, content, content_hash = await validate_and_read_upload(file)
    file_type = ext.lstrip(".")

    # Prevent duplicate processing for the same user + identical content
    existing = (
        db.query(Document)
        .filter(
            Document.user_id == current_user.id,
            Document.content_hash == content_hash,
            Document.upload_status == "indexed",
        )
        .first()
    )
    if existing:
        logger.info(
            "Duplicate document upload skipped",
            extra={"user_id": current_user.id, "document_id": existing.id},
        )
        return DocumentUploadResponse(
            document=DocumentResponse.model_validate(existing),
            duplicate=True,
            message=f"This document matches already-indexed file '{existing.filename}'.",
        )

    # Save file securely on disk with UUID name
    stored_filename = generate_safe_stored_filename(ext)
    saved_path = resolve_safe_upload_path(stored_filename)
    saved_path.write_bytes(content)

    doc = Document(
        user_id=current_user.id,
        filename=display_name,
        stored_filename=stored_filename,
        file_type=file_type,
        file_size=len(content),
        content_hash=content_hash,
        upload_status="processing",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Run extraction -> cleaning -> chunking -> embedding -> vector storage
    try:
        chunks, page_count = extract_and_chunk(content, file_type)
        chunk_texts = [c.chunk_text for c in chunks]
        vectors = embedding_service.embed_texts(chunk_texts)

        db_chunks = [
            DocumentChunk(
                document_id=doc.id,
                chunk_text=c.chunk_text,
                embedding=vec,
                page_number=c.page_number,
                chunk_index=c.chunk_index,
                token_count=c.token_count,
            )
            for c, vec in zip(chunks, vectors)
        ]
        db.add_all(db_chunks)
        doc.upload_status = "indexed"
        doc.chunk_count = len(db_chunks)
        doc.page_count = page_count
        doc.error_message = None
        db.commit()
        db.refresh(doc)

        logger.info(
            "Document processed and indexed",
            extra={
                "user_id": current_user.id,
                "document_id": doc.id,
                "chunk_count": doc.chunk_count,
            },
        )
        return DocumentUploadResponse(
            document=DocumentResponse.model_validate(doc),
            duplicate=False,
            message=f"Document indexed successfully ({doc.chunk_count} chunks across {doc.page_count} page(s)).",
        )

    except DocumentProcessingError as exc:
        doc.upload_status = "failed"
        doc.error_message = str(exc)
        db.commit()
        db.refresh(doc)
        logger.warning(
            "Document processing failed",
            extra={
                "user_id": current_user.id,
                "document_id": doc.id,
                "error_type": "DocumentProcessingError",
            },
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except Exception as exc:
        doc.upload_status = "failed"
        doc.error_message = "Unexpected error during document indexing."
        db.commit()
        logger.exception(
            "Unexpected error indexing document",
            extra={
                "user_id": current_user.id,
                "document_id": doc.id,
                "error_type": type(exc).__name__,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process and index document.",
        )


@router.get("", response_model=DocumentListResponse, summary="List user's uploaded documents")
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    docs = (
        db.query(Document)
        .filter(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .all()
    )
    return DocumentListResponse(
        documents=[DocumentResponse.model_validate(d) for d in docs],
        total=len(docs),
    )


@router.get("/{document_id}", response_model=DocumentResponse, summary="Get document metadata")
def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    return DocumentResponse.model_validate(doc)


@router.get(
    "/{document_id}/chunks",
    response_model=List[DocumentChunkResponse],
    summary="List indexed chunks for a document",
)
def list_document_chunks(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[DocumentChunkResponse]:
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    return [DocumentChunkResponse.model_validate(c) for c in chunks]


@router.delete(
    "/{document_id}",
    response_model=DocumentDeleteResponse,
    summary="Delete a document and its indexed vectors",
)
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentDeleteResponse:
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    # Remove stored file if present
    try:
        file_path = resolve_safe_upload_path(doc.stored_filename)
        if file_path.exists():
            file_path.unlink()
    except Exception as exc:
        logger.warning(
            "Failed to remove stored file on delete: %s", type(exc).__name__
        )

    db.delete(doc)
    db.commit()
    logger.info(
        "Document deleted",
        extra={"user_id": current_user.id, "document_id": document_id},
    )
    return DocumentDeleteResponse(id=document_id, message="Document deleted successfully.")
