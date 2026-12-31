"""Local AI service powered by Ollama (`qwen3-vl:2b-instruct`) for Money-Smart Banking Tutor."""

from __future__ import annotations

import time
from typing import Any, Literal

from core.ai_client import ollama_chat_generate
from core.languages import LANGUAGE_DIRECTIVES
from database.mongodb import record_token_usage
from models.gemini_model import (
    DocumentCategory,
    LanguageCode,
    TokenUsageMetrics,
    TutorTopic,
)
from models.ollama_model import OllamaGenerateResponse
from models.rag_model import RagSourceChunk
from service.gemini_service import (
    DOCUMENT_INSTRUCTIONS,
    TOPIC_INSTRUCTIONS,
)
from service.rag_service import retrieve_accessible_chunks


def generate_local_ollama_response(
    *,
    user: dict[str, Any],
    prompt: str,
    topic: TutorTopic,
    document_type: DocumentCategory,
    language: LanguageCode,
    use_rag: bool,
    top_k: int,
    temperature: float,
    image_bytes: bytes | None = None,
    filename: str | None = None,
) -> OllamaGenerateResponse:
    """Run local text, vision, or RAG-grounded banking explanations via Ollama."""
    cleaned_prompt = prompt.strip()
    effective_prompt = (
        cleaned_prompt
        if cleaned_prompt
        else f"Please examine this {document_type} document image and explain it clearly."
    )

    topic_note = TOPIC_INSTRUCTIONS.get(topic, TOPIC_INSTRUCTIONS["general"])
    lang_note = LANGUAGE_DIRECTIVES.get(language, LANGUAGE_DIRECTIVES["en"])
    system_parts = [
        "You are Money-Smart Banking Tutor running locally via Ollama to help learners understand "
        "bank statements, loans/EMIs, and UPI safety.",
        topic_note,
        lang_note,
        "Never advise sharing OTPs, ATM PINs, CVVs, or UPI PINs.",
    ]

    if image_bytes:
        doc_note = DOCUMENT_INSTRUCTIONS.get(document_type, DOCUMENT_INSTRUCTIONS["general"])
        system_parts.append(doc_note)

    sources: list[RagSourceChunk] = []
    user_prompt = effective_prompt

    if use_rag:
        sources, context_blocks, _, _, _ = retrieve_accessible_chunks(
            query=effective_prompt,
            user=user,
            top_k=top_k,
            allow_empty=False,
        )
        system_parts.append(
            "Base your explanation on the retrieved banking excerpts below and cite them inline as [1], [2], etc."
        )
        user_prompt = (
            "Retrieved Banking Document Excerpts:\n\n"
            f"{chr(10).join(context_blocks)}\n\n"
            f"Learner Question: {effective_prompt}"
        )

    started = time.perf_counter()
    answer, usage, model = ollama_chat_generate(
        system_instruction="\n".join(system_parts),
        prompt=user_prompt,
        image_bytes=image_bytes,
        temperature=temperature,
    )
    latency_ms = max(1, int((time.perf_counter() - started) * 1000))

    mode: Literal["text", "vision", "rag", "vision_rag"]
    if image_bytes and use_rag:
        mode = "vision_rag"
        feature = "ollama_vision_rag"
    elif image_bytes:
        mode = "vision"
        feature = "ollama_vision"
    elif use_rag:
        mode = "rag"
        feature = "ollama_rag"
    else:
        mode = "text"
        feature = "ollama_generate"

    record_token_usage(
        user_id=user["id"],
        email=user["email"],
        feature=feature,
        provider="ollama",
        model=model,
        input_tokens=usage["input_tokens"],
        output_tokens=usage["output_tokens"],
        total_tokens=usage["total_tokens"],
        estimated_cost_usd=0.0,
    )

    return OllamaGenerateResponse(
        answer=answer,
        prompt=effective_prompt,
        topic=topic,
        document_type=document_type,
        language=language,
        provider="ollama",
        model=model,
        mode=mode,
        filename=filename if image_bytes else None,
        sources=sources,
        usage=TokenUsageMetrics(**usage),
        estimated_cost_usd=0.0,
        latency_ms=latency_ms,
    )
