"""Local AI Ollama Service endpoints (`qwen3-vl:2b-instruct` text, vision, and local RAG)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pymongo.errors import PyMongoError

from controller.auth_controller import require_roles
from core.ai_client import AIConfigError, AIProviderError
from models.gemini_model import DocumentCategory, LanguageCode, TutorTopic
from models.ollama_model import OllamaGenerateResponse
from service.ollama_service import generate_local_ollama_response
from service.rag_service import RagForbiddenError, RagNotFoundError

router = APIRouter(prefix="/ollama", tags=["Ollama Service"])

MAX_OLLAMA_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def _map_ollama_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, RagForbiddenError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, RagNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, AIConfigError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    if isinstance(exc, AIProviderError):
        return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    if isinstance(exc, PyMongoError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection temporarily unavailable while logging local AI usage.",
        )
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post(
    "/generate",
    response_model=OllamaGenerateResponse,
    summary="Generateresponse",
    description=(
        "Generate local Money-Smart Banking Tutor responses offline using Ollama "
        "(`qwen3-vl:2b-instruct`). Supports plain banking questions, optional document image "
        "uploads (statements, loans, UPI screenshots), and optional grounding against ingested RAG chunks."
    ),
)
async def generateresponse(
    prompt: str = Form(default=""),
    topic: TutorTopic = Form(default="general"),
    document_type: DocumentCategory = Form(default="statement"),
    language: LanguageCode = Form(default="en"),
    use_rag: bool = Form(default=False),
    top_k: int = Form(default=4, ge=1, le=10),
    temperature: float = Form(default=0.3, ge=0.0, le=1.0),
    file: UploadFile | None = File(default=None),
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> OllamaGenerateResponse:
    image_bytes: bytes | None = None
    filename: str | None = None

    if file is not None and bool(file.filename):
        filename = file.filename
        ext = Path(filename).suffix.lower()
        content_type = (file.content_type or "").split(";")[0].strip().lower()
        if content_type not in ALLOWED_IMAGE_TYPES and ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Please upload a PNG, JPG, or WEBP document image for local vision analysis.",
            )
        image_bytes = await file.read()
        if not image_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded image is empty.",
            )
        if len(image_bytes) > MAX_OLLAMA_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Image size exceeds the 10 MB limit.",
            )

    if not prompt.strip() and not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please enter a banking question or upload a statement, loan, or UPI screenshot.",
        )

    try:
        return generate_local_ollama_response(
            user=current_user,
            prompt=prompt,
            topic=topic,
            document_type=document_type,
            language=language,
            use_rag=use_rag,
            top_k=top_k,
            temperature=temperature,
            image_bytes=image_bytes,
            filename=filename,
        )
    except (
        RagForbiddenError,
        RagNotFoundError,
        AIConfigError,
        AIProviderError,
        PyMongoError,
    ) as exc:
        raise _map_ollama_exception(exc) from exc
