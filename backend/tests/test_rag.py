"""Automated unit tests for Money-Smart Banking Tutor RAG Implementation endpoints."""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as main_module
import service.rag_service as rag_service_module
from core.config import get_settings
from database.mongodb import set_database_override
from tests.test_auth import FakeCollection, FakeDatabase, FakeInsertResult


class FakeDeleteResult:
    def __init__(self, deleted_count: int) -> None:
        self.deleted_count = deleted_count


class FakeInsertManyResult:
    def __init__(self, inserted_ids: list[Any]) -> None:
        self.inserted_ids = inserted_ids


class RagFakeCollection(FakeCollection):
    """In-memory collection supporting `$in`, `$or`, `delete_many`, and `insert_many`."""

    def _matches(self, doc: dict[str, Any], filt: dict[str, Any]) -> bool:
        for key, expected in filt.items():
            if key == "$or":
                if not any(self._matches(doc, sub) for sub in expected):
                    return False
                continue
            if isinstance(expected, dict) and "$in" in expected:
                if doc.get(key) not in expected["$in"]:
                    return False
                continue
            if doc.get(key) != expected:
                return False
        return True

    def delete_many(self, filt: dict[str, Any]) -> FakeDeleteResult:
        before = len(self.docs)
        self.docs = [doc for doc in self.docs if not self._matches(doc, filt)]
        return FakeDeleteResult(before - len(self.docs))

    def insert_many(self, docs: list[dict[str, Any]]) -> FakeInsertManyResult:
        ids: list[Any] = []
        for item in docs:
            res: FakeInsertResult = self.insert_one(item)
            ids.append(res.inserted_id)
        return FakeInsertManyResult(ids)


class RagFakeDatabase(FakeDatabase):
    def __getitem__(self, name: str) -> RagFakeCollection:
        if name not in self._collections:
            self._collections[name] = RagFakeCollection()
        return self._collections[name]  # type: ignore[return-value]


def _make_minimal_pdf(text: str) -> bytes:
    """Construct a valid single-page PDF containing `text` for pypdf integration testing."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT\n/F1 12 Tf\n72 720 Td\n({escaped}) Tj\nET\n".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
        + stream
        + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(out)


@pytest.fixture()
def fake_db() -> RagFakeDatabase:
    return RagFakeDatabase()


@pytest.fixture()
def client(fake_db: RagFakeDatabase, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("mongodb_url", "mongodb://unit-test-placeholder")
    monkeypatch.setenv("mongodb_dbname", "banking_tutor_test")
    monkeypatch.setenv("jwt_secretkey", "unit-test-secret-key-for-banking-tutor-jwt")
    monkeypatch.setenv("admin_invite_code", "TEST-ADMIN-CODE")
    monkeypatch.setenv("gemini_apikey", "AIzaSyTestGeminiApiKeyForUnitTests")
    monkeypatch.setenv("gemini_model", "gemini-3.5-flash-lite")
    monkeypatch.setenv("gemini_embedding_model", "gemini-embedding-001")
    monkeypatch.setenv("rag_embedding_dim", "8")
    monkeypatch.setenv("input_price_per_million", "0.50")
    monkeypatch.setenv("output_price_per_million", "1.50")
    get_settings.cache_clear()
    set_database_override(fake_db)

    app = main_module.create_app()
    with TestClient(app) as test_client:
        yield test_client

    set_database_override(None)
    get_settings.cache_clear()


def _signup(client: TestClient, email: str, role: str = "user") -> dict[str, Any]:
    payload: dict[str, Any] = {
        "full_name": f"{role.title()} Tester",
        "email": email,
        "password": "SafeBank2026",
        "role": role,
    }
    if role == "admin":
        payload["admin_invite_code"] = "TEST-ADMIN-CODE"
    resp = client.post("/api/auth/signup", json=payload)
    assert resp.status_code == 201
    return resp.json()


def test_rag_openapi_schema_matches_expected_routes(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/rag/documentupload" in paths
    assert "/rag/documentingestion" in paths
    assert "/rag/rag" in paths

    assert paths["/rag/documentupload"]["post"]["tags"] == ["RAG Implementation"]
    assert paths["/rag/documentupload"]["post"]["summary"] == "Documentupload"
    assert paths["/rag/documentingestion"]["post"]["tags"] == ["RAG Implementation"]
    assert paths["/rag/documentingestion"]["post"]["summary"] == "Documentingestion"
    assert paths["/rag/rag"]["post"]["tags"] == ["RAG Implementation"]
    assert paths["/rag/rag"]["post"]["summary"] == "Ragresponse"


def test_rag_end_to_end_upload_ingestion_query_and_rbac(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Unauthenticated calls rejected
    assert (
        client.post(
            "/rag/documentupload",
            files={"file": ("stmt.txt", b"Statement text", "text/plain")},
        ).status_code
        == 401
    )
    assert client.post("/rag/documentingestion", json={}).status_code == 401
    assert client.post("/rag/rag", json={"query": "What is NACH fee?"}).status_code == 401

    def fake_embed_texts(texts: list[str], **kwargs: Any) -> tuple[list[list[float]], str, int]:
        vectors = []
        for t in texts:
            low = t.lower()
            if "nach" in low or "minimum balance" in low:
                vectors.append([0.9, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            elif "upi" in low or "pin" in low:
                vectors.append([0.0, 0.1, 0.9, 0.0, 0.0, 0.0, 0.0, 0.0])
            else:
                vectors.append([0.1, 0.8, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0])
        return vectors, "gemini-embedding-001", 40

    def fake_embed_query(text: str, **kwargs: Any) -> tuple[list[float], str, int]:
        low = text.lower()
        if "upi" in low or "pin" in low:
            return [0.0, 0.1, 0.9, 0.0, 0.0, 0.0, 0.0, 0.0], "gemini-embedding-001", 12
        return [0.9, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], "gemini-embedding-001", 12

    def fake_generate(**kwargs: Any) -> tuple[str, dict[str, int], str]:
        return (
            "Your statement shows an INR 250 NACH return charge and INR 177 AMB fee [1].",
            {"input_tokens": 220, "output_tokens": 45, "total_tokens": 265},
            "gemini-3.5-flash-lite",
        )

    monkeypatch.setattr(rag_service_module, "gemini_embed_texts", fake_embed_texts)
    monkeypatch.setattr(rag_service_module, "gemini_embed_query", fake_embed_query)
    monkeypatch.setattr(rag_service_module, "gemini_generate_content", fake_generate)

    user1 = _signup(client, "learner1@example.com", role="user")
    user2 = _signup(client, "learner2@example.com", role="user")
    admin = _signup(client, "admin@example.com", role="admin")

    h1 = {"Authorization": f"Bearer {user1['access_token']}"}
    h2 = {"Authorization": f"Bearer {user2['access_token']}"}
    ha = {"Authorization": f"Bearer {admin['access_token']}"}

    # Standard user cannot upload global knowledge base documents
    forbidden_global = client.post(
        "/rag/documentupload",
        headers=h1,
        files={"file": ("rbi.txt", b"RBI UPI circular details.", "text/plain")},
        data={"document_type": "upi", "scope": "global"},
    )
    assert forbidden_global.status_code == 403

    # User1 uploads a private bank statement text document
    stmt_content = (
        b"Account Statement October 2026\n"
        b"02-Oct-2026 NACH Return Charge Debit INR 250.00\n"
        b"15-Oct-2026 AMB Non-Maintenance Fee Debit INR 177.00\n"
        b"Closing Balance INR 14,520.00\n"
    )
    up1 = client.post(
        "/rag/documentupload",
        headers=h1,
        files={"file": ("oct-statement.txt", stmt_content, "text/plain")},
        data={"document_type": "statement", "title": "Oct Bank Statement"},
    )
    assert up1.status_code == 201
    up1_data = up1.json()
    doc1_id = up1_data["document_id"]
    assert up1_data["status"] == "uploaded"
    assert up1_data["extraction_method"] == "utf8_text"
    assert up1_data["scope"] == "private"

    # User2 cannot ingest User1's private document
    assert (
        client.post(
            "/rag/documentingestion",
            headers=h2,
            json={"document_id": doc1_id},
        ).status_code
        == 403
    )

    # User1 ingests their statement (explicit document_id)
    ing1 = client.post(
        "/rag/documentingestion",
        headers=h1,
        json={"document_id": doc1_id, "chunk_size": 500, "chunk_overlap": 100},
    )
    assert ing1.status_code == 200
    ing1_data = ing1.json()
    assert ing1_data["total_documents_ingested"] == 1
    assert ing1_data["total_chunks_created"] >= 1
    assert ing1_data["embedding_source"] == "gemini_api"
    assert ing1_data["embedding_model"] == "gemini-embedding-001"

    # User2 cannot query User1's private document_id
    assert (
        client.post(
            "/rag/rag",
            headers=h2,
            json={"query": "What was the NACH charge?", "document_ids": [doc1_id]},
        ).status_code
        == 403
    )

    # Admin uploads & ingests a global UPI safety PDF guide (auto-ingested via empty body)
    pdf_bytes = _make_minimal_pdf(
        "RBI UPI Safety Rule: Never enter your UPI PIN to receive money or cashback."
    )
    up_admin = client.post(
        "/rag/documentupload",
        headers=ha,
        files={"file": ("upi-safety.pdf", pdf_bytes, "application/pdf")},
        data={"document_type": "upi", "title": "UPI Safety Guide", "scope": "global"},
    )
    assert up_admin.status_code == 201
    assert up_admin.json()["extraction_method"] == "pypdf"
    assert up_admin.json()["scope"] == "global"

    ing_admin = client.post("/rag/documentingestion", headers=ha)
    assert ing_admin.status_code == 200
    assert ing_admin.json()["total_documents_ingested"] == 1

    # User1 queries across accessible documents (private statement + global UPI guide)
    rag_res = client.post(
        "/rag/rag",
        headers=h1,
        json={
            "query": "Explain the NACH return charge and AMB fee in my statement",
            "topic": "statements",
            "language": "en",
            "top_k": 3,
        },
    )
    assert rag_res.status_code == 200
    body = rag_res.json()
    assert "NACH" in body["answer"]
    assert body["retrieved_chunks"] >= 1
    assert body["sources"][0]["citation"] == 1
    assert body["sources"][0]["document_id"] == doc1_id
    assert body["usage"]["total_tokens"] > 0

    # User2 (no private docs) still accesses Admin's global UPI safety guide!
    rag_u2 = client.post(
        "/rag/rag",
        headers=h2,
        json={"query": "Do I enter UPI PIN to receive cashback?", "topic": "upi_safety"},
    )
    assert rag_u2.status_code == 200
    assert rag_u2.json()["sources"][0]["scope"] == "global"


def test_rag_image_ocr_and_local_embedding_fallback_and_validation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("gemini_apikey", "---------------------------------------------")
    get_settings.cache_clear()

    def fake_ollama(**kwargs: Any) -> tuple[str, dict[str, int], str]:
        return (
            "Loan EMI Schedule: Principal INR 500000, Interest 10.5% reducing balance, EMI INR 10747.",
            {"input_tokens": 110, "output_tokens": 35, "total_tokens": 145},
            "qwen3-vl:2b-instruct",
        )

    def fake_generate(**kwargs: Any) -> tuple[str, dict[str, int], str]:
        return (
            "Your loan EMI is INR 10,747 at 10.5% reducing balance [1].",
            {"input_tokens": 160, "output_tokens": 30, "total_tokens": 190},
            "gemini-3.5-flash-lite",
        )

    monkeypatch.setattr(rag_service_module, "ollama_analyze_image", fake_ollama)
    monkeypatch.setattr(rag_service_module, "gemini_generate_content", fake_generate)

    user = _signup(client, "ocruser@example.com", role="user")
    uh = {"Authorization": f"Bearer {user['access_token']}"}

    # Validation checks
    assert (
        client.post(
            "/rag/documentupload",
            headers=uh,
            files={"file": ("empty.txt", b"", "text/plain")},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/rag/documentupload",
            headers=uh,
            files={"file": ("malware.exe", b"MZ123", "application/octet-stream")},
        ).status_code
        == 415
    )
    assert (
        client.post(
            "/rag/documentingestion",
            headers=uh,
            json={"chunk_size": 300, "chunk_overlap": 300},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/rag/rag",
            headers=uh,
            json={"query": "Where is my loan sheet?"},
        ).status_code
        == 404
    )

    # Image document upload via Ollama OCR
    up_img = client.post(
        "/rag/documentupload",
        headers=uh,
        files={"file": ("loan-sheet.png", b"\x89PNG\r\n\x1a\nFAKE", "image/png")},
        data={"document_type": "loan", "vision_provider": "ollama"},
    )
    assert up_img.status_code == 201
    assert up_img.json()["extraction_method"] == "ollama_vision"

    # Ingestion uses local_hash fallback when gemini_apikey is placeholder
    ing = client.post("/rag/documentingestion", headers=uh, json={})
    assert ing.status_code == 200
    assert ing.json()["embedding_source"] == "local_hash"
    assert ing.json()["embedding_model"] == "local-hash-256"

    # Query succeeds using local_hash vector similarity + lexical hybrid
    rag_resp = client.post(
        "/rag/rag",
        headers=uh,
        json={"query": "What is my reducing balance EMI?", "topic": "loans"},
    )
    assert rag_resp.status_code == 200
    assert rag_resp.json()["embedding_source"] == "local_hash"
    assert "10,747" in rag_resp.json()["answer"]
