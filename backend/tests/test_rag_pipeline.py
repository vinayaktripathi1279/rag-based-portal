from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.services.document_processor import chunk_pages, extract_pages_from_bytes
from app.services.embedding_service import embedding_service
from app.services.retrieval_service import retrieve_relevant_chunks
from tests.conftest import build_minimal_pdf, register_and_login


def test_pdf_extraction_and_chunk_overlap():
    long_sentence = (
        "Enterprise retrieval augmented generation combines semantic vector search with "
        "lexical matching to ground large language model outputs in verified documents. "
    )
    pdf_bytes = build_minimal_pdf("Short PDF page text for extraction verification.")
    pages = extract_pages_from_bytes(pdf_bytes, "pdf")
    assert len(pages) == 1
    assert pages[0].page_number == 1
    assert "extraction verification" in pages[0].text.lower()

    # Verify chunking produces multiple overlapping chunks on longer input
    long_text = long_sentence * 60
    txt_pages = extract_pages_from_bytes(long_text.encode("utf-8"), "txt")
    chunks = chunk_pages(txt_pages, chunk_size_tokens=200, chunk_overlap_tokens=40)
    assert len(chunks) >= 3
    assert all(c.page_number == 1 for c in chunks)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_embedding_dimension_and_similarity():
    vecs = embedding_service.embed_texts(
        [
            "Paid parental leave policy grants 16 weeks off.",
            "Employees receive 16 weeks of maternity and paternity leave.",
            "Quarterly server maintenance occurs every Sunday at 2 AM.",
        ]
    )
    assert len(vecs) == 3
    assert all(len(v) == 384 for v in vecs)

    # Related policy sentences must have higher dot product (cosine similarity) than unrelated
    sim_related = sum(a * b for a, b in zip(vecs[0], vecs[1]))
    sim_unrelated = sum(a * b for a, b in zip(vecs[0], vecs[2]))
    assert sim_related > sim_unrelated


def test_hybrid_retrieval_and_ownership_filtering(client, db_session):
    alice_headers, alice = register_and_login(client, "ret_alice@example.com")
    bob_headers, bob = register_and_login(client, "ret_bob@example.com")

    alice_text = b"Remote work stipend provides $1,200 annually for ergonomic desks and monitors."
    bob_text = b"Bob private roadmap lists Project Zephyr codename and launch date."

    r1 = client.post(
        "/api/documents/upload",
        headers=alice_headers,
        files={"file": ("policy.txt", alice_text, "text/plain")},
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/documents/upload",
        headers=bob_headers,
        files={"file": ("zephyr.txt", bob_text, "text/plain")},
    )
    assert r2.status_code == 201

    # Alice retrieves her stipend chunk, never Bob's chunk
    alice_hits = retrieve_relevant_chunks(
        db=db_session,
        user_id=alice["id"],
        query="What is the home office stipend amount?",
        top_k=5,
        similarity_threshold=0.2,
    )
    assert len(alice_hits) >= 1
    assert alice_hits[0].document_name == "policy.txt"
    assert all("zephyr" not in h.chunk_text.lower() for h in alice_hits)

    # Asking Alice's index about Bob's secret must NOT return Bob's doc
    cross_hits = retrieve_relevant_chunks(
        db=db_session,
        user_id=alice["id"],
        query="Project Zephyr codename",
        top_k=5,
        similarity_threshold=0.2,
    )
    assert all(h.document_name != "zephyr.txt" for h in cross_hits)

    # Verify embeddings were actually stored with 384 dims
    stored_doc = db_session.query(Document).filter(Document.user_id == alice["id"]).first()
    stored_chunk = db_session.query(DocumentChunk).filter(DocumentChunk.document_id == stored_doc.id).first()
    assert stored_chunk.embedding is not None
    assert len(stored_chunk.embedding) == 384
