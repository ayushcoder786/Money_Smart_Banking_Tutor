"""Authentication and role-based access service."""

from __future__ import annotations

import hmac
from dataclasses import dataclass
from typing import Any

from pymongo.errors import DuplicateKeyError

from core.config import get_settings
from core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from database.mongodb import (
    count_admins,
    create_user,
    get_user_by_email,
    get_user_by_id,
    is_token_revoked,
    list_login_history,
    list_users,
    record_login_event,
    revoke_token,
    serialize_user,
    update_last_login,
    update_user_role,
)
from models.auth_model import (
    AdminOverviewResponse,
    AdminSummary,
    AuthResponse,
    LoginHistoryItem,
    LoginRequest,
    MessageResponse,
    SignupRequest,
    UserResponse,
)


class ConflictError(Exception):
    """Raised when registering an email that already exists."""


class AuthenticationError(Exception):
    """Raised when credentials or JWT tokens fail verification."""


class ForbiddenError(Exception):
    """Raised when an action violates role-based access control rules."""


class NotFoundError(Exception):
    """Raised when a target resource does not exist."""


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
        role=user_dict.get("role", "user"),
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
    """Register a new account (`user` by default; `admin` requires invite code) and issue JWT."""
    settings = get_settings()
    if payload.role == "admin":
        expected_code = settings.admin_invite_code
        provided_code = (payload.admin_invite_code or "").strip()
        if not expected_code or not hmac.compare_digest(provided_code, expected_code):
            raise ForbiddenError("Admin registration requires a valid admin invite code.")

    password_hash = hash_password(payload.password)

    if get_user_by_email(payload.email) is not None:
        raise ConflictError("An account with this email address already exists.")

    try:
        user_doc = create_user(
            full_name=payload.full_name,
            email=payload.email,
            password_hash=password_hash,
            preferred_language=payload.preferred_language,
            role=payload.role,
        )
    except DuplicateKeyError as exc:
        raise ConflictError("An account with this email address already exists.") from exc

    user_dict = serialize_user(user_doc)
    record_login_event(
        user_id=user_dict["id"],
        email=user_dict["email"],
        role=user_dict["role"],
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
    """Verify credentials against MongoDB, record the login event, and issue a role-bearing JWT."""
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
        role=user_dict["role"],
        event_type="login",
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return _build_auth_response(user_dict)


def verify_bearer_session(token: str) -> AuthenticatedSession:
    """Validate a Bearer JWT, confirm it is not revoked, and load the authoritative user role."""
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


def get_admin_overview() -> AdminOverviewResponse:
    """Load user roster, role counts, and recent authentication history for Admins."""
    users = list_users(limit=100)
    history = list_login_history(limit=50)
    admin_count = sum(1 for u in users if u["role"] == "admin")
    user_count = sum(1 for u in users if u["role"] == "user")
    return AdminOverviewResponse(
        summary=AdminSummary(
            total_users=len(users),
            admin_count=admin_count,
            user_count=user_count,
        ),
        users=[UserResponse(**u) for u in users],
        login_history=[LoginHistoryItem(**item) for item in history],
    )


def update_account_role(
    *,
    target_user_id: str,
    new_role: str,
    acting_admin_id: str,
) -> UserResponse:
    """Promote or demote a user role while guarding against locking out the last admin."""
    target_doc = get_user_by_id(target_user_id)
    if target_doc is None:
        raise NotFoundError("Target user account was not found.")

    if target_user_id == acting_admin_id and new_role != "admin":
        raise ForbiddenError("You cannot demote your own active admin account.")

    current_role = target_doc.get("role", "user")
    if current_role == "admin" and new_role != "admin" and count_admins() <= 1:
        raise ForbiddenError("Cannot demote the last remaining admin account.")

    updated = update_user_role(target_user_id, new_role)
    if updated is None:
        raise NotFoundError("Target user account was not found.")

    return UserResponse(**updated)
