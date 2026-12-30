"""Admin-only RBAC endpoints for user management and authentication audit logs."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import PyMongoError

from controller.auth_controller import require_roles
from models.auth_model import AdminOverviewResponse, UpdateUserRoleRequest, UserResponse
from service.auth_service import (
    ForbiddenError,
    NotFoundError,
    get_admin_overview,
    update_account_role,
)

router = APIRouter(prefix="/api/admin", tags=["Admin RBAC"])


@router.get(
    "/overview",
    response_model=AdminOverviewResponse,
    summary="View user accounts, role counts, and login audit trail (Admin only)",
)
def admin_overview(
    _: dict[str, Any] = Depends(require_roles("admin")),
) -> AdminOverviewResponse:
    try:
        return get_admin_overview()
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB Atlas connection is temporarily unavailable.",
        ) from exc


@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
    summary="Promote or demote a user role between 'user' and 'admin' (Admin only)",
)
def change_user_role(
    user_id: str,
    payload: UpdateUserRoleRequest,
    acting_admin: dict[str, Any] = Depends(require_roles("admin")),
) -> UserResponse:
    try:
        return update_account_role(
            target_user_id=user_id,
            new_role=payload.role,
            acting_admin_id=acting_admin["id"],
        )
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ForbiddenError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB Atlas connection is temporarily unavailable.",
        ) from exc
