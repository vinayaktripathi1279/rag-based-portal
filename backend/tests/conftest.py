import io
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Configure isolated test environment BEFORE importing app modules
_TEST_TMP = Path(tempfile.mkdtemp(prefix="rag_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TEST_TMP / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(_TEST_TMP / "uploads")
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-32chars"
os.environ["GROQ_API_KEY"] = "gsk_test_dummy_key_for_unit_tests"
os.environ["PRELOAD_EMBEDDING_MODEL"] = "false"

from app.core.security import hash_password  # noqa: E402
from app.database.session import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services import groq_service as groq_module  # noqa: E402
from app.services.groq_service import LLMGenerationResult  # noqa: E402


engine = create_engine(
    os.environ["DATABASE_URL"], connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def mock_groq(monkeypatch):
    mock_fn = AsyncMock(
        return_value=LLMGenerationResult(
            content=(
                "Based on the uploaded document, remote employees receive an annual "
                "home office stipend of $1,200 [company_policy.txt, p. 1]."
            ),
            model="openai/gpt-oss-120b",
            latency_ms=142.5,
            token_usage={"prompt_tokens": 180, "completion_tokens": 32, "total_tokens": 212},
        )
    )
    monkeypatch.setattr(
        groq_module.groq_service, "generate_chat_completion", mock_fn
    )
    return mock_fn


def register_and_login(client: TestClient, email: str, password: str = "StrongPass123!", full_name: str = "Test User"):
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, resp.json()["user"]


def make_admin_user(db_session, email: str = "admin@example.com", password: str = "AdminPass123!"):
    user = User(
        email=email,
        full_name="Admin User",
        hashed_password=hash_password(password),
        role="admin",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def build_minimal_pdf(text: str) -> bytes:
    """Create a valid single-page PDF with selectable text without extra dependencies."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1")
        + stream
        + b"\nendstream endobj\n",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(out.tell())
        out.write(obj)
    xref_pos = out.tell()
    out.write(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    out.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.write(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return out.getvalue()


def build_docx_bytes(paragraphs: list[str]) -> bytes:
    doc = DocxDocument()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
