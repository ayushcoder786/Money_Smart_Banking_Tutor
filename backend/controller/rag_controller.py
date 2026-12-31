"""RAG Implementation endpoints for Money-Smart Banking Tutor."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile, status
from pymongo.errors import PyMongoError

from controller.auth_controller import require_roles
from core.ai_client import AIConfigError, AIProviderError
from models.gemini_model import DocumentCategory, VisionProvider
from models.rag_model import (
    DocumentIngestionRequest,
    DocumentIngestionResponse,
    DocumentUploadResponse,
    RagQueryRequest,
    RagResponse,
    RagScope,
)
from service.rag_service import (
    RagForbiddenError,
    RagNotFoundError,
    RagUnprocessableError,
    RagValidationError,
    ingest_banking_documents,
    query_banking_rag,
    upload_banking_document,
)

router = APIRouter(prefix="/rag", tags=["RAG Implementation"])

MAX_RAG_FILE_BYTES = 15 * 1024 * 1024


def _map_rag_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, RagValidationError):
        return HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(exc),
        )
    if isinstance(exc, RagForbiddenError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, RagNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, RagUnprocessableError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    if isinstance(exc, AIConfigError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    if isinstance(exc, AIProviderError):
        return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    if isinstance(exc, PyMongoError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB Atlas connection temporarily unavailable during RAG operation.",
        )
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post(
    "/documentupload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Documentupload",
    description=(
        "Upload a banking document (PDF, TXT, MD, CSV, JSON, or PNG/JPG/WEBP screenshot of a "
        "bank statement, loan sheet, or UPI request), extract its text, and store it for ingestion."
    ),
)
async def documentupload(
    file: UploadFile = File(...),
    document_type: DocumentCategory = Form(default="statement"),
    title: str = Form(default=""),
    scope: RagScope = Form(default="private"),
    vision_provider: VisionProvider = Form(default="gemini"),
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> DocumentUploadResponse:
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded document file is empty.",
        )
    if len(raw_bytes) > MAX_RAG_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Uploaded document exceeds the 15 MB limit.",
        )

    try:
        return upload_banking_document(
            user=current_user,
            filename=file.filename or "banking-document.txt",
            content_type=file.content_type,
            raw_bytes=raw_bytes,
            document_type=document_type,
            title=title,
            scope=scope,
            vision_provider=vision_provider,
        )
    except (
        RagValidationError,
        RagForbiddenError,
        RagUnprocessableError,
        AIConfigError,
        AIProviderError,
        PyMongoError,
    ) as exc:
        raise _map_rag_exception(exc) from exc


@router.post(
    "/documentingestion",
    response_model=DocumentIngestionResponse,
    summary="Documentingestion",
    description=(
        "Chunk uploaded banking documents, generate Gemini embeddings (with local fallback when "
        "offline), and persist searchable vectors in MongoDB Atlas (`rag_chunks`)."
    ),
)
def documentingestion(
    payload: DocumentIngestionRequest = Body(default_factory=DocumentIngestionRequest),
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> DocumentIngestionResponse:
    try:
        return ingest_banking_documents(payload, current_user)
    except (
        RagNotFoundError,
        RagForbiddenError,
        RagUnprocessableError,
        AIConfigError,
        AIProviderError,
        PyMongoError,
    ) as exc:
        raise _map_rag_exception(exc) from exc


@router.post(
    "/rag",
    response_model=RagResponse,
    summary="Ragresponse",
    description=(
        "Retrieve the top matching banking document chunks from MongoDB Atlas and generate a "
        "grounded, citation-backed Money-Smart Banking Tutor response in the selected Indian language or English."
    ),
)
def ragresponse(
    payload: RagQueryRequest,
    current_user: dict[str, Any] = Depends(require_roles("user", "admin")),
) -> RagResponse:
    try:
        return query_banking_rag(payload, current_user)
    except (
        RagNotFoundError,
        RagForbiddenError,
        AIConfigError,
        AIProviderError,
        PyMongoError,
    ) as exc:
        raise _map_rag_exception(exc) from exc
