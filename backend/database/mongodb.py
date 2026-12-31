"""MongoDB Atlas connection management and user/session queries."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import certifi
from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from core.config import get_settings

_client: MongoClient[dict[str, Any]] | None = None
_db_override: Any | None = None


def utc_now() -> datetime:
    """Return the current UTC datetime."""
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO-8601 string."""
    return utc_now().isoformat()


def set_database_override(db: Any | None) -> None:
    """Override the active database instance (primarily for isolated unit tests)."""
    global _db_override
    _db_override = db


def get_client() -> MongoClient[dict[str, Any]]:
    """Return the singleton MongoClient connected to MongoDB Atlas."""
    global _client
    if _client is None:
        settings = get_settings()
        if not settings.mongodb_url:
            raise RuntimeError(
                "mongodb_url is not configured. Set it in backend/.env before starting the server."
            )
        _client = MongoClient(
            settings.mongodb_url,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=10000,
            socketTimeoutMS=10000,
        )
    return _client


def get_database() -> Database[dict[str, Any]] | Any:
    """Return the dedicated Money-Smart Banking Tutor database inside the Atlas cluster."""
    if _db_override is not None:
        return _db_override
    settings = get_settings()
    return get_client()[settings.mongodb_dbname]


def close_db() -> None:
    """Close the MongoDB client connection cleanly on shutdown."""
    global _client
    if _client is not None:
        _client.close()
        _client = None


def init_db() -> None:
    """Verify Atlas connectivity and ensure required indexes exist."""
    db = get_database()
    if _db_override is None:
        get_client().admin.command("ping")

    users = db["users"]
    users.create_index([("email", ASCENDING)], unique=True, name="uniq_users_email")
    users.create_index([("role", ASCENDING)], name="idx_users_role")

    login_history = db["login_history"]
    login_history.create_index(
        [("user_id", ASCENDING), ("timestamp", DESCENDING)],
        name="idx_login_history_user_time",
    )

    revoked_tokens = db["revoked_tokens"]
    revoked_tokens.create_index([("jti", ASCENDING)], unique=True, name="uniq_revoked_jti")
    revoked_tokens.create_index(
        [("expires_at_dt", ASCENDING)],
        expireAfterSeconds=0,
        name="ttl_revoked_tokens",
    )

    token_usage = db["token_usage"]
    token_usage.create_index(
        [("user_id", ASCENDING), ("timestamp", DESCENDING)],
        name="idx_token_usage_user_time",
    )

    rag_documents = db["rag_documents"]
    rag_documents.create_index(
        [("owner_id", ASCENDING), ("created_at", DESCENDING)],
        name="idx_rag_docs_owner_time",
    )
    rag_documents.create_index(
        [("scope", ASCENDING), ("status", ASCENDING)],
        name="idx_rag_docs_scope_status",
    )

    rag_chunks = db["rag_chunks"]
    rag_chunks.create_index(
        [("document_id", ASCENDING), ("chunk_index", ASCENDING)],
        name="idx_rag_chunks_doc_idx",
    )
    rag_chunks.create_index(
        [("owner_id", ASCENDING), ("scope", ASCENDING)],
        name="idx_rag_chunks_owner_scope",
    )


def ping_db() -> bool:
    """Return True if the active MongoDB instance responds to ping."""
    if _db_override is not None:
        return True
    get_client().admin.command("ping")
    return True


def serialize_user(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert a MongoDB user document into a safe API dictionary without secrets."""
    return {
        "id": str(doc["_id"]),
        "full_name": doc["full_name"],
        "email": doc["email"],
        "role": doc.get("role", "user"),
        "preferred_language": doc["preferred_language"],
        "created_at": doc["created_at"],
        "last_login_at": doc.get("last_login_at"),
        "login_count": int(doc.get("login_count", 1)),
    }


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Fetch a user document (including password_hash) by normalized email."""
    return get_database()["users"].find_one({"email": email})


def get_user_by_id(user_id: str) -> dict[str, Any] | None:
    """Fetch a safe user document by ObjectId string."""
    if not ObjectId.is_valid(user_id):
        return None
    return get_database()["users"].find_one(
        {"_id": ObjectId(user_id)},
        {"password_hash": 0},
    )


def create_user(
    *,
    full_name: str,
    email: str,
    password_hash: str,
    preferred_language: str,
    role: str = "user",
) -> dict[str, Any]:
    """Insert a new user document into `users` and return the created document."""
    now_iso = utc_now_iso()
    doc: dict[str, Any] = {
        "full_name": full_name,
        "email": email,
        "password_hash": password_hash,
        "role": role,
        "preferred_language": preferred_language,
        "created_at": now_iso,
        "last_login_at": now_iso,
        "login_count": 1,
    }
    result = get_database()["users"].insert_one(doc)
    doc["_id"] = result.inserted_id
    return doc


def update_last_login(user_id: str) -> tuple[str, int]:
    """Update `last_login_at` and increment `login_count` for a user."""
    now_iso = utc_now_iso()
    updated = get_database()["users"].find_one_and_update(
        {"_id": ObjectId(user_id)},
        {"$set": {"last_login_at": now_iso}, "$inc": {"login_count": 1}},
        return_document=True,
    )
    login_count = int(updated.get("login_count", 1)) if updated else 1
    return now_iso, login_count


def record_login_event(
    *,
    user_id: str,
    email: str,
    role: str = "user",
    event_type: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Store an account creation or login activity log in `login_history`."""
    get_database()["login_history"].insert_one(
        {
            "user_id": str(user_id),
            "email": email,
            "role": role,
            "event_type": event_type,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "timestamp": utc_now_iso(),
        }
    )


def list_users(limit: int = 100) -> list[dict[str, Any]]:
    """Return all registered accounts (without password hashes) newest first."""
    cursor = (
        get_database()["users"]
        .find({}, {"password_hash": 0})
        .sort("created_at", DESCENDING)
        .limit(limit)
    )
    return [serialize_user(doc) for doc in cursor]


def count_admins() -> int:
    """Return the count of accounts holding the admin role."""
    return int(get_database()["users"].count_documents({"role": "admin"}))


def update_user_role(user_id: str, role: str) -> dict[str, Any] | None:
    """Update a user's role by ObjectId string and return the updated safe profile."""
    if not ObjectId.is_valid(user_id):
        return None
    updated = get_database()["users"].find_one_and_update(
        {"_id": ObjectId(user_id)},
        {"$set": {"role": role}},
        projection={"password_hash": 0},
        return_document=True,
    )
    return serialize_user(updated) if updated else None


def update_user_language(user_id: str, preferred_language: str) -> dict[str, Any] | None:
    """Update a user's preferred tutor language by ObjectId string and return the safe profile."""
    if not ObjectId.is_valid(user_id):
        return None
    updated = get_database()["users"].find_one_and_update(
        {"_id": ObjectId(user_id)},
        {"$set": {"preferred_language": preferred_language}},
        projection={"password_hash": 0},
        return_document=True,
    )
    return serialize_user(updated) if updated else None


def list_login_history(limit: int = 50) -> list[dict[str, Any]]:
    """Return recent signup and login audit entries newest first."""
    cursor = (
        get_database()["login_history"]
        .find({})
        .sort("timestamp", DESCENDING)
        .limit(limit)
    )
    return [
        {
            "id": str(doc["_id"]),
            "user_id": str(doc["user_id"]),
            "email": doc["email"],
            "role": doc.get("role", "user"),
            "event_type": doc["event_type"],
            "ip_address": doc.get("ip_address"),
            "user_agent": doc.get("user_agent"),
            "timestamp": doc["timestamp"],
        }
        for doc in cursor
    ]


def revoke_token(*, jti: str, expires_at: int) -> None:
    """Persist a logged-out JWT ID with a TTL expiration timestamp."""
    expires_at_dt = datetime.fromtimestamp(expires_at, tz=timezone.utc)
    try:
        get_database()["revoked_tokens"].insert_one(
            {
                "jti": jti,
                "expires_at": expires_at,
                "expires_at_dt": expires_at_dt,
            }
        )
    except DuplicateKeyError:
        pass


def is_token_revoked(jti: str) -> bool:
    """Return True if the JWT ID has been explicitly revoked."""
    doc = get_database()["revoked_tokens"].find_one({"jti": jti}, {"_id": 1})
    return doc is not None


def record_token_usage(
    *,
    user_id: str,
    email: str,
    feature: str,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    total_tokens: int,
    estimated_cost_usd: float,
) -> None:
    """Persist token and cost usage for an AI request in `token_usage`."""
    get_database()["token_usage"].insert_one(
        {
            "user_id": str(user_id),
            "email": email,
            "feature": feature,
            "provider": provider,
            "model": model,
            "input_tokens": int(input_tokens),
            "output_tokens": int(output_tokens),
            "total_tokens": int(total_tokens),
            "estimated_cost_usd": float(estimated_cost_usd),
            "timestamp": utc_now_iso(),
        }
    )


def get_token_economics(user_id: str | None = None, limit: int = 25) -> dict[str, Any]:
    """Aggregate token counts, USD costs, and recent requests from `token_usage`."""
    filt: dict[str, Any] = {"user_id": str(user_id)} if user_id is not None else {}
    docs = list(
        get_database()["token_usage"]
        .find(filt)
        .sort("timestamp", DESCENDING)
        .limit(500)
    )

    total_input = 0
    total_output = 0
    total_tokens = 0
    total_cost = 0.0
    by_feature: dict[str, dict[str, Any]] = {}

    for doc in docs:
        in_t = int(doc.get("input_tokens", 0))
        out_t = int(doc.get("output_tokens", 0))
        tot_t = int(doc.get("total_tokens", in_t + out_t))
        cost = float(doc.get("estimated_cost_usd", 0.0))
        feat = str(doc.get("feature", "unknown"))

        total_input += in_t
        total_output += out_t
        total_tokens += tot_t
        total_cost += cost

        bucket = by_feature.setdefault(
            feat,
            {
                "requests": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
            },
        )
        bucket["requests"] += 1
        bucket["input_tokens"] += in_t
        bucket["output_tokens"] += out_t
        bucket["total_tokens"] += tot_t
        bucket["estimated_cost_usd"] = round(bucket["estimated_cost_usd"] + cost, 8)

    recent_usage = [
        {
            "id": str(doc["_id"]),
            "user_id": str(doc["user_id"]),
            "email": doc["email"],
            "feature": doc["feature"],
            "provider": doc["provider"],
            "model": doc["model"],
            "input_tokens": int(doc.get("input_tokens", 0)),
            "output_tokens": int(doc.get("output_tokens", 0)),
            "total_tokens": int(doc.get("total_tokens", 0)),
            "estimated_cost_usd": float(doc.get("estimated_cost_usd", 0.0)),
            "timestamp": doc["timestamp"],
        }
        for doc in docs[:limit]
    ]

    return {
        "total_requests": len(docs),
        "total_input_tokens": total_input,
        "total_output_tokens": total_output,
        "total_tokens": total_tokens,
        "total_estimated_cost_usd": round(total_cost, 8),
        "by_feature": by_feature,
        "recent_usage": recent_usage,
    }


def serialize_rag_document(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert a MongoDB `rag_documents` record into an API-friendly dictionary."""
    return {
        "document_id": str(doc["_id"]),
        "owner_id": str(doc["owner_id"]),
        "owner_email": doc["owner_email"],
        "scope": doc.get("scope", "private"),
        "title": doc["title"],
        "filename": doc["filename"],
        "mime_type": doc["mime_type"],
        "document_type": doc.get("document_type", "general"),
        "extraction_method": doc["extraction_method"],
        "page_count": int(doc.get("page_count", 1)),
        "char_count": int(doc.get("char_count", 0)),
        "estimated_tokens": int(doc.get("estimated_tokens", 0)),
        "extracted_text": doc.get("extracted_text", ""),
        "status": doc.get("status", "uploaded"),
        "chunk_count": int(doc.get("chunk_count", 0)),
        "created_at": doc["created_at"],
        "ingested_at": doc.get("ingested_at"),
    }


def create_rag_document(
    *,
    owner_id: str,
    owner_email: str,
    scope: str,
    title: str,
    filename: str,
    mime_type: str,
    file_size_bytes: int,
    document_type: str,
    extraction_method: str,
    page_count: int,
    extracted_text: str,
    estimated_tokens: int,
) -> dict[str, Any]:
    """Persist an uploaded banking document and its extracted text in `rag_documents`."""
    now_iso = utc_now_iso()
    doc: dict[str, Any] = {
        "owner_id": str(owner_id),
        "owner_email": owner_email,
        "scope": scope,
        "title": title,
        "filename": filename,
        "mime_type": mime_type,
        "file_size_bytes": int(file_size_bytes),
        "document_type": document_type,
        "extraction_method": extraction_method,
        "page_count": int(page_count),
        "char_count": len(extracted_text),
        "estimated_tokens": int(estimated_tokens),
        "extracted_text": extracted_text,
        "status": "uploaded",
        "chunk_count": 0,
        "created_at": now_iso,
        "ingested_at": None,
    }
    result = get_database()["rag_documents"].insert_one(doc)
    doc["_id"] = result.inserted_id
    return serialize_rag_document(doc)


def get_rag_document_by_id(document_id: str) -> dict[str, Any] | None:
    """Fetch a RAG document record by ObjectId string."""
    if not ObjectId.is_valid(document_id):
        return None
    doc = get_database()["rag_documents"].find_one({"_id": ObjectId(document_id)})
    return serialize_rag_document(doc) if doc else None


def list_rag_documents_for_ingestion(
    *,
    user_id: str,
    role: str,
    reingest: bool = False,
) -> list[dict[str, Any]]:
    """Return documents eligible for ingestion by the acting user or admin."""
    if role == "admin":
        filt: dict[str, Any] = {} if reingest else {"status": "uploaded"}
    else:
        filt = {"owner_id": str(user_id)}
        if not reingest:
            filt["status"] = "uploaded"

    cursor = get_database()["rag_documents"].find(filt).sort("created_at", DESCENDING).limit(100)
    return [serialize_rag_document(doc) for doc in cursor]


def replace_rag_chunks(
    *,
    document_id: str,
    chunks: list[dict[str, Any]],
) -> None:
    """Replace all indexed chunks for `document_id` in `rag_chunks`."""
    col = get_database()["rag_chunks"]
    col.delete_many({"document_id": str(document_id)})
    if chunks:
        col.insert_many(chunks)


def mark_rag_document_ingested(
    *,
    document_id: str,
    chunk_count: int,
    embedding_model: str,
    embedding_source: str,
) -> dict[str, Any] | None:
    """Update a RAG document status to `ingested` with chunk and embedding metadata."""
    if not ObjectId.is_valid(document_id):
        return None
    updated = get_database()["rag_documents"].find_one_and_update(
        {"_id": ObjectId(document_id)},
        {
            "$set": {
                "status": "ingested",
                "chunk_count": int(chunk_count),
                "embedding_model": embedding_model,
                "embedding_source": embedding_source,
                "ingested_at": utc_now_iso(),
            }
        },
        return_document=True,
    )
    return serialize_rag_document(updated) if updated else None


def list_rag_chunks_for_query(
    *,
    user_id: str,
    role: str,
    document_ids: list[str] | None = None,
    document_type: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch accessible ingested chunks for RAG retrieval with RBAC scoping."""
    filt: dict[str, Any] = {}
    if document_type:
        filt["document_type"] = document_type

    if document_ids:
        filt["document_id"] = {"$in": [str(did) for did in document_ids]}
    elif role != "admin":
        filt["$or"] = [{"owner_id": str(user_id)}, {"scope": "global"}]

    docs = list(get_database()["rag_chunks"].find(filt).limit(2000))
    if role != "admin" and document_ids:
        docs = [
            d
            for d in docs
            if d.get("owner_id") == str(user_id) or d.get("scope") == "global"
        ]
    return docs
