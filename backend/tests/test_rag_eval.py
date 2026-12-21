import json
from pathlib import Path

from app.services.retrieval_service import retrieve_relevant_chunks
from tests.conftest import register_and_login


def test_rag_retrieval_eval_dataset(client, db_session):
    """Evaluate top-k retrieval hit rate on the small golden dataset."""
    headers, user = register_and_login(client, "eval@example.com")

    docs = {
        "hr_handbook.txt": b"Full-time employees receive 24 paid vacation days each calendar year, accruing monthly.",
        "security_sop.txt": b"Critical severity (SEV-1) security alerts must be acknowledged within 15 minutes under the incident response SLA.",
        "remote_work.txt": b"Approved remote employees may claim up to $1,200 per year for ergonomic home office equipment reimbursement.",
    }
    for name, content in docs.items():
        r = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": (name, content, "text/plain")},
        )
        assert r.status_code == 201

    eval_path = Path(__file__).parent / "eval_dataset.json"
    dataset = json.loads(eval_path.read_text(encoding="utf-8"))

    hits = 0
    for item in dataset:
        results = retrieve_relevant_chunks(
            db=db_session,
            user_id=user["id"],
            query=item["question"],
            top_k=3,
            similarity_threshold=0.2,
        )
        assert results, f"No results returned for: {item['question']}"
        top = results[0]
        if (
            top.document_name == item["expected_document"]
            and item["expected_keyword"].lower() in top.chunk_text.lower()
        ):
            hits += 1

    hit_rate = hits / len(dataset)
    assert hit_rate == 1.0, f"Expected 100% Top-1 hit rate, got {hit_rate:.0%}"
