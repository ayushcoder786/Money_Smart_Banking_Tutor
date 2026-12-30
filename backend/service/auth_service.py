"""Authentication service handling registration, login, JWT verification, and logout."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pymongo.errors import DuplicateKeyError

from core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from database.mongodb import (
    create_user,
    get_user_by_email,
    get_user_by_id,
    is_token_revoked,
    record_login_event,
    revoke_token,
    serialize_user,
    update_last_login,
)
from models.auth_model import (
    AuthResponse,
    LoginRequest,
    MessageResponse,
    SignupRequest,
    UserResponse,
)


class ConflictError(Exception):
    """Raised when registering an email that already exists."""


class AuthenticationError(Exception):
    """Raised when credentials or JWT tokens fail verification."""


@dataclass(frozen=True)
class AuthenticatedSession:
    """Validated user record paired with its decoded JWT claims."""

    user: dict[str, Any]
    claims: dict[str, Any]


def _build_auth_response(user_dict: dict[str, Any]) -> AuthResponse:
    token, expires_in = create_access_token(
        user_id=user_dict["id"],
        email=user_dict["email"],
        full_name=user_dict["full_name"],
    )
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in,
        user=UserResponse(**user_dict),
    )


def register_user(
    payload: SignupRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthResponse:
    """Register a new learner account in MongoDB Atlas and issue a JWT."""
    password_hash = hash_password(payload.password)

    if get_user_by_email(payload.email) is not None:
        raise ConflictError("An account with this email address already exists.")

    try:
        user_doc = create_user(
            full_name=payload.full_name,
            email=payload.email,
            password_hash=password_hash,
            preferred_language=payload.preferred_language,
        )
    except DuplicateKeyError as exc:
        raise ConflictError("An account with this email address already exists.") from exc

    user_dict = serialize_user(user_doc)
    record_login_event(
        user_id=user_dict["id"],
        email=user_dict["email"],
        event_type="signup",
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return _build_auth_response(user_dict)


def authenticate_user(
    payload: LoginRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthResponse:
    """Verify credentials against MongoDB, record the login event, and issue a JWT."""
    user_doc = get_user_by_email(payload.email)
    if user_doc is None or not verify_password(payload.password, user_doc["password_hash"]):
        raise AuthenticationError("Invalid email or password.")

    user_id = str(user_doc["_id"])
    last_login_at, login_count = update_last_login(user_id)
    user_dict = serialize_user(user_doc)
    user_dict["last_login_at"] = last_login_at
    user_dict["login_count"] = login_count

    record_login_event(
        user_id=user_id,
        email=user_dict["email"],
        event_type="login",
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return _build_auth_response(user_dict)


def verify_bearer_session(token: str) -> AuthenticatedSession:
    """Validate a Bearer JWT, confirm it is not revoked, and load the active user."""
    try:
        claims = decode_access_token(token)
    except TokenError as exc:
        raise AuthenticationError(str(exc)) from exc

    user_id = claims.get("sub")
    if not isinstance(user_id, str) or not user_id.strip():
        raise AuthenticationError("Invalid authentication token.")

    jti = str(claims.get("jti", ""))
    if is_token_revoked(jti):
        raise AuthenticationError("This session has been logged out. Please sign in again.")

    user_doc = get_user_by_id(user_id)
    if user_doc is None:
        raise AuthenticationError("User account no longer exists.")

    return AuthenticatedSession(user=serialize_user(user_doc), claims=claims)


def revoke_session(session: AuthenticatedSession) -> MessageResponse:
    """Revoke the active JWT ID so it cannot be reused."""
    revoke_token(
        jti=str(session.claims["jti"]),
        expires_at=int(session.claims["exp"]),
    )
    return MessageResponse(message="Logged out successfully.")
