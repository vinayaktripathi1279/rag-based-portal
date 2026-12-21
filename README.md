# Enterprise RAG Knowledge Assistant

A production-ready, full-stack **Retrieval-Augmented Generation (RAG)** portal built with **FastAPI**, **PostgreSQL + pgvector**, **Sentence Transformers (`all-MiniLM-L6-v2`)**, **Groq LPU API**, and **React + Vite + Tailwind CSS**.

---

## Architecture

```mermaid
flowchart LR
    U[User / Browser] -->|HTTPS + JWT| FE[React + Vite Frontend\nVercel]
    FE -->|REST API| API[FastAPI Backend\nRender / Docker]
    API --> AUTH[JWT + bcrypt + RBAC]
    API --> ING[Document Processor\nPyPDF / python-docx / TXT]
    ING --> EMB[SentenceTransformers\nall-MiniLM-L6-v2 (384-d)]
    EMB --> PG[(PostgreSQL + pgvector\nHNSW Cosine Index)]
    API --> RET[Hybrid Retriever\nVector + BM25-lite + Reranker]
    RET --> PG
    API --> MEM[Session Memory\n& Injection Defense]
    MEM --> GROQ[Groq Async API\nopenai/gpt-oss-120b]
    GROQ --> API
```

### Complete RAG Pipeline (Step by Step)
1. **Document Ingestion (`POST /api/documents/upload`)**
   - Validates extension (`.pdf`, `.docx`, `.txt`), MIME type, magic bytes, and size limit (`MAX_UPLOAD_SIZE_MB`, default 20 MB).
   - Generates collision-free UUID server-side filenames to block path traversal.
   - Deduplicates per user via SHA-256 content hash.
   - Extracts text preserving page numbers using `PyPDF` and `python-docx` (including tables).
   - Cleans hyphenated line breaks, control chars, and whitespace.
   - Splits into overlapping ~600-token chunks with ~100-token overlap via `RecursiveCharacterTextSplitter`.
   - Generates normalized **384-dimensional** embeddings in batches using `all-MiniLM-L6-v2` and stores them in PostgreSQL `vector(384)` (`pgvector`).

2. **Query & Hybrid Retrieval (`POST /api/chat`)**
   - Authenticates user via JWT and enforces strict `user_id` ownership isolation across documents and chat sessions.
   - Embeds the user's question with the exact same `all-MiniLM-L6-v2` model.
   - Runs **pgvector cosine distance search** (`<=>`) combined with **BM25-lite keyword scoring** via **Reciprocal Rank Fusion (RRF)**.
   - Applies metadata filters (`file_type`, `document_ids`), similarity threshold, and a lightweight relevance **reranker** (semantic score + term coverage + bigram/phrase overlap).
   - If no relevant chunks clear the threshold, returns an explicit no-answer message without calling the LLM.

3. **Prompt Safety, Memory & Groq Generation**
   - Loads compact, user-isolated session history capped by message count & character budget.
   - Wraps retrieved passages inside `<document_context>...</document_context>` delimiters and sanitizes prompt-injection phrases (`ignore previous instructions`, tag escapes, etc.).
   - Calls `groq.AsyncGroq` with timeout, exponential backoff retries, rate-limit (429) handling, latency tracking, and token usage logging.
   - Persists both user and assistant messages with structured citations (`document_name`, `page_number`, `excerpt`, `similarity`, `rerank_score`).

---

## Project Structure

```
rag-based-portal/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # health, auth, documents, chat, dashboard, admin
│   │   ├── core/             # config, security (bcrypt/JWT), structured JSON logging, middleware
│   │   ├── database/         # SQLAlchemy session, EmbeddingVector TypeDecorator
│   │   ├── models/           # users, documents, document_chunks, chat_sessions, chat_messages
│   │   ├── schemas/          # Pydantic request/response models
│   │   ├── services/         # document_processor, embedding, retrieval, groq, rag
│   │   ├── utils/            # file validation, MIME/magic bytes, path traversal guards
│   │   └── main.py           # FastAPI entry point & Swagger docs
│   ├── alembic/              # Database migrations (enables pgvector + HNSW index)
│   ├── tests/                # pytest unit/integration/eval suite + manual Groq script
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-prod.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/       # Sidebar, Header, FileDropzone, CitationCard, StatCard, etc.
│   │   ├── context/          # AuthContext, ToastContext
│   │   ├── layouts/          # AppLayout
│   │   ├── pages/            # Login, Register, Dashboard, Chat, Documents, History, Settings
│   │   ├── services/         # Axios API layer (auth, documents, chat, dashboard)
│   │   └── utils/            # Formatters
│   ├── Dockerfile
│   ├── vercel.json
│   └── .env.example
├── docker-compose.yml
├── render.yaml
└── README.md
```

---

## Database Schema

| Table | Purpose | Key Columns & Indexes |
|-------|---------|-----------------------|
| `users` | Accounts & RBAC | `id`, `email` (unique), `full_name`, `hashed_password`, `role`, `created_at` |
| `documents` | Uploaded files & status | `id`, `user_id` (FK), `filename`, `stored_filename` (unique), `file_type`, `file_size`, `content_hash`, `upload_status`, `chunk_count`, `page_count` |
| `document_chunks` | Indexed chunks & vectors | `id`, `document_id` (FK), `chunk_text`, `embedding` (`vector(384)` + HNSW index), `page_number`, `chunk_index`, `token_count` |
| `chat_sessions` | User conversations | `id`, `user_id` (FK), `title`, `created_at`, `updated_at` |
| `chat_messages` | Q&A turns & telemetry | `id`, `session_id` (FK), `role`, `content`, `sources_json`, `latency_ms`, `token_usage_json` |

---

## Key API Endpoints

Interactive Swagger docs: `http://localhost:8000/docs`

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/health` | Public | Health check (DB, pgvector, Groq key, embedding model) |
| `POST` | `/api/auth/register` | Public | Create user account (bcrypt + JWT) |
| `POST` | `/api/auth/login` | Public | Sign in and receive JWT |
| `GET` | `/api/auth/me` | JWT | Current user profile |
| `PATCH` | `/api/auth/me` | JWT | Update profile display name |
| `POST` | `/api/auth/change-password` | JWT | Change password |
| `POST` | `/api/documents/upload` | JWT | Upload, extract, chunk, embed & store PDF/DOCX/TXT |
| `GET` | `/api/documents` | JWT | List current user's documents |
| `GET` | `/api/documents/{id}` | JWT | Get document metadata |
| `GET` | `/api/documents/{id}/chunks` | JWT | Inspect indexed chunks for a document |
| `DELETE` | `/api/documents/{id}` | JWT | Delete document & cascade vectors |
| `POST` | `/api/chat` | JWT | Ask a RAG question (supports `session_id`, `top_k`, `use_hybrid`, `file_type`) |
| `GET` | `/api/chat/sessions` | JWT | List user's chat sessions |
| `GET` | `/api/chat/history?session_id={id}` | JWT | Get persisted conversation history |
| `DELETE` | `/api/chat/sessions/{id}` | JWT | Delete a chat session |
| `GET` | `/api/dashboard/stats` | JWT | Real PostgreSQL-backed dashboard statistics |
| `GET` | `/api/admin/overview` | Admin JWT | RBAC-protected aggregate metrics |

---

## Quick Start (Local Development)

### Option A: Docker Compose (Recommended — includes PostgreSQL + pgvector)
```bash
cp backend/.env.example backend/.env
# Add your GROQ_API_KEY and a strong SECRET_KEY in backend/.env
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/docs`

### Option B: Manual Local Setup

**1. Backend**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your DATABASE_URL, SECRET_KEY, and GROQ_API_KEY
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
*(Tip: For quick local dev without PostgreSQL, you can set `DATABASE_URL=sqlite:///./local_dev.db` in `backend/.env`.)*

**2. Frontend**
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Running Tests

```bash
cd backend
pytest -v
```
To test live Groq API connectivity using `GROQ_API_KEY` from `backend/.env`:
```bash
cd backend
python tests/manual_groq_test.py
```

---

## Deployment Guide

### 1. Managed PostgreSQL with `pgvector`
Provision a PostgreSQL database with `pgvector` enabled (recommended free tiers):
- **Neon** (neon.tech) — built-in `pgvector` support; copy the pooled/direct connection string.
- **Supabase** (supabase.com) — enable the `vector` extension under Database -> Extensions.

### 2. Backend on Render
1. Go to **Render Dashboard -> New -> Blueprint** (or **New Web Service**).
2. Connect this GitHub repository (`render.yaml` is pre-configured).
3. Set environment variables:
   - `DATABASE_URL`: `postgresql+psycopg://...` (your Neon/Supabase connection string)
   - `GROQ_API_KEY`: your Groq API key
   - `GROQ_MODEL`: `openai/gpt-oss-120b`
   - `CORS_ORIGINS`: your Vercel frontend URL (e.g. `https://rag-based-portal.vercel.app`)
4. Render automatically builds `backend/Dockerfile`, runs `alembic upgrade head`, and starts FastAPI.

### 3. Frontend on Vercel
1. Go to **Vercel -> Add New Project** and import this repository.
2. Set **Root Directory** to `frontend` (Framework Preset: **Vite**).
3. Add Environment Variable:
   - `VITE_API_BASE_URL`: your Render backend URL (e.g. `https://enterprise-rag-backend.onrender.com`)
4. Click **Deploy**. `frontend/vercel.json` handles React Router SPA rewrites automatically.

---

## Example API Usage

```bash
# 1. Register
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"dev@company.com","password":"StrongPassword123!","full_name":"Dev User"}'

# 2. Upload document
curl -X POST http://localhost:8000/api/documents/upload \
  -H "Authorization: Bearer <TOKEN>" \
  -F "file=@policy.pdf"

# 3. Ask a grounded question
curl -X POST http://localhost:8000/api/chat \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the annual remote work stipend?"}'
```

---

## Security Notes
- Never commit `.env` files or API keys.
- Rotate any API keys or tokens that are accidentally pasted into chats or logs.
- Passwords are hashed with `bcrypt` (cost factor 12); sessions use signed JWTs.
- All document/chat queries enforce `user_id == current_user.id` ownership scoping.
- Document chunks are isolated inside `<document_context>` delimiters with prompt-injection sanitization.
- Structured JSON logs automatically redact `gsk_*`, `github_pat_*`, and `Bearer` tokens.
