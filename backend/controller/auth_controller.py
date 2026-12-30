"""JWT authentication HTTP endpoints: signup, login, profile, and logout."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.errors import PyMongoError

from models.auth_model import (
    AuthResponse,
    LoginRequest,
    MessageResponse,
    SignupRequest,
    UserResponse,
)
from service.auth_service import (
    AuthenticatedSession,
    AuthenticationError,
    ConflictError,
    authenticate_user,
    register_user,
    revoke_session,
    verify_bearer_session,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _db_unavailable(exc: PyMongoError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="MongoDB Atlas connection is temporarily unavailable. Check your URI and Network Access settings.",
    )


def get_current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedSession:
    """Extract and validate the Bearer JWT from the Authorization header."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise _unauthorized("Authentication credentials were not provided.")

    try:
        return verify_bearer_session(credentials.credentials)
    except AuthenticationError as exc:
        raise _unauthorized(str(exc)) from exc
    except PyMongoError as exc:
        raise _db_unavailable(exc) from exc


def get_current_user(
    session: AuthenticatedSession = Depends(get_current_session),
) -> dict[str, Any]:
    """Dependency returning the authenticated learner profile."""
    return session.user


@router.post(
    "/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new learner account and issue a JWT access token",
)
def signup(payload: SignupRequest, request: Request) -> AuthResponse:
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    try:
        return register_user(payload, ip_address=ip_address, user_agent=user_agent)
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except PyMongoError as exc:
        raise _db_unavailable(exc) from exc


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Verify credentials and issue a JWT access token",
)
def login(payload: LoginRequest, request: Request) -> AuthResponse:
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    try:
        return authenticate_user(payload, ip_address=ip_address, user_agent=user_agent)
    except AuthenticationError as exc:
        raise _unauthorized(str(exc)) from exc
    except PyMongoError as exc:
        raise _db_unavailable(exc) from exc


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Return the authenticated learner profile",
)
def read_current_user(current_user: dict[str, Any] = Depends(get_current_user)) -> UserResponse:
    return UserResponse(**current_user)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke the active JWT access token",
)
def logout(session: AuthenticatedSession = Depends(get_current_session)) -> MessageResponse:
    try:
        return revoke_session(session)
    except PyMongoError as exc:
        raise _db_unavailable(exc) from exc
