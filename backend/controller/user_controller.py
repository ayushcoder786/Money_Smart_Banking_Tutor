"""Learner/User role endpoints accessible to authenticated Users and Admins."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from controller.auth_controller import require_roles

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
