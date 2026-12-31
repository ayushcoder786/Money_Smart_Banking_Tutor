"""Learner/User role endpoints accessible to authenticated Users and Admins."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import PyMongoError

from controller.auth_controller import require_roles
from database.mongodb import update_user_language
from models.auth_model import UpdateLanguageRequest, UserResponse

router = APIRouter(prefix="/api/user", tags=["User Workspace"])


@router.get(
    "/workspace",
    summary="Return role-aware Banking Tutor workspace permissions",
)
def user_workspace(
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> dict[str, Any]:
    role = current_user.get("role", "user")
    return {
        "role": role,
        "permissions": (
            ["learner_workspace", "admin_user_management", "admin_audit_logs", "ai_diagnostics"]
            if role == "admin"
            else ["learner_workspace"]
        ),
        "user": {
            "id": current_user["id"],
            "full_name": current_user["full_name"],
            "email": current_user["email"],
            "preferred_language": current_user["preferred_language"],
        },
    }


@router.patch(
    "/language",
    response_model=UserResponse,
    summary="Update preferred Banking Tutor language across English, Hindi, Hinglish, and Indian state languages",
)
def change_preferred_language(
    payload: UpdateLanguageRequest,
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> UserResponse:
    try:
        updated = update_user_language(current_user["id"], payload.preferred_language)
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB Atlas connection is temporarily unavailable.",
        ) from exc

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account was not found.",
        )
    return UserResponse(**updated)
