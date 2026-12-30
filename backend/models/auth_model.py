"""Request and response schemas for authentication endpoints."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator

SUPPORTED_LANGUAGES = {"en", "hi", "hinglish"}


class SignupRequest(BaseModel):
    """Payload for creating a new Money-Smart Banking Tutor account."""

    full_name: str = Field(..., min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    preferred_language: str = Field(default="en")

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
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_LANGUAGES:
            allowed = ", ".join(sorted(SUPPORTED_LANGUAGES))
            raise ValueError(f"Preferred language must be one of: {allowed}.")
        return normalized


class LoginRequest(BaseModel):
    """Payload for signing in with email and password."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserResponse(BaseModel):
    """Public learner profile returned to authenticated clients."""

    id: str
    full_name: str
    email: EmailStr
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
