"""Gemini AI & Vision Banking Tutor endpoints (Statements, Loans, UPI Safety, Voice & Document Images)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from pymongo.errors import PyMongoError

from controller.auth_controller import require_roles
from core.ai_client import AIConfigError, AIProviderError
from models.gemini_model import (
    DocumentCategory,
    DocumentImageResponse,
    ExplainRequest,
    ExplainResponse,
    LanguageCode,
    TokenEconomicsResponse,
    TokenizeRequest,
    TokenizeResponse,
    TutorTopic,
    VisionProvider,
    VoiceTutorResponse,
)
from service.gemini_service import (
    analyze_document_image,
    analyze_voice_question,
    count_prompt_tokens,
    explain_banking_question,
    read_token_economics,
    stream_banking_explanation,
)

router = APIRouter(prefix="/api/gemini", tags=["Gemini AI Banking Tutor"])

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_AUDIO_BYTES = 15 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
ALLOWED_AUDIO_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/webm",
    "video/webm",
    "audio/ogg",
    "audio/mp4",
    "audio/x-m4a",
    "audio/m4a",
}


def _map_ai_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, AIConfigError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    if isinstance(exc, AIProviderError):
        return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    if isinstance(exc, PyMongoError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection temporarily unavailable while logging token usage.",
        )
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post(
    "/ai",
    response_model=ExplainResponse,
    summary="Ai — Explain bank statements, loans, or UPI safety questions",
)
def ai(
    payload: ExplainRequest,
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> ExplainResponse:
    try:
        return explain_banking_question(payload, current_user)
    except (AIConfigError, AIProviderError, PyMongoError) as exc:
        raise _map_ai_exception(exc) from exc


@router.post(
    "/stream/ai",
    summary="Stream Ai — Real-time SSE Banking Tutor explanations",
)
def stream_ai(
    payload: ExplainRequest,
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> StreamingResponse:
    try:
        stream = stream_banking_explanation(payload, current_user)
    except (AIConfigError, AIProviderError, PyMongoError) as exc:
        raise _map_ai_exception(exc) from exc

    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/image",
    response_model=DocumentImageResponse,
    summary="Image — Analyze uploaded Statement, Loan, or UPI screenshot images",
)
async def image(
    file: UploadFile = File(...),
    document_type: DocumentCategory = Form(default="statement"),
    question: str = Form(default=""),
    language: LanguageCode = Form(default="en"),
    provider: VisionProvider = Form(default="gemini"),
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> DocumentImageResponse:
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type == "image/jpg":
        content_type = "image/jpeg"
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Please upload a PNG, JPG, or WEBP document image.",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image is empty.")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image size exceeds the 10 MB limit.",
        )

    try:
        return analyze_document_image(
            user=current_user,
            filename=file.filename or "document.png",
            mime_type=content_type,
            image_bytes=raw_bytes,
            document_type=document_type,
            question=question,
            language=language,
            provider=provider,
        )
    except (AIConfigError, AIProviderError, PyMongoError) as exc:
        raise _map_ai_exception(exc) from exc


@router.post(
    "/voice",
    response_model=VoiceTutorResponse,
    summary="Voice — Transcribe and explain spoken banking questions",
)
async def voice(
    audio: UploadFile = File(...),
    topic: TutorTopic = Form(default="general"),
    language: LanguageCode = Form(default="en"),
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> VoiceTutorResponse:
    content_type = (audio.content_type or "").split(";")[0].strip().lower()
    if content_type == "video/webm":
        content_type = "audio/webm"
    if content_type == "audio/mp3":
        content_type = "audio/mpeg"
    if content_type not in ALLOWED_AUDIO_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Please record or upload a WAV, MP3, WEBM, OGG, or M4A audio clip.",
        )

    raw_bytes = await audio.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded audio clip is empty.")
    if len(raw_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Audio clip exceeds the 15 MB limit.",
        )

    try:
        return analyze_voice_question(
            user=current_user,
            mime_type=content_type,
            audio_bytes=raw_bytes,
            topic=topic,
            language=language,
        )
    except (AIConfigError, AIProviderError, PyMongoError) as exc:
        raise _map_ai_exception(exc) from exc


@router.post(
    "/tokenize",
    response_model=TokenizeResponse,
    summary="Tokenize — Count tokens and estimate context window usage",
)
def tokenize(
    payload: TokenizeRequest,
    _: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> TokenizeResponse:
    return count_prompt_tokens(payload)


@router.get(
    "/tokenEconomics",
    response_model=TokenEconomicsResponse,
    summary="Tokeneconomics — View token usage & USD cost breakdown",
)
def token_economics(
    scope: Literal["me", "all"] = Query(default="me"),
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> TokenEconomicsResponse:
    if scope == "all" and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admin accounts can view platform-wide token economics.",
        )
    try:
        return read_token_economics(user=current_user, scope=scope)
    except PyMongoError as exc:
        raise _map_ai_exception(exc) from exc
