import io
import logging
import re
from dataclasses import dataclass
from typing import List, Tuple

from docx import Document as DocxDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import settings


logger = logging.getLogger("app.services.document_processor")


class DocumentProcessingError(Exception):
    """Raised when a document cannot be extracted or contains no usable text."""


@dataclass
class PageText:
    page_number: int
    text: str


@dataclass
class ChunkPayload:
    chunk_text: str
    page_number: int
    chunk_index: int
    token_count: int


def estimate_tokens(text: str) -> int:
    """Fast, model-agnostic token estimate (~1.3 tokens per word / ~4 chars)."""
    words = len(text.split())
    by_chars = max(1, len(text) // 4) if text.strip() else 0
    return max(int(words * 1.3), by_chars)


def clean_text(text: str) -> str:
    """Normalize extracted text while preserving paragraph boundaries."""
    if not text:
        return ""
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    # Fix hyphenated line breaks common in PDFs
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    # Collapse excessive horizontal whitespace
    text = re.sub(r"[ \t\f\v]+", " ", text)
    # Collapse 3+ newlines into two
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Trim spaces around newlines
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


def extract_pages_from_bytes(content: bytes, file_type: str) -> List[PageText]:
    """Extract text and page numbers from PDF, DOCX, or TXT bytes."""
    ext = file_type.lower().lstrip(".")

    if ext == "pdf":
        return _extract_pdf(content)
    if ext == "docx":
        return _extract_docx(content)
    if ext == "txt":
        return _extract_txt(content)

    raise DocumentProcessingError(f"Unsupported file type: {ext}")


def _extract_pdf(content: bytes) -> List[PageText]:
    try:
        reader = PdfReader(io.BytesIO(content))
    except (PdfReadError, Exception) as exc:
        raise DocumentProcessingError(
            "Unable to read PDF file. It may be corrupted or encrypted."
        ) from exc

    if getattr(reader, "is_encrypted", False):
        try:
            decrypted = reader.decrypt("")
            if not decrypted:
                raise DocumentProcessingError("Encrypted PDFs are not supported.")
        except DocumentProcessingError:
            raise
        except Exception as exc:
            raise DocumentProcessingError("Encrypted PDFs are not supported.") from exc

    pages: List[PageText] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            raw = page.extract_text() or ""
        except Exception as exc:
            logger.warning("Failed to extract text from PDF page %s: %s", idx, exc)
            raw = ""
        cleaned = clean_text(raw)
        if cleaned:
            pages.append(PageText(page_number=idx, text=cleaned))

    if not pages:
        raise DocumentProcessingError(
            "No extractable text found in PDF. Scanned image-only PDFs are not supported."
        )
    return pages


def _extract_docx(content: bytes) -> List[PageText]:
    try:
        doc = DocxDocument(io.BytesIO(content))
    except Exception as exc:
        raise DocumentProcessingError(
            "Unable to read DOCX file. It may be corrupted."
        ) from exc

    blocks: List[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            blocks.append(text)

    # Also capture table contents so enterprise policies/specs stored in tables are indexed
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            row_text = " | ".join(c for c in cells if c)
            if row_text:
                blocks.append(row_text)

    combined = clean_text("\n\n".join(blocks))
    if not combined:
        raise DocumentProcessingError("DOCX document contains no extractable text.")

    # Check explicit manual page breaks if present; default to page 1
    pages: List[PageText] = []
    current_page = 1
    page_buf: List[str] = []
    for para in doc.paragraphs:
        has_break = any(
            'w:type="page"' in (run._r.xml or "") for run in para.runs
        )
        if has_break and page_buf:
            page_text = clean_text("\n\n".join(page_buf))
            if page_text:
                pages.append(PageText(page_number=current_page, text=page_text))
            current_page += 1
            page_buf = []
        txt = para.text.strip()
        if txt:
            page_buf.append(txt)

    if len(pages) == 0:
        return [PageText(page_number=1, text=combined)]

    if page_buf:
        tail = clean_text("\n\n".join(page_buf))
        if tail:
            pages.append(PageText(page_number=current_page, text=tail))
    return pages


def _extract_txt(content: bytes) -> List[PageText]:
    decoded = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded is None:
        raise DocumentProcessingError("Unable to decode text file.")

    cleaned = clean_text(decoded)
    if not cleaned:
        raise DocumentProcessingError("Text file is empty or contains only whitespace.")

    return [PageText(page_number=1, text=cleaned)]


def chunk_pages(
    pages: List[PageText],
    chunk_size_tokens: int | None = None,
    chunk_overlap_tokens: int | None = None,
) -> List[ChunkPayload]:
    """Split extracted pages into overlapping ~500-800 token chunks preserving page numbers."""
    target_tokens = chunk_size_tokens or settings.chunk_size_tokens
    overlap_tokens = chunk_overlap_tokens or settings.chunk_overlap_tokens

    # Approximate ~4 chars per token for RecursiveCharacterTextSplitter
    chunk_chars = max(200, target_tokens * 4)
    overlap_chars = min(chunk_chars // 2, max(0, overlap_tokens * 4))

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_chars,
        chunk_overlap=overlap_chars,
        length_function=len,
        separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""],
    )

    chunks: List[ChunkPayload] = []
    chunk_index = 0

    for page in pages:
        if not page.text.strip():
            continue
        pieces = splitter.split_text(page.text)
        for piece in pieces:
            cleaned = piece.strip()
            if not cleaned:
                continue
            chunks.append(
                ChunkPayload(
                    chunk_text=cleaned,
                    page_number=page.page_number,
                    chunk_index=chunk_index,
                    token_count=estimate_tokens(cleaned),
                )
            )
            chunk_index += 1

    if not chunks:
        raise DocumentProcessingError("No text chunks could be generated from document.")
    return chunks


def extract_and_chunk(content: bytes, file_type: str) -> Tuple[List[ChunkPayload], int]:
    """Full extraction + cleaning + chunking pipeline returning (chunks, page_count)."""
    pages = extract_pages_from_bytes(content, file_type)
    chunks = chunk_pages(pages)
    page_count = max(p.page_number for p in pages)
    return chunks, page_count
