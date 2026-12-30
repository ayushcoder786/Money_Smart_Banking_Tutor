"""Automated unit tests for Money-Smart Banking Tutor Local AI Ollama Service."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as main_module
import service.ollama_service as ollama_service_module
from core.ai_client import AIProviderError
from core.config import get_settings
from database.mongodb import set_database_override
from tests.test_rag import RagFakeDatabase


@pytest.fixture()
def fake_db() -> RagFakeDatabase:
    return RagFakeDatabase()


@pytest.fixture()
def client(fake_db: RagFakeDatabase, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("mongodb_url", "mongodb://unit-test-placeholder")
    monkeypatch.setenv("mongodb_dbname", "banking_tutor_test")
    monkeypatch.setenv("jwt_secretkey", "unit-test-secret-key-for-banking-tutor-jwt")
    monkeypatch.setenv("admin_invite_code", "TEST-ADMIN-CODE")
    monkeypatch.setenv("gemini_apikey", "---------------------------------------------")
    monkeypatch.setenv("ollama_baseurl", "http://localhost:11434")
    monkeypatch.setenv("ollama_model", "qwen3-vl:2b-instruct")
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


def test_ollama_openapi_schema_matches_expected_route(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/ollama/generate" in paths
    assert paths["/ollama/generate"]["post"]["tags"] == ["Ollama Service"]
    assert paths["/ollama/generate"]["post"]["summary"] == "Generateresponse"


def test_ollama_generate_text_vision_rag_and_validation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Reject unauthenticated requests
    assert client.post("/ollama/generate", data={"prompt": "What is IMPS?"}).status_code == 401

    captured: list[dict[str, Any]] = []

    def fake_ollama_chat(**kwargs: Any) -> tuple[str, dict[str, int], str]:
        captured.append(kwargs)
        if kwargs.get("image_bytes"):
            return (
                "Local vision check: This UPI collect request asks for a PIN—never enter your UPI PIN to receive money.",
                {"input_tokens": 140, "output_tokens": 35, "total_tokens": 175},
                "qwen3-vl:2b-instruct",
            )
        return (
            "IMPS transfers settle instantly 24x7. Your NACH fee is INR 250 [1].",
            {"input_tokens": 90, "output_tokens": 25, "total_tokens": 115},
            "qwen3-vl:2b-instruct",
        )

    monkeypatch.setattr(ollama_service_module, "ollama_chat_generate", fake_ollama_chat)

    user = _signup(client, "localuser@example.com", role="user")
    uh = {"Authorization": f"Bearer {user['access_token']}"}

    # Missing both prompt and image -> 422
    assert client.post("/ollama/generate", headers=uh, data={"prompt": "   "}).status_code == 422

    # Unsupported file MIME -> 415
    bad_file = client.post(
        "/ollama/generate",
        headers=uh,
        data={"prompt": "Explain"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_file.status_code == 415

    # Text-only local generation with qwen3-vl:2b-instruct
    text_resp = client.post(
        "/ollama/generate",
        headers=uh,
        data={"prompt": "What is IMPS vs NEFT?", "topic": "statements", "language": "hinglish"},
    )
    assert text_resp.status_code == 200
    t_body = text_resp.json()
    assert t_body["provider"] == "ollama"
    assert t_body["model"] == "qwen3-vl:2b-instruct"
    assert t_body["mode"] == "text"
    assert t_body["estimated_cost_usd"] == 0.0
    assert t_body["usage"]["total_tokens"] == 115

    # Multimodal vision local generation (image without text uses default prompt)
    img_resp = client.post(
        "/ollama/generate",
        headers=uh,
        data={"topic": "upi_safety", "document_type": "upi", "language": "en"},
        files={"file": ("upi-scam.png", b"\x89PNG\r\n\x1a\nFAKE", "image/png")},
    )
    assert img_resp.status_code == 200
    i_body = img_resp.json()
    assert i_body["mode"] == "vision"
    assert i_body["filename"] == "upi-scam.png"
    assert "UPI PIN" in i_body["answer"]

    # Local RAG mode: upload + ingest a statement, then query via /ollama/generate with use_rag=true
    up = client.post(
        "/rag/documentupload",
        headers=uh,
        files={"file": ("stmt.txt", b"05-Oct NACH Return Charge INR 250.00", "text/plain")},
        data={"document_type": "statement"},
    )
    assert up.status_code == 201
    assert client.post("/rag/documentingestion", headers=uh, json={}).status_code == 200

    rag_resp = client.post(
        "/ollama/generate",
        headers=uh,
        data={"prompt": "What was the NACH return charge?", "topic": "statements", "use_rag": "true"},
    )
    assert rag_resp.status_code == 200
    r_body = rag_resp.json()
    assert r_body["mode"] == "rag"
    assert len(r_body["sources"]) == 1
    assert "NACH Return Charge" in captured[-1]["prompt"]

    # Token economics includes all 3 local Ollama calls at $0.00
    econ = client.get("/api/gemini/tokenEconomics?scope=me", headers=uh)
    assert econ.status_code == 200
    assert econ.json()["total_requests"] >= 3
    assert econ.json()["total_estimated_cost_usd"] == 0.0


def test_ollama_offline_returns_bad_gateway(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def offline_ollama(**kwargs: Any) -> tuple[str, dict[str, int], str]:
        raise AIProviderError("Cannot reach local Ollama at http://localhost:11434.")

    monkeypatch.setattr(ollama_service_module, "ollama_chat_generate", offline_ollama)
    user = _signup(client, "offline@example.com", role="user")
    uh = {"Authorization": f"Bearer {user['access_token']}"}

    resp = client.post("/ollama/generate", headers=uh, data={"prompt": "Explain EMI"})
    assert resp.status_code == 502
    assert "ollama" in resp.json()["detail"].lower()
