"""Manual integration test script using a REAL Groq API key from backend/.env.

Run from backend/:
    python tests/manual_groq_test.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.services.groq_service import groq_service


async def main() -> None:
    if not groq_service.is_configured():
        print("ERROR: GROQ_API_KEY is not set in backend/.env")
        sys.exit(1)

    print(f"Testing Groq API with model: {settings.groq_model}")
    result = await groq_service.generate_chat_completion(
        messages=[
            {
                "role": "system",
                "content": "Answer concisely using only the provided context and cite [doc.txt, p. 1].",
            },
            {
                "role": "user",
                "content": (
                    "<document_context>\n"
                    "[Source 1] doc.txt | p. 1\n"
                    "The Enterprise RAG Assistant uses all-MiniLM-L6-v2 (384 dimensions) and pgvector.\n"
                    "</document_context>\n\n"
                    "Which embedding model and vector dimension does the assistant use?"
                ),
            },
        ]
    )
    print("\n--- Groq Response ---")
    print(result.content)
    print(f"\nLatency: {result.latency_ms} ms")
    print(f"Token Usage: {result.token_usage}")


if __name__ == "__main__":
    asyncio.run(main())
