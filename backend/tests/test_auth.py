"""Automated unit tests for Money-Smart Banking Tutor JWT authentication (MongoDB layer)."""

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

from core.config import get_settings
from core.security import create_access_token
from database.mongodb import set_database_override
from main import create_app


class FakeInsertResult:
    def __init__(self, inserted_id: Any) -> None:
        self.inserted_id = inserted_id


class FakeCollection:
    """Minimal in-memory MongoDB collection supporting unique indexes for auth tests."""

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
        return_document: bool = True,
    ) -> dict[str, Any] | None:
        for doc in self.docs:
            if self._matches(doc, filt):
                for key, val in update.get("$set", {}).items():
                    doc[key] = val
                for key, delta in update.get("$inc", {}).items():
                    doc[key] = int(doc.get(key, 0)) + int(delta)
                return copy.deepcopy(doc) if return_document else None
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
    monkeypatch.setenv("MONGODB_URI", "mongodb://unit-test-placeholder")
    monkeypatch.setenv("MONGODB_DB_NAME", "banking_tutor_test")
    monkeypatch.setenv("JWT_SECRET_KEY", "unit-test-secret-key-for-banking-tutor-jwt")
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    get_settings.cache_clear()
    set_database_override(fake_db)

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    set_database_override(None)
    get_settings.cache_clear()


def test_health_check(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["db_name"] == "banking_tutor_test"


def test_signup_success_issues_jwt_and_records_user_and_event(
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
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["access_token"]
    assert body["user"]["full_name"] == "Asha Verma"
    assert body["user"]["email"] == "asha.verma@example.com"
    assert body["user"]["preferred_language"] == "hi"
    assert body["user"]["login_count"] == 1
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]

    decoded = jwt.decode(
        body["access_token"],
        "unit-test-secret-key-for-banking-tutor-jwt",
        algorithms=["HS256"],
    )
    assert decoded["sub"] == body["user"]["id"]
    assert decoded["email"] == "asha.verma@example.com"
    assert decoded["type"] == "access"

    assert len(fake_db["users"].docs) == 1
    assert len(fake_db["login_history"].docs) == 1
    assert fake_db["login_history"].docs[0]["event_type"] == "signup"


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
    assert "already exists" in second.json()["detail"].lower()


@pytest.mark.parametrize(
    "bad_password",
    [
        "short1",
        "allletters",
        "123456789",
    ],
)
def test_signup_rejects_weak_passwords(client: TestClient, bad_password: str) -> None:
    response = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Meera Nair",
            "email": "meera@example.com",
            "password": bad_password,
        },
    )
    assert response.status_code == 422


def test_login_success_records_login_history_and_rejects_bad_creds(
    client: TestClient,
    fake_db: FakeDatabase,
) -> None:
    client.post(
        "/api/auth/signup",
        json={
            "full_name": "Kabir Singh",
            "email": "kabir@example.com",
            "password": "UpiGuard99",
        },
    )

    bad_pw = client.post(
        "/api/auth/login",
        json={"email": "kabir@example.com", "password": "WrongPassword99"},
    )
    assert bad_pw.status_code == 401

    unknown = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "UpiGuard99"},
    )
    assert unknown.status_code == 401

    good = client.post(
        "/api/auth/login",
        json={"email": "KABIR@example.com", "password": "UpiGuard99"},
    )
    assert good.status_code == 200
    data = good.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "kabir@example.com"
    assert data["user"]["login_count"] == 2

    events = [item["event_type"] for item in fake_db["login_history"].docs]
    assert events == ["signup", "login"]


def test_protected_me_and_logout_revocation(client: TestClient) -> None:
    no_auth = client.get("/api/auth/me")
    assert no_auth.status_code == 401

    bad_token = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert bad_token.status_code == 401

    signup = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Priya Sharma",
            "email": "priya@example.com",
            "password": "LoanSmart2026",
        },
    )
    token = signup.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me_ok = client.get("/api/auth/me", headers=headers)
    assert me_ok.status_code == 200
    assert me_ok.json()["email"] == "priya@example.com"

    logout_resp = client.post("/api/auth/logout", headers=headers)
    assert logout_resp.status_code == 200

    me_after_logout = client.get("/api/auth/me", headers=headers)
    assert me_after_logout.status_code == 401


def test_expired_jwt_is_rejected(client: TestClient) -> None:
    signup = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Ananya Das",
            "email": "ananya@example.com",
            "password": "Statement123",
        },
    )
    user = signup.json()["user"]
    expired_token, _ = create_access_token(
        user_id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        expires_delta_minutes=-5,
    )

    resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert resp.status_code == 401
    assert "expired" in resp.json()["detail"].lower()
