"""Automated tests for Money-Smart Banking Tutor Gemini AI & Vision endpoints."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as main_module
import service.gemini_service as gemini_service_module
from core.config import get_settings
from database.mongodb import set_database_override
from tests.test_auth import FakeDatabase


@pytest.fixture()
def fake_db() -> FakeDatabase:
    return FakeDatabase()


@pytest.fixture()
def client(fake_db: FakeDatabase, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("mongodb_url", "mongodb://unit-test-placeholder")
    monkeypatch.setenv("mongodb_dbname", "banking_tutor_test")
    monkeypatch.setenv("jwt_secretkey", "unit-test-secret-key-for-banking-tutor-jwt")
    monkeypatch.setenv("admin_invite_code", "TEST-ADMIN-CODE")
    monkeypatch.setenv("gemini_apikey", "AIzaSyTestGeminiApiKeyForUnitTests")
    monkeypatch.setenv("gemini_model", "gemini-3.5-flash-lite")
    monkeypatch.setenv("input_price_per_million", "0.50")
    monkeypatch.setenv("output_price_per_million", "1.50")
    monkeypatch.setenv("context_window", "1000000")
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


def test_gemini_ai_and_token_economics_rbac(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Unauthenticated requests rejected
    assert client.post("/api/gemini/ai", json={"prompt": "What is UPI PIN?"}).status_code == 401

    def fake_generate(**kwargs: Any) -> tuple[str, dict[str, int], str]:
        if kwargs.get("response_mime_type") == "application/json":
            return (
                json.dumps(
                    {
                        "transcript": "Do I need UPI PIN to receive money?",
                        "explanation": "No, you only enter your UPI PIN when sending money.",
                        "key_takeaways": ["Never enter PIN to receive", "Decline unknown collect requests"],
                        "safety_tip": "Keep your UPI PIN secret.",
                    }
                ),
                {"input_tokens": 120, "output_tokens": 60, "total_tokens": 180},
                "gemini-3.5-flash-lite",
            )
        return (
            "A bank debit reduces your balance, while a credit increases it.",
            {"input_tokens": 100, "output_tokens": 50, "total_tokens": 150},
            "gemini-3.5-flash-lite",
        )

    monkeypatch.setattr(gemini_service_module, "gemini_generate_content", fake_generate)

    user = _signup(client, "user1@example.com", role="user")
    admin = _signup(client, "admin1@example.com", role="admin")
    uh = {"Authorization": f"Bearer {user['access_token']}"}
    ah = {"Authorization": f"Bearer {admin['access_token']}"}

    # Text AI explanation
    ai_resp = client.post(
        "/api/gemini/ai",
        headers=uh,
        json={"prompt": "Explain debit vs credit in my statement", "topic": "statements", "language": "en"},
    )
    assert ai_resp.status_code == 200
    body = ai_resp.json()
    assert "debit" in body["answer"].lower()
    assert body["usage"]["total_tokens"] == 150
    assert body["estimated_cost_usd"] > 0

    # Voice tutor upload
    voice_resp = client.post(
        "/api/gemini/voice",
        headers=uh,
        files={"audio": ("question.webm", b"RIFFFAKEAUDIO", "audio/webm")},
        data={"topic": "upi_safety", "language": "en"},
    )
    assert voice_resp.status_code == 200
    v_body = voice_resp.json()
    assert "UPI PIN" in v_body["transcript"]
    assert len(v_body["key_takeaways"]) == 2

    # User sees own token economics, blocked from scope=all
    econ_me = client.get("/api/gemini/tokenEconomics?scope=me", headers=uh)
    assert econ_me.status_code == 200
    assert econ_me.json()["total_requests"] == 2
    assert econ_me.json()["total_tokens"] == 330

    assert client.get("/api/gemini/tokenEconomics?scope=all", headers=uh).status_code == 403

    # Admin sees platform-wide token economics
    econ_all = client.get("/api/gemini/tokenEconomics?scope=all", headers=ah)
    assert econ_all.status_code == 200
    assert econ_all.json()["total_requests"] == 2


def test_gemini_stream_and_document_image_and_tokenize(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_stream(**kwargs: Any):
        yield {"type": "chunk", "text": "Reducing balance "}
        yield {"type": "chunk", "text": "calculates interest on remaining principal."}
        yield {
            "type": "done",
            "usage": {"input_tokens": 80, "output_tokens": 40, "total_tokens": 120},
            "model": "gemini-3.5-flash-lite",
        }

    def fake_ollama(**kwargs: Any):
        return (
            "Statement shows INR 250 minimum balance charge.",
            {"input_tokens": 200, "output_tokens": 45, "total_tokens": 245},
            "qwen3-vl:2b-instruct",
        )

    monkeypatch.setattr(gemini_service_module, "gemini_stream_content", fake_stream)
    monkeypatch.setattr(gemini_service_module, "ollama_analyze_image", fake_ollama)
    monkeypatch.setattr(
        gemini_service_module,
        "gemini_count_tokens",
        lambda text: (42, "gemini-3.5-flash-lite", "gemini_api"),
    )

    user = _signup(client, "streamuser@example.com", role="user")
    uh = {"Authorization": f"Bearer {user['access_token']}"}

    stream_resp = client.post(
        "/api/gemini/stream/ai",
        headers=uh,
        json={"prompt": "What is reducing balance interest?", "topic": "loans", "language": "en"},
    )
    assert stream_resp.status_code == 200
    assert "Reducing balance" in stream_resp.text
    assert '"type": "done"' in stream_resp.text

    # Reject invalid image MIME
    bad_img = client.post(
        "/api/gemini/image",
        headers=uh,
        files={"file": ("doc.txt", b"not an image", "text/plain")},
        data={"document_type": "statement"},
    )
    assert bad_img.status_code == 415

    # Ollama document image analysis
    img_resp = client.post(
        "/api/gemini/image",
        headers=uh,
        files={"file": ("statement.png", b"\x89PNG\r\n\x1a\nFAKE", "image/png")},
        data={"document_type": "statement", "provider": "ollama", "language": "en"},
    )
    assert img_resp.status_code == 200
    assert img_resp.json()["provider"] == "ollama"
    assert img_resp.json()["model"] == "qwen3-vl:2b-instruct"

    tok_resp = client.post(
        "/api/gemini/tokenize",
        headers=uh,
        json={"text": "Calculate EMI on 500000 loan at 10% p.a."},
    )
    assert tok_resp.status_code == 200
    assert tok_resp.json()["token_count"] == 42
    assert tok_resp.json()["source"] == "gemini_api"
