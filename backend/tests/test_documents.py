from tests.conftest import build_docx_bytes, build_minimal_pdf, register_and_login


def test_document_upload_list_get_delete_pdf(client):
    headers, _ = register_and_login(client, "docuser@example.com")
    pdf_bytes = build_minimal_pdf("Enterprise security policy requires MFA for all cloud logins.")

    upload = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("security_policy.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload.status_code == 201, upload.text
    payload = upload.json()
    assert payload["duplicate"] is False
    doc = payload["document"]
    assert doc["filename"] == "security_policy.pdf"
    assert doc["file_type"] == "pdf"
    assert doc["upload_status"] == "indexed"
    assert doc["chunk_count"] >= 1
    doc_id = doc["id"]

    # Duplicate upload detected and skipped
    dup = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("security_policy_copy.pdf", pdf_bytes, "application/pdf")},
    )
    assert dup.status_code == 201
    assert dup.json()["duplicate"] is True
    assert dup.json()["document"]["id"] == doc_id

    # List documents
    listing = client.get("/api/documents", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    # Get single document & chunks
    detail = client.get(f"/api/documents/{doc_id}", headers=headers)
    assert detail.status_code == 200
    chunks = client.get(f"/api/documents/{doc_id}/chunks", headers=headers)
    assert chunks.status_code == 200
    assert chunks.json()[0]["page_number"] == 1

    # Delete document
    deleted = client.delete(f"/api/documents/{doc_id}", headers=headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/documents/{doc_id}", headers=headers).status_code == 404


def test_docx_and_txt_upload(client):
    headers, _ = register_and_login(client, "multi@example.com")

    docx_bytes = build_docx_bytes(
        ["Project Atlas launch target is Q3 2026.", "Lead architect is Priya Sharma."]
    )
    r_docx = client.post(
        "/api/documents/upload",
        headers=headers,
        files={
            "file": (
                "atlas.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert r_docx.status_code == 201, r_docx.text
    assert r_docx.json()["document"]["file_type"] == "docx"

    r_txt = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("notes.txt", b"Annual leave allowance is 24 paid days.", "text/plain")},
    )
    assert r_txt.status_code == 201, r_txt.text
    assert r_txt.json()["document"]["file_type"] == "txt"


def test_unsupported_and_spoofed_file_rejected(client):
    headers, _ = register_and_login(client, "sec@example.com")

    # Unsupported extension
    bad_ext = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Spoofed PDF magic bytes
    fake_pdf = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("fake.pdf", b"not really a pdf", "application/pdf")},
    )
    assert fake_pdf.status_code == 400

    # Empty file rejected
    empty_txt = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty_txt.status_code == 400


def test_document_ownership_isolation(client):
    alice_headers, _ = register_and_login(client, "alice_iso@example.com")
    bob_headers, _ = register_and_login(client, "bob_iso@example.com")

    upload = client.post(
        "/api/documents/upload",
        headers=alice_headers,
        files={"file": ("secret.txt", b"Alice confidential budget is $500,000.", "text/plain")},
    )
    doc_id = upload.json()["document"]["id"]

    # Bob cannot list, read, inspect chunks, or delete Alice's document
    assert client.get("/api/documents", headers=bob_headers).json()["total"] == 0
    assert client.get(f"/api/documents/{doc_id}", headers=bob_headers).status_code == 404
    assert client.get(f"/api/documents/{doc_id}/chunks", headers=bob_headers).status_code == 404
    assert client.delete(f"/api/documents/{doc_id}", headers=bob_headers).status_code == 404
