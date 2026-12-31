"""Module 2 Transformer Architecture blueprint & interactive forward-pass inspection endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from controller.auth_controller import require_roles
from models.transformer_model import (
    TransformerArchitectureResponse,
    TransformerInspectRequest,
    TransformerInspectResponse,
)
from service.transformer_service import (
    get_transformer_architecture_spec,
    inspect_transformer_forward_pass,
)

router = APIRouter(prefix="/transformer", tags=["Transformer Architecture"])


@router.get(
    "/architecture",
    response_model=TransformerArchitectureResponse,
    summary="Return Transformer architecture stages and Money-Smart Banking Tutor model mappings",
)
def architecture(
    _: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> TransformerArchitectureResponse:
    return get_transformer_architecture_spec()


@router.post(
    "/inspect",
    response_model=TransformerInspectResponse,
    summary="Run a live from-scratch Transformer forward pass on banking text",
)
def inspect(
    payload: TransformerInspectRequest,
    _: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> TransformerInspectResponse:
    return inspect_transformer_forward_pass(payload)
