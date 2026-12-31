"""Automated unit tests for Money-Smart Banking Tutor JWT authentication, config, and RBAC."""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import jwt
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as main_module
from core.ai_client import estimate_token_cost_usd
from core.config import get_settings
from core.security import create_access_token
from database.mongodb import set_database_override


class FakeInsertResult:
    def __init__(self, inserted_id: Any) -> None:
        self.inserted_id = inserted_id


class FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, key: str, direction: int) -> FakeCursor:
        reverse = direction < 0
        self._docs = sorted(
            self._docs,
            key=lambda d: str(d.get(key, "")),
            reverse=reverse,
        )
        return self

    def limit(self, count: int) -> list[dict[str, Any]]:
        return self._docs[:count]

    def __iter__(self):
        return iter(self._docs)


class FakeCollection:
    """Minimal in-memory MongoDB collection supporting indexes, sort, count, and RBAC queries."""

    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []
        self.unique_fields: list[str] = []

    def create_index(self, keys: list[tuple[str, int]], **kwargs: Any) -> str:
        if kwargs.get("unique") and keys:
            field = keys[0][0]
            if field not in self.unique_fields:
                self.unique_fields.append(field)
        return str(kwargs.get("name", "idx"))

    def _matches(self, doc: dict[str, Any], filt: dict[str, Any]) -> bool:
        return all(doc.get(k) == v for k, v in filt.items())

    def _project(self, doc: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
        copied = copy.deepcopy(doc)
        if not projection:
            return copied
        if any(v == 0 for v in projection.values()):
            for key, flag in projection.items():
                if flag == 0:
                    copied.pop(key, None)
            return copied
        return {
            key: copied[key]
            for key, flag in projection.items()
            if flag == 1 and key in copied
        }

    def find_one(
        self,
        filt: dict[str, Any],
        projection: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        for doc in self.docs:
            if self._matches(doc, filt):
                return self._project(doc, projection)
        return None

    def find(
        self,
        filt: dict[str, Any],
        projection: dict[str, int] | None = None,
    ) -> FakeCursor:
        matched = [
            self._project(doc, projection)
            for doc in self.docs
            if self._matches(doc, filt)
        ]
        return FakeCursor(matched)

    def count_documents(self, filt: dict[str, Any]) -> int:
        return sum(1 for doc in self.docs if self._matches(doc, filt))

    def insert_one(self, doc: dict[str, Any]) -> FakeInsertResult:
        record = copy.deepcopy(doc)
        if "_id" not in record:
            record["_id"] = ObjectId()
        for field in self.unique_fields:
            if any(existing.get(field) == record.get(field) for existing in self.docs):
                raise DuplicateKeyError(f"Duplicate key on {field}")
        self.docs.append(record)
        return FakeInsertResult(record["_id"])

    def find_one_and_update(
        self,
        filt: dict[str, Any],
        update: dict[str, Any],
        projection: dict[str, int] | None = None,
        return_document: bool = True,
    ) -> dict[str, Any] | None:
        for doc in self.docs:
            if self._matches(doc, filt):
                for key, val in update.get("$set", {}).items():
                    doc[key] = val
                for key, delta in update.get("$inc", {}).items():
                    doc[key] = int(doc.get(key, 0)) + int(delta)
                return self._project(doc, projection) if return_document else None
        return None


class FakeDatabase:
    def __init__(self) -> None:
        self._collections: dict[str, FakeCollection] = {}

    def __getitem__(self, name: str) -> FakeCollection:
        if name not in self._collections:
            self._collections[name] = FakeCollection()
        return self._collections[name]


@pytest.fixture()
def fake_db() -> FakeDatabase:
    return FakeDatabase()


@pytest.fixture()
def client(fake_db: FakeDatabase, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("mongodb_url", "mongodb://unit-test-placeholder")
    monkeypatch.setenv("mongodb_dbname", "banking_tutor_test")
    monkeypatch.setenv("jwt_secretkey", "unit-test-secret-key-for-banking-tutor-jwt")
    monkeypatch.setenv("jwt_algorithm", "HS256")
    monkeypatch.setenv("access_token_expire_minutes", "30")
    monkeypatch.setenv("admin_invite_code", "TEST-ADMIN-CODE")
    monkeypatch.setenv("frontend_url", "http://localhost:5173")
    monkeypatch.setenv("gemini_apikey", "---------------------------------------------")
    monkeypatch.setenv("gemini_model", "gemini-3.5-flash-lite")
    monkeypatch.setenv("input_price_per_million", "0.50")
    monkeypatch.setenv("output_price_per_million", "1.50")
    monkeypatch.setenv("context_window", "1000000")
    monkeypatch.setenv("ollama_baseurl", "http://localhost:11434")
    monkeypatch.setenv("ollama_model", "qwen3-vl:2b-instruct")
    get_settings.cache_clear()
    set_database_override(fake_db)

    monkeypatch.setattr(
        main_module,
        "probe_ollama_status",
        lambda: {
            "baseurl": "http://localhost:11434",
            "model": "qwen3-vl:2b-instruct",
            "reachable": False,
            "model_available": False,
        },
    )

    app = main_module.create_app()
    with TestClient(app) as test_client:
        yield test_client

    set_database_override(None)
    get_settings.cache_clear()


def _signup_user(client: TestClient, email: str, role: str = "user", invite: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "full_name": f"Test {role.title()}",
        "email": email,
        "password": "SafeBank2026",
        "role": role,
    }
    if invite is not None:
        payload["admin_invite_code"] = invite
    resp = client.post("/api/auth/signup", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_health_check_exposes_non_secret_ai_config(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["db_name"] == "banking_tutor_test"
    assert body["ai"]["gemini"]["model"] == "gemini-3.5-flash-lite"
    assert body["ai"]["gemini"]["configured"] is False
    assert body["ai"]["ollama"]["model"] == "qwen3-vl:2b-instruct"
    assert "gemini_apikey" not in str(body)


def test_config_cors_and_cost_estimator(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    assert "http://localhost:5173" in settings.cors_origins
    assert "http://127.0.0.1:5173" in settings.cors_origins
    assert estimate_token_cost_usd(1_000_000, 1_000_000) == 2.0

    monkeypatch.setenv("gemini_apikey", "AIzaSyExampleRealLookingKey123")
    get_settings.cache_clear()
    assert get_settings().is_gemini_configured is True


def test_signup_success_defaults_to_user_role_and_embeds_role_in_jwt(
    client: TestClient,
    fake_db: FakeDatabase,
) -> None:
    payload = {
        "full_name": "  Asha   Verma  ",
        "email": "Asha.Verma@Example.com",
        "password": "SafeBank2026",
        "preferred_language": "hi",
    }
    response = client.post("/api/auth/signup", json=payload)
    assert response.status_code == 201

    body = response.json()
    assert body["user"]["full_name"] == "Asha Verma"
    assert body["user"]["email"] == "asha.verma@example.com"
    assert body["user"]["role"] == "user"
    assert body["user"]["login_count"] == 1
    assert "password_hash" not in body["user"]

    decoded = jwt.decode(
        body["access_token"],
        "unit-test-secret-key-for-banking-tutor-jwt",
        algorithms=["HS256"],
    )
    assert decoded["sub"] == body["user"]["id"]
    assert decoded["role"] == "user"
    assert fake_db["login_history"].docs[0]["role"] == "user"


def test_admin_signup_requires_valid_invite_code(client: TestClient) -> None:
    no_code = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Bad Actor",
            "email": "bad@example.com",
            "password": "SafeBank2026",
            "role": "admin",
        },
    )
    assert no_code.status_code == 403

    wrong_code = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Bad Actor",
            "email": "bad2@example.com",
            "password": "SafeBank2026",
            "role": "admin",
            "admin_invite_code": "WRONG-CODE",
        },
    )
    assert wrong_code.status_code == 403

    valid = _signup_user(client, "admin@example.com", role="admin", invite="TEST-ADMIN-CODE")
    assert valid["user"]["role"] == "admin"


def test_rbac_enforcement_between_user_and_admin(client: TestClient) -> None:
    learner = _signup_user(client, "learner@example.com", role="user")
    admin = _signup_user(client, "boss@example.com", role="admin", invite="TEST-ADMIN-CODE")

    learner_headers = {"Authorization": f"Bearer {learner['access_token']}"}
    admin_headers = {"Authorization": f"Bearer {admin['access_token']}"}

    # Both User and Admin can access /api/user/workspace
    u_ws = client.get("/api/user/workspace", headers=learner_headers)
    assert u_ws.status_code == 200
    assert u_ws.json()["role"] == "user"
    assert u_ws.json()["permissions"] == ["learner_workspace"]

    a_ws = client.get("/api/user/workspace", headers=admin_headers)
    assert a_ws.status_code == 200
    assert a_ws.json()["role"] == "admin"
    assert "admin_user_management" in a_ws.json()["permissions"]

    # Standard User is forbidden (403) from Admin routes & AI diagnostics
    assert client.get("/api/admin/overview", headers=learner_headers).status_code == 403
    assert (
        client.patch(
            f"/api/admin/users/{learner['user']['id']}/role",
            headers=learner_headers,
            json={"role": "admin"},
        ).status_code
        == 403
    )
    assert client.get("/api/system/ai-status", headers=learner_headers).status_code == 403

    # Admin can inspect overview, AI diagnostics, and promote/demote other users
    overview = client.get("/api/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    assert overview.json()["summary"]["total_users"] == 2
    assert overview.json()["summary"]["admin_count"] == 1
    assert overview.json()["summary"]["user_count"] == 1

    ai_diag = client.get("/api/system/ai-status", headers=admin_headers)
    assert ai_diag.status_code == 200
    assert ai_diag.json()["gemini"]["model"] == "gemini-3.5-flash-lite"

    # Admin promotes learner -> admin
    promote = client.patch(
        f"/api/admin/users/{learner['user']['id']}/role",
        headers=admin_headers,
        json={"role": "admin"},
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "admin"

    # Promoted learner now passes admin checks immediately via authoritative DB role
    assert client.get("/api/admin/overview", headers=learner_headers).status_code == 200

    # Admin cannot self-demote
    self_demote = client.patch(
        f"/api/admin/users/{admin['user']['id']}/role",
        headers=admin_headers,
        json={"role": "user"},
    )
    assert self_demote.status_code == 403


def test_signup_duplicate_email_returns_conflict(client: TestClient) -> None:
    payload = {
        "full_name": "Rohan Patel",
        "email": "rohan@example.com",
        "password": "Password123",
    }
    first = client.post("/api/auth/signup", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/api/auth/signup",
        json={**payload, "email": "ROHAN@example.com"},
    )
    assert second.status_code == 409


@pytest.mark.parametrize("bad_password", ["short1", "allletters", "123456789"])
def test_signup_rejects_weak_passwords(client: TestClient, bad_password: str) -> None:
    response = client.post(
        "/api/auth/signup",
        json={"full_name": "Meera Nair", "email": "meera@example.com", "password": bad_password},
    )
    assert response.status_code == 422


def test_login_success_and_invalid_credentials(client: TestClient, fake_db: FakeDatabase) -> None:
    _signup_user(client, "kabir@example.com", role="user")

    assert (
        client.post(
            "/api/auth/login",
            json={"email": "kabir@example.com", "password": "WrongPassword99"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "SafeBank2026"},
        ).status_code
        == 401
    )

    good = client.post(
        "/api/auth/login",
        json={"email": "KABIR@example.com", "password": "SafeBank2026"},
    )
    assert good.status_code == 200
    assert good.json()["user"]["role"] == "user"
    assert good.json()["user"]["login_count"] == 2
    assert [d["event_type"] for d in fake_db["login_history"].docs] == ["signup", "login"]


def test_protected_me_and_logout_revocation(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": "Bearer invalid"}).status_code == 401
    )

    signup = _signup_user(client, "priya@example.com", role="user")
    headers = {"Authorization": f"Bearer {signup['access_token']}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_expired_jwt_is_rejected(client: TestClient) -> None:
    signup = _signup_user(client, "ananya@example.com", role="user")
    user = signup["user"]
    expired_token, _ = create_access_token(
        user_id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        role=user["role"],
        expires_delta_minutes=-5,
    )
    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401
    assert "expired" in resp.json()["detail"].lower()


def test_update_preferred_language_from_workspace(client: TestClient) -> None:
    assert client.patch("/api/user/language", json={"preferred_language": "hi"}).status_code == 401

    signup = _signup_user(client, "languser@example.com", role="user")
    headers = {"Authorization": f"Bearer {signup['access_token']}"}
    assert signup["user"]["preferred_language"] == "en"

    invalid = client.patch("/api/user/language", headers=headers, json={"preferred_language": "fr"})
    assert invalid.status_code == 422

    updated = client.patch(
        "/api/user/language",
        headers=headers,
        json={"preferred_language": "hinglish"},
    )
    assert updated.status_code == 200
    assert updated.json()["preferred_language"] == "hinglish"

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["preferred_language"] == "hinglish"

    for state_lang in ("ta", "mr", "bn", "gu", "kn", "ml", "te", "pa", "or", "as", "lus", "ne"):
        state_resp = client.patch(
            "/api/user/language",
            headers=headers,
            json={"preferred_language": state_lang},
        )
        assert state_resp.status_code == 200
        assert state_resp.json()["preferred_language"] == state_lang
