"""Request and response schemas for authentication and role-based access control."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from core.languages import SUPPORTED_LANGUAGES, normalize_language_code

SUPPORTED_ROLES = {"user", "admin"}
RoleType = Literal["user", "admin"]


class SignupRequest(BaseModel):
    """Payload for creating a new Money-Smart Banking Tutor account."""

    full_name: str = Field(..., min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    preferred_language: str = Field(default="en")
    role: RoleType = Field(default="user")
    admin_invite_code: str | None = Field(default=None, max_length=128)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be 72 bytes or fewer.")
        if not any(ch.isalpha() for ch in value):
            raise ValueError("Password must include at least one letter.")
        if not any(ch.isdigit() for ch in value):
            raise ValueError("Password must include at least one number.")
        return value

    @field_validator("preferred_language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        return normalize_language_code(value)

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, value: object) -> str:
        if value is None:
            return "user"
        normalized = str(value).strip().lower()
        if normalized not in SUPPORTED_ROLES:
            raise ValueError("Role must be either 'user' or 'admin'.")
        return normalized


class LoginRequest(BaseModel):
    """Payload for signing in with email and password."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UpdateUserRoleRequest(BaseModel):
    """Payload used by an Admin to update a user's role."""

    role: RoleType

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, value: object) -> str:
        normalized = str(value).strip().lower()
        if normalized not in SUPPORTED_ROLES:
            raise ValueError("Role must be either 'user' or 'admin'.")
        return normalized


class UpdateLanguageRequest(BaseModel):
    """Payload used by an authenticated learner/admin to change preferred tutor language."""

    preferred_language: str

    @field_validator("preferred_language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        return normalize_language_code(value)


class UserResponse(BaseModel):
    """Public learner/admin profile returned to authenticated clients."""

    id: str
    full_name: str
    email: EmailStr
    role: RoleType = "user"
    preferred_language: str
    created_at: str
    last_login_at: str | None = None
    login_count: int = 1


class AuthResponse(BaseModel):
    """JWT authentication payload returned on successful login or signup."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class MessageResponse(BaseModel):
    """Simple status message payload."""

    message: str


class LoginHistoryItem(BaseModel):
    """Audit log entry for account creation or login activity."""

    id: str
    user_id: str
    email: EmailStr
    role: RoleType = "user"
    event_type: str
    ip_address: str | None = None
    user_agent: str | None = None
    timestamp: str


class AdminSummary(BaseModel):
    """Role counts displayed on the Admin RBAC overview."""

    total_users: int
    admin_count: int
    user_count: int


class AdminOverviewResponse(BaseModel):
    """Admin-only overview containing user roster and authentication audit trail."""

    summary: AdminSummary
    users: list[UserResponse]
    login_history: list[LoginHistoryItem]
