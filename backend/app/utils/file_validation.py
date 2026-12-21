import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings


ALLOWED_MIME_TYPES = {
    ".pdf": {"application/pdf", "application/x-pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",  # Some browsers/clients send generic binary MIME for docx
        "application/zip",
    },
    ".txt": {
        "text/plain",
        "text/markdown",
        "application/octet-stream",
    },
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_display_filename(filename: str) -> str:
    """Strip directory components and unsafe chars for display purposes."""
    base = os.path.basename(filename.replace("\\", "/")).strip()
    if not base or base in {".", ".."}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )
    # Remove null bytes and control chars
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base)
    return base[:255]


def generate_safe_stored_filename(extension: str) -> str:
    """Generate a collision-free server-side filename preventing path traversal."""
    ext = extension.lower()
    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'.",
        )
    return f"{uuid.uuid4().hex}{ext}"


def resolve_safe_upload_path(stored_filename: str) -> Path:
    """Resolve stored file path strictly inside upload_dir (guards path traversal)."""
    upload_root = Path(settings.upload_dir).resolve()
    upload_root.mkdir(parents=True, exist_ok=True)
    target = (upload_root / Path(stored_filename).name).resolve()
    if upload_root not in target.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path.",
        )
    return target


def validate_magic_bytes(extension: str, content: bytes) -> None:
    """Perform basic magic-byte validation to reject spoofed file extensions."""
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if extension == ".pdf" and not content[:1024].lstrip().startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match PDF format.",
        )
    if extension == ".docx" and not content[:4] == b"PK\x03\x04":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match DOCX (OOXML ZIP) format.",
        )
    if extension == ".txt":
        if b"\x00" in content[:4096]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Text file appears to contain binary data.",
            )


async def validate_and_read_upload(file: UploadFile) -> Tuple[str, str, bytes, str]:
    """Validate uploaded file extension, MIME type, size, and magic bytes.

    Returns: (display_filename, extension, raw_bytes, sha256_hex)
    """
    if not file or not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file provided.",
        )

    display_name = sanitize_display_filename(file.filename)
    ext = Path(display_name).suffix.lower()

    if ext not in settings.allowed_extensions:
        allowed = ", ".join(settings.allowed_extensions)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext or 'unknown'}'. Allowed: {allowed}.",
        )

    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type and content_type not in ALLOWED_MIME_TYPES.get(ext, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid MIME type '{content_type}' for {ext} file.",
        )

    # Read up to limit + 1 to enforce size without buffering unbounded payloads
    max_bytes = settings.max_upload_size_bytes
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    validate_magic_bytes(ext, content)
    content_hash = hashlib.sha256(content).hexdigest()
    return display_name, ext, content, content_hash
