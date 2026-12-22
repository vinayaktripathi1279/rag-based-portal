FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.cache/huggingface \
    OMP_NUM_THREADS=1 \
    TOKENIZERS_PARALLELISM=false

WORKDIR /app

# Minimal system deps for health checks and psycopg
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Lightweight production deps (ONNX Runtime instead of PyTorch -> fits Render free 512MB RAM)
COPY requirements-prod.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements-prod.txt

# Pre-download ONNX all-MiniLM-L6-v2 weights & tokenizer for instant offline cold starts
RUN python -c "from huggingface_hub import hf_hub_download; import os; p1=hf_hub_download('sentence-transformers/all-MiniLM-L6-v2', 'onnx/model.onnx'); p2=hf_hub_download('sentence-transformers/all-MiniLM-L6-v2', 'tokenizer.json'); print('Cached:', os.path.exists(p1), os.path.exists(p2))"

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
RUN mkdir -p /app/uploads

# Run as non-root user and verify offline ONNX embedding load works
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser
RUN HF_HUB_OFFLINE=1 python -c "from app.services.embedding_service import embedding_service; v=embedding_service.embed_query('smoke test'); assert embedding_service._backend == 'onnx' and len(v) == 384, (embedding_service._backend, len(v)); print('ONNX verified OK:', len(v))"

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:${PORT:-8000}/api/health || exit 1

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
