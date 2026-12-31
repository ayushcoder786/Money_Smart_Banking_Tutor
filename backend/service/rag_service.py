"""Money-Smart Banking Tutor RAG service: Upload -> Chunk & Embed -> Grounded Retrieval."""

from __future__ import annotations

import base64
import io
import json
import re
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from core.ai_client import (
    cosine_similarity,
    estimate_local_tokens,
    estimate_token_cost_usd,
    gemini_embed_query,
    gemini_embed_texts,
    gemini_generate_content,
    local_hash_embedding,
    ollama_analyze_image,
)
from core.config import get_settings
from core.languages import LANGUAGE_DIRECTIVES
from database.mongodb import (
    create_rag_document,
    get_rag_document_by_id,
    list_rag_chunks_for_query,
    list_rag_documents_for_ingestion,
    mark_rag_document_ingested,
    record_token_usage,
    replace_rag_chunks,
    utc_now_iso,
)
from models.gemini_model import (
    DocumentCategory,
    LanguageCode,
    TokenUsageMetrics,
    VisionProvider,
)
from models.rag_model import (
    DocumentIngestionRequest,
    DocumentIngestionResponse,
    DocumentUploadResponse,
    EmbeddingSource,
    IngestedDocumentSummary,
    RagQueryRequest,
    RagResponse,
    RagScope,
    RagSourceChunk,
)
from service.gemini_service import (
    DOCUMENT_INSTRUCTIONS,
    TOPIC_INSTRUCTIONS,
)

TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
TEXT_MIME_TYPES = {
    "text/plain",
    "text/markdown",
    "text/csv",
    "application/csv",
    "application/json",
    "text/json",
}
IMAGE_MIME_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
PDF_MIME_TYPES = {"application/pdf", "application/x-pdf"}


class RagValidationError(Exception):
    """Raised when uploaded document format or parameters are invalid."""


class RagForbiddenError(Exception):
    """Raised when a user lacks permission for a RAG scope or document."""


class RagNotFoundError(Exception):
    """Raised when requested RAG documents or ingested chunks do not exist."""


class RagUnprocessableError(Exception):
    """Raised when no readable banking text can be extracted from a document."""


def _record_rag_usage(
    *,
    user: dict[str, Any],
    feature: str,
    provider: str,
    model: str,
    usage: dict[str, int],
) -> float:
    cost = (
        estimate_token_cost_usd(usage["input_tokens"], usage["output_tokens"])
        if provider == "gemini"
        else 0.0
    )
    record_token_usage(
        user_id=user["id"],
        email=user["email"],
        feature=feature,
        provider=provider,
        model=model,
        input_tokens=usage["input_tokens"],
        output_tokens=usage["output_tokens"],
        total_tokens=usage["total_tokens"],
        estimated_cost_usd=cost,
    )
    return cost


def _normalize_mime_and_kind(filename: str, content_type: str | None) -> tuple[str, str]:
    ext = Path(filename or "").suffix.lower()
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime == "image/jpg":
        mime = "image/jpeg"

    if mime in PDF_MIME_TYPES or ext == ".pdf":
        return "application/pdf", "pdf"
    if mime in IMAGE_MIME_TYPES or ext in IMAGE_EXTENSIONS:
        if mime not in IMAGE_MIME_TYPES:
            ext_map = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
            }
            mime = ext_map[ext]
        return mime, "image"
    if mime in TEXT_MIME_TYPES or ext in TEXT_EXTENSIONS:
        if not mime or mime == "application/octet-stream":
            ext_mime = {
                ".txt": "text/plain",
                ".md": "text/markdown",
                ".csv": "text/csv",
                ".json": "application/json",
            }
            mime = ext_mime.get(ext, "text/plain")
        return mime, "text"

    raise RagValidationError(
        "Unsupported file type. Upload a PDF, TXT, MD, CSV, JSON, PNG, JPG, or WEBP banking document."
    )


def _decode_text_bytes(raw_bytes: bytes, mime_type: str, filename: str) -> str:
    try:
        decoded = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        decoded = raw_bytes.decode("latin-1", errors="replace")

    if mime_type == "application/json" or filename.lower().endswith(".json"):
        try:
            parsed = json.loads(decoded)
            return json.dumps(parsed, indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            pass
    return decoded


def _extract_pdf_text(
    *,
    raw_bytes: bytes,
    user: dict[str, Any],
    document_type: DocumentCategory,
) -> tuple[str, str, int]:
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise RagUnprocessableError(f"Could not read PDF file: {exc}") from exc

    page_texts: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = (page.extract_text() or "").strip()
        if extracted:
            page_texts.append(f"[Page {idx}]\n{extracted}")

    combined = "\n\n".join(page_texts).strip()
    page_count = max(1, len(reader.pages))
    if len(combined) >= 30:
        return combined, "pypdf", page_count

    settings = get_settings()
    if settings.is_gemini_configured:
        doc_hint = DOCUMENT_INSTRUCTIONS.get(document_type, DOCUMENT_INSTRUCTIONS["general"])
        b64_pdf = base64.b64encode(raw_bytes).decode("ascii")
        ocr_text, usage, model = gemini_generate_content(
            system_instruction=(
                "Extract all readable text, transaction tables, charges, interest terms, and figures "
                "faithfully from this banking PDF without inventing data.\n"
                f"{doc_hint}"
            ),
            parts=[
                {"text": "Transcribe and structure all readable text from this PDF document."},
                {"inlineData": {"mimeType": "application/pdf", "data": b64_pdf}},
            ],
        )
        _record_rag_usage(
            user=user,
            feature="rag_pdf_ocr",
            provider="gemini",
            model=model,
            usage=usage,
        )
        return ocr_text.strip(), "gemini_pdf", page_count

    return combined, "pypdf", page_count


def _extract_image_text(
    *,
    raw_bytes: bytes,
    mime_type: str,
    user: dict[str, Any],
    document_type: DocumentCategory,
    vision_provider: VisionProvider,
) -> tuple[str, str]:
    doc_hint = DOCUMENT_INSTRUCTIONS.get(document_type, DOCUMENT_INSTRUCTIONS["general"])
    system_prompt = (
        "Extract every readable line, transaction entry, amount, date, fee, interest rate, "
        "and UPI VPA/warning verbatim from this banking document image for knowledge indexing. "
        "Mask full 12+ digit account numbers if shown.\n"
        f"{doc_hint}"
    )
    prompt = "Extract all readable banking details and structured text from this document image."

    if vision_provider == "ollama":
        extracted, usage, model = ollama_analyze_image(
            system_instruction=system_prompt,
            prompt=prompt,
            image_bytes=raw_bytes,
        )
        method = "ollama_vision"
    else:
        b64_img = base64.b64encode(raw_bytes).decode("ascii")
        extracted, usage, model = gemini_generate_content(
            system_instruction=system_prompt,
            parts=[
                {"text": prompt},
                {"inlineData": {"mimeType": mime_type, "data": b64_img}},
            ],
        )
        method = "gemini_vision"

    _record_rag_usage(
        user=user,
        feature="rag_image_ocr",
        provider=vision_provider,
        model=model,
        usage=usage,
    )
    return extracted.strip(), method


def _clean_extracted_text(text: str) -> str:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def upload_banking_document(
    *,
    user: dict[str, Any],
    filename: str,
    content_type: str | None,
    raw_bytes: bytes,
    document_type: DocumentCategory,
    title: str,
    scope: RagScope,
    vision_provider: VisionProvider,
) -> DocumentUploadResponse:
    """Extract text from an uploaded banking file and store it for ingestion."""
    if scope == "global" and str(user.get("role", "user")).lower() != "admin":
        raise RagForbiddenError("Only Admin accounts can upload global banking knowledge documents.")

    mime_type, file_kind = _normalize_mime_and_kind(filename, content_type)
    page_count = 1
    if file_kind == "text":
        extracted = _decode_text_bytes(raw_bytes, mime_type, filename)
        extraction_method = "utf8_text"
    elif file_kind == "pdf":
        extracted, extraction_method, page_count = _extract_pdf_text(
            raw_bytes=raw_bytes,
            user=user,
            document_type=document_type,
        )
    else:
        extracted, extraction_method = _extract_image_text(
            raw_bytes=raw_bytes,
            mime_type=mime_type,
            user=user,
            document_type=document_type,
            vision_provider=vision_provider,
        )

    cleaned_text = _clean_extracted_text(extracted)
    if len(cleaned_text) < 10:
        raise RagUnprocessableError(
            "No readable banking text could be extracted from the uploaded file."
        )

    clean_title = " ".join(title.split()).strip() or Path(filename or "banking-document").stem
    est_tokens = estimate_local_tokens(cleaned_text)
    saved = create_rag_document(
        owner_id=user["id"],
        owner_email=user["email"],
        scope=scope,
        title=clean_title,
        filename=filename or "document.txt",
        mime_type=mime_type,
        file_size_bytes=len(raw_bytes),
        document_type=document_type,
        extraction_method=extraction_method,
        page_count=page_count,
        extracted_text=cleaned_text,
        estimated_tokens=est_tokens,
    )

    preview = cleaned_text[:300] + ("..." if len(cleaned_text) > 300 else "")
    return DocumentUploadResponse(
        document_id=saved["document_id"],
        title=saved["title"],
        filename=saved["filename"],
        mime_type=saved["mime_type"],
        document_type=saved["document_type"],
        scope=saved["scope"],
        status=saved["status"],
        extraction_method=saved["extraction_method"],
        page_count=saved["page_count"],
        char_count=saved["char_count"],
        estimated_tokens=saved["estimated_tokens"],
        preview=preview,
        created_at=saved["created_at"],
        message=(
            "Document uploaded and text extracted. Run POST /rag/documentingestion "
            "to chunk and embed it before querying POST /rag/rag."
        ),
    )


def chunk_banking_text(text: str, *, chunk_size: int = 800, chunk_overlap: int = 150) -> list[str]:
    """Split banking statements, loan terms, and guides into overlapping chunks."""
    normalized = _clean_extracted_text(text)
    if not normalized:
        return []
    if len(normalized) <= chunk_size:
        return [normalized]

    # Split on paragraph breaks first; break oversized paragraphs by line or character window.
    raw_units: list[str] = []
    for para in normalized.split("\n\n"):
        para = para.strip()
        if not para:
            continue
        if len(para) <= chunk_size:
            raw_units.append(para)
            continue
        for line in para.split("\n"):
            line = line.strip()
            if not line:
                continue
            if len(line) <= chunk_size:
                raw_units.append(line)
            else:
                step = max(1, chunk_size - chunk_overlap)
                for start in range(0, len(line), step):
                    raw_units.append(line[start : start + chunk_size].strip())

    chunks: list[str] = []
    current = ""
    for unit in raw_units:
        candidate = f"{current}\n{unit}".strip() if current else unit
        if len(candidate) <= chunk_size:
            current = candidate
            continue

        if current:
            chunks.append(current)
            tail = current[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
            merged = f"{tail}\n{unit}".strip() if tail else unit
            current = merged if len(merged) <= chunk_size else unit[:chunk_size]
        else:
            current = unit[:chunk_size]

    if current:
        chunks.append(current)

    return [c for c in chunks if c]


def _embed_document_chunks(texts: list[str]) -> tuple[list[list[float]], str, EmbeddingSource, int]:
    settings = get_settings()
    if settings.is_gemini_configured:
        vectors, model, est_tokens = gemini_embed_texts(
            texts,
            task_type="RETRIEVAL_DOCUMENT",
        )
        return vectors, model, "gemini_api", est_tokens

    vectors = [local_hash_embedding(text) for text in texts]
    est_tokens = sum(estimate_local_tokens(t) for t in texts)
    return vectors, "local-hash-256", "local_hash", est_tokens


def ingest_banking_documents(
    payload: DocumentIngestionRequest,
    user: dict[str, Any],
) -> DocumentIngestionResponse:
    """Chunk uploaded banking documents, generate embeddings, and store chunks in MongoDB."""
    role = str(user.get("role", "user")).lower()
    target_docs: list[dict[str, Any]] = []

    if payload.document_id:
        doc = get_rag_document_by_id(payload.document_id.strip())
        if doc is None:
            raise RagNotFoundError("Uploaded document not found.")
        if doc["owner_id"] != user["id"] and role != "admin":
            raise RagForbiddenError("You do not have permission to ingest this document.")
        target_docs = [doc]
    else:
        target_docs = list_rag_documents_for_ingestion(
            user_id=user["id"],
            role=role,
            reingest=payload.reingest,
        )
        if not target_docs:
            raise RagNotFoundError(
                "No pending uploaded documents found. Upload a document via POST /rag/documentupload "
                "first (or set reingest=true)."
            )

    summaries: list[IngestedDocumentSummary] = []
    total_chunks = 0
    total_embed_tokens = 0
    last_model = get_settings().gemini_embedding_model
    last_source: EmbeddingSource = "local_hash"
    now_iso = utc_now_iso()

    for doc in target_docs:
        chunks = chunk_banking_text(
            doc["extracted_text"],
            chunk_size=payload.chunk_size,
            chunk_overlap=payload.chunk_overlap,
        )
        if not chunks:
            continue

        vectors, embed_model, embed_source, est_tokens = _embed_document_chunks(chunks)
        last_model = embed_model
        last_source = embed_source
        total_embed_tokens += est_tokens

        chunk_records = [
            {
                "document_id": doc["document_id"],
                "owner_id": doc["owner_id"],
                "scope": doc["scope"],
                "document_type": doc["document_type"],
                "title": doc["title"],
                "filename": doc["filename"],
                "chunk_index": idx,
                "text": chunk_text,
                "char_count": len(chunk_text),
                "token_estimate": estimate_local_tokens(chunk_text),
                "embedding": vectors[idx],
                "embedding_model": embed_model,
                "embedding_source": embed_source,
                "created_at": now_iso,
            }
            for idx, chunk_text in enumerate(chunks)
        ]

        replace_rag_chunks(document_id=doc["document_id"], chunks=chunk_records)
        mark_rag_document_ingested(
            document_id=doc["document_id"],
            chunk_count=len(chunk_records),
            embedding_model=embed_model,
            embedding_source=embed_source,
        )

        total_chunks += len(chunk_records)
        summaries.append(
            IngestedDocumentSummary(
                document_id=doc["document_id"],
                title=doc["title"],
                filename=doc["filename"],
                document_type=doc["document_type"],
                scope=doc["scope"],
                chunks_created=len(chunk_records),
                status="ingested",
            )
        )

    if not summaries:
        raise RagUnprocessableError("No non-empty chunks could be produced from the selected documents.")

    provider = "gemini" if last_source == "gemini_api" else "local"
    cost = _record_rag_usage(
        user=user,
        feature="rag_ingestion",
        provider=provider,
        model=last_model,
        usage={
            "input_tokens": total_embed_tokens,
            "output_tokens": 0,
            "total_tokens": total_embed_tokens,
        },
    )

    return DocumentIngestionResponse(
        ingested_documents=summaries,
        total_documents_ingested=len(summaries),
        total_chunks_created=total_chunks,
        embedding_model=last_model,
        embedding_source=last_source,
        estimated_cost_usd=cost,
        message=(
            f"Ingested {len(summaries)} document(s) into {total_chunks} searchable chunks. "
            "Query them using POST /rag/rag."
        ),
    )


def _lexical_overlap_score(query: str, chunk_text: str) -> float:
    q_tokens = {tok for tok in re.findall(r"[a-z0-9]{2,}", query.lower())}
    if not q_tokens:
        return 0.0
    c_tokens = {tok for tok in re.findall(r"[a-z0-9]{2,}", chunk_text.lower())}
    if not c_tokens:
        return 0.0
    return len(q_tokens & c_tokens) / len(q_tokens)


def _embed_query_for_candidates(
    query: str,
    candidates: list[dict[str, Any]],
) -> tuple[list[float], str, EmbeddingSource, int]:
    settings = get_settings()
    has_gemini_vectors = any(
        c.get("embedding_source") == "gemini_api" and isinstance(c.get("embedding"), list) and c.get("embedding")
        for c in candidates
    )
    if has_gemini_vectors and settings.is_gemini_configured:
        vec, model, tokens = gemini_embed_query(query)
        return vec, model, "gemini_api", tokens

    return local_hash_embedding(query), "local-hash-256", "local_hash", estimate_local_tokens(query)


def retrieve_accessible_chunks(
    *,
    query: str,
    user: dict[str, Any],
    document_ids: list[str] | None = None,
    document_type: DocumentCategory | None = None,
    top_k: int = 4,
    allow_empty: bool = False,
) -> tuple[list[RagSourceChunk], list[str], str, EmbeddingSource, int]:
    """Retrieve and score top matching chunks accessible to `user`."""
    role = str(user.get("role", "user")).lower()
    requested_ids: list[str] | None = None

    if document_ids:
        requested_ids = [did.strip() for did in document_ids if did.strip()]
        for did in requested_ids:
            doc = get_rag_document_by_id(did)
            if doc is None:
                raise RagNotFoundError(f"Document '{did}' was not found.")
            if doc["owner_id"] != user["id"] and doc["scope"] != "global" and role != "admin":
                raise RagForbiddenError(f"You do not have permission to query document '{did}'.")

    candidates = list_rag_chunks_for_query(
        user_id=user["id"],
        role=role,
        document_ids=requested_ids,
        document_type=document_type,
    )
    if not candidates:
        if allow_empty:
            return [], [], "none", "local_hash", 0
        raise RagNotFoundError(
            "No ingested banking document chunks found. Upload a document via POST /rag/documentupload "
            "and ingest it via POST /rag/documentingestion first."
        )

    query_vec, embed_model, embed_source, embed_tokens = _embed_query_for_candidates(
        query,
        candidates,
    )

    scored: list[tuple[float, dict[str, Any]]] = []
    for chunk in candidates:
        chunk_vec = chunk.get("embedding") or []
        lexical = _lexical_overlap_score(query, str(chunk.get("text", "")))
        if isinstance(chunk_vec, list) and len(chunk_vec) == len(query_vec):
            semantic = max(0.0, cosine_similarity(query_vec, chunk_vec))
            hybrid = round(0.75 * semantic + 0.25 * lexical, 4)
        else:
            hybrid = round(lexical, 4)
        scored.append((hybrid, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_hits = scored[:top_k]

    context_blocks: list[str] = []
    sources: list[RagSourceChunk] = []
    for citation_num, (score, chunk) in enumerate(top_hits, start=1):
        chunk_text = str(chunk.get("text", "")).strip()
        title = str(chunk.get("title", "Banking Document"))
        doc_type = str(chunk.get("document_type", "general"))
        context_blocks.append(
            f"[Source {citation_num}] Title: {title} | Category: {doc_type} | Chunk #{chunk.get('chunk_index', 0)}\n"
            f"{chunk_text}"
        )
        excerpt = chunk_text[:320] + ("..." if len(chunk_text) > 320 else "")
        sources.append(
            RagSourceChunk(
                citation=citation_num,
                document_id=str(chunk["document_id"]),
                title=title,
                filename=str(chunk.get("filename", "document")),
                document_type=doc_type,  # type: ignore[arg-type]
                scope=str(chunk.get("scope", "private")),  # type: ignore[arg-type]
                chunk_index=int(chunk.get("chunk_index", 0)),
                score=score,
                excerpt=excerpt,
            )
        )

    return sources, context_blocks, embed_model, embed_source, embed_tokens


def query_banking_rag(payload: RagQueryRequest, user: dict[str, Any]) -> RagResponse:
    """Retrieve matching banking document chunks and generate a grounded tutor response."""
    sources, context_blocks, embed_model, embed_source, embed_tokens = retrieve_accessible_chunks(
        query=payload.query,
        user=user,
        document_ids=payload.document_ids,
        document_type=payload.document_type,
        top_k=payload.top_k,
        allow_empty=False,
    )

    topic_note = TOPIC_INSTRUCTIONS.get(payload.topic, TOPIC_INSTRUCTIONS["general"])
    lang_note = LANGUAGE_DIRECTIVES.get(payload.language, LANGUAGE_DIRECTIVES["en"])
    system_prompt = (
        "You are Money-Smart Banking Tutor answering with Retrieval-Augmented Generation (RAG).\n"
        f"{topic_note}\n"
        f"{lang_note}\n"
        "STRICT GROUNDING RULES:\n"
        "1. Base your explanation on the retrieved banking document sources provided below.\n"
        "2. Cite supporting sources inline like [1] or [2].\n"
        "3. If a requested figure, fee, or detail is missing from the retrieved sources, state clearly "
        "what is not present instead of guessing.\n"
        "4. Never ask for or advise sharing OTPs, ATM PINs, CVVs, or UPI PINs."
    )
    user_prompt = (
        "Retrieved Banking Document Excerpts:\n\n"
        f"{chr(10).join(context_blocks)}\n\n"
        f"Learner Question: {payload.query}\n\n"
        "Provide a clear, beginner-friendly answer citing the relevant sources [1], [2], etc."
    )

    answer, gen_usage, gen_model = gemini_generate_content(
        system_instruction=system_prompt,
        parts=[{"text": user_prompt}],
    )

    total_usage = {
        "input_tokens": int(gen_usage["input_tokens"]) + int(embed_tokens),
        "output_tokens": int(gen_usage["output_tokens"]),
        "total_tokens": int(gen_usage["total_tokens"]) + int(embed_tokens),
    }
    cost = _record_rag_usage(
        user=user,
        feature="rag_query",
        provider="gemini",
        model=gen_model,
        usage=total_usage,
    )

    return RagResponse(
        answer=answer,
        query=payload.query,
        topic=payload.topic,
        language=payload.language,
        model=gen_model,
        embedding_model=embed_model,
        embedding_source=embed_source,
        retrieved_chunks=len(sources),
        sources=sources,
        usage=TokenUsageMetrics(**total_usage),
        estimated_cost_usd=cost,
    )
