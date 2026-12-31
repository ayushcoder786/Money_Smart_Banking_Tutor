"""Automated unit tests for Module 2 Transformer Architecture engine and endpoints."""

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
    monkeypatch.setenv("gemini_model", "gemini-3.5-flash-lite")
    monkeypatch.setenv("gemini_embedding_model", "gemini-embedding-001")
    monkeypatch.setenv("rag_embedding_dim", "768")
    monkeypatch.setenv("ollama_model", "qwen3-vl:2b-instruct")
    get_settings.cache_clear()
    set_database_override(fake_db)

    app = main_module.create_app()
    with TestClient(app) as test_client:
        yield test_client

    set_database_override(None)
    get_settings.cache_clear()


def _signup_user(client: TestClient, email: str) -> dict[str, Any]:
    resp = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Transformer Learner",
            "email": email,
            "password": "SafeBank2026",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_transformer_architecture_and_inspect_endpoints(client: TestClient) -> None:
    assert client.get("/transformer/architecture").status_code == 401
    assert (
        client.post("/transformer/inspect", json={"text": "NACH debit charge"}).status_code
        == 401
    )

    user = _signup_user(client, "tf@example.com")
    headers = {"Authorization": f"Bearer {user['access_token']}"}

    arch = client.get("/transformer/architecture", headers=headers)
    assert arch.status_code == 200
    arch_body = arch.json()
    assert len(arch_body["stages"]) == 6
    assert len(arch_body["project_models"]) == 3
    assert any(m["model_id"] == "qwen3-vl:2b-instruct" for m in arch_body["project_models"])

    # Bidirectional encoder mode
    enc = client.post(
        "/transformer/inspect",
        headers=headers,
        json={
            "text": "02-Oct NACH debit charge INR 250 minimum balance fee",
            "d_model": 16,
            "num_heads": 4,
            "causal_mask": False,
        },
    )
    assert enc.status_code == 200
    enc_body = enc.json()
    assert enc_body["tokens"][0] == "<BOS>"
    assert enc_body["tokens"][-1] == "<EOS>"
    assert enc_body["d_model"] == 16
    assert enc_body["d_k"] == 4
    assert enc_body["d_ff"] == 64
    assert len(enc_body["attention_heads"]) == 4
    assert len(enc_body["layers"]) == 6
    assert enc_body["domain_predictions"][0]["topic"] == "statements"

    # Every attention row sums to ~1.0
    for row in enc_body["attention_heads"][0]["weights"]:
        assert pytest.approx(sum(row), abs=1e-2) == 1.0

    # Causal masked decoder mode: upper triangle (j > i) must be 0.0
    dec = client.post(
        "/transformer/inspect",
        headers=headers,
        json={
            "text": "Never enter UPI PIN to receive cashback",
            "d_model": 32,
            "num_heads": 4,
            "causal_mask": True,
        },
    )
    assert dec.status_code == 200
    dec_body = dec.json()
    assert dec_body["causal_mask"] is True
    assert dec_body["domain_predictions"][0]["topic"] == "upi_safety"

    head1 = dec_body["attention_heads"][0]["weights"]
    for i in range(len(head1)):
        for j in range(i + 1, len(head1[i])):
            assert head1[i][j] == 0.0
