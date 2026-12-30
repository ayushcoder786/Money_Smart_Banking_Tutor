"""Money-Smart Banking Tutor AI service using Gemini and Ollama Vision."""

from __future__ import annotations

import base64
import json
from collections.abc import Iterator
from typing import Any

from core.ai_client import (
    AIConfigError,
    AIProviderError,
    estimate_token_cost_usd,
    gemini_count_tokens,
    gemini_generate_content,
    gemini_stream_content,
    ollama_analyze_image,
)
from core.config import get_settings
from database.mongodb import get_token_economics, record_token_usage
from models.gemini_model import (
    DocumentCategory,
    DocumentImageResponse,
    ExplainRequest,
    ExplainResponse,
    FeatureBreakdown,
    LanguageCode,
    TokenEconomicsResponse,
    TokenizeRequest,
    TokenizeResponse,
    TokenUsageEntry,
    TokenUsageMetrics,
    TutorTopic,
    VisionProvider,
    VoiceTutorResponse,
)

LANGUAGE_DIRECTIVES = {
    "en": "Respond in clear, simple English.",
    "hi": "Respond in simple, polite Hindi (Devanagari script) using everyday banking terms.",
    "hinglish": "Respond in natural conversational Hinglish (Hindi written in English script) that everyday Indian bank customers easily understand.",
}

TOPIC_INSTRUCTIONS = {
    "general": (
        "Focus on everyday financial literacy around bank statements, loan offers/EMIs, "
        "and UPI payment safety. Never ask for or advise sharing OTPs, ATM PINs, CVVs, or UPI PINs."
    ),
    "statements": (
        "Focus on explaining bank statements: debits vs credits, closing balance, SMS/minimum-balance/NACH "
        "charges, auto-debits, interest credits, and spotting unexpected fees."
    ),
    "loans": (
        "Focus on explaining loan documents and EMIs: principal vs interest, flat vs reducing-balance "
        "interest rates, tenure, processing fees, prepayment/foreclosure penalties, and total repayment cost."
    ),
    "upi_safety": (
        "Focus on UPI safety and scam prevention: warn clearly that a UPI PIN is ONLY needed to send money "
        "and NEVER to receive money; flag fake collect requests, QR-to-receive scams, screen-sharing traps, "
        "and phishing links, and explain safe verification steps."
    ),
}

DOCUMENT_INSTRUCTIONS = {
    "statement": (
        "Analyze this bank statement document image. Summarize the period/balances if visible, explain "
        "notable debits, credits, or bank charges in plain language, and highlight any fees or recurring "
        "auto-debits the learner should double-check. Mask or avoid repeating full sensitive account numbers."
    ),
    "loan": (
        "Analyze this loan document or EMI schedule image. Extract and explain key terms such as principal, "
        "interest rate (note flat vs reducing if shown), tenure, monthly EMI, processing/late fees, and total "
        "repayment burden in simple language."
    ),
    "upi": (
        "Analyze this UPI payment / collect request / QR screenshot for safety. Identify whether it is a "
        "Pay vs Collect request, check for red flags (urgency, 'enter PIN to receive money', unknown merchant/VPA, "
        "suspicious links), and give a clear verdict (Safe to verify vs Risky/Potential Scam) with next steps."
    ),
    "general": (
        "Analyze this financial or banking document image and explain all important entries, obligations, "
        "charges, and safety considerations in plain, beginner-friendly language."
    ),
}


def _build_tutor_system_prompt(topic: str, language: str) -> str:
    topic_note = TOPIC_INSTRUCTIONS.get(topic, TOPIC_INSTRUCTIONS["general"])
    lang_note = LANGUAGE_DIRECTIVES.get(language, LANGUAGE_DIRECTIVES["en"])
    return (
        "You are Money-Smart Banking Tutor, a calm, trustworthy financial literacy coach.\n"
        f"{topic_note}\n"
        f"{lang_note}\n"
        "Structure answers cleanly with short sections or bullet points so learners can follow easily. "
        "Remind users not to share OTPs, passwords, or UPI PINs if relevant. "
        "Note that explanations are educational and not formal legal or investment advice."
    )


def _log_usage(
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


def explain_banking_question(payload: ExplainRequest, user: dict[str, Any]) -> ExplainResponse:
    """Generate a single-turn Banking Tutor explanation via Gemini and record token usage."""
    system_prompt = _build_tutor_system_prompt(payload.topic, payload.language)
    answer, usage, model = gemini_generate_content(
        system_instruction=system_prompt,
        parts=[{"text": payload.prompt}],
    )
    cost = _log_usage(
        user=user,
        feature="explain",
        provider="gemini",
        model=model,
        usage=usage,
    )
    return ExplainResponse(
        answer=answer,
        topic=payload.topic,
        language=payload.language,
        model=model,
        usage=TokenUsageMetrics(**usage),
        estimated_cost_usd=cost,
    )


def stream_banking_explanation(
    payload: ExplainRequest,
    user: dict[str, Any],
) -> Iterator[str]:
    """Stream SSE JSON events from Gemini and log final token usage in MongoDB."""
    system_prompt = _build_tutor_system_prompt(payload.topic, payload.language)
    stream_iter = gemini_stream_content(
        system_instruction=system_prompt,
        parts=[{"text": payload.prompt}],
    )

    def _event_generator() -> Iterator[str]:
        try:
            for event in stream_iter:
                if event["type"] == "chunk":
                    yield f"data: {json.dumps(event)}\n\n"
                elif event["type"] == "done":
                    usage = event["usage"]
                    model = event["model"]
                    cost = _log_usage(
                        user=user,
                        feature="stream_explain",
                        provider="gemini",
                        model=model,
                        usage=usage,
                    )
                    done_payload = {
                        "type": "done",
                        "model": model,
                        "usage": usage,
                        "estimated_cost_usd": cost,
                    }
                    yield f"data: {json.dumps(done_payload)}\n\n"
        except (AIConfigError, AIProviderError) as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(exc)})}\n\n"

    # Prime the first chunk/error synchronously so pre-stream config/HTTP errors become 503 JSON.
    gen = _event_generator()
    first_item = next(gen, None)
    if first_item is None:
        return iter(())

    if first_item.startswith("data: "):
        try:
            parsed = json.loads(first_item[6:].strip())
            if parsed.get("type") == "error":
                raise AIProviderError(parsed["detail"])
        except json.JSONDecodeError:
            pass

    def _chained() -> Iterator[str]:
        yield first_item
        yield from gen

    return _chained()


def analyze_document_image(
    *,
    user: dict[str, Any],
    filename: str,
    mime_type: str,
    image_bytes: bytes,
    document_type: DocumentCategory,
    question: str,
    language: LanguageCode,
    provider: VisionProvider,
) -> DocumentImageResponse:
    """Analyze a statement, loan, or UPI screenshot via Gemini Vision or local Ollama Vision."""
    doc_instruction = DOCUMENT_INSTRUCTIONS.get(document_type, DOCUMENT_INSTRUCTIONS["general"])
    lang_note = LANGUAGE_DIRECTIVES.get(language, LANGUAGE_DIRECTIVES["en"])
    system_prompt = (
        "You are Money-Smart Banking Tutor analyzing a user-uploaded banking document image.\n"
        f"{doc_instruction}\n"
        f"{lang_note}\n"
        "If the image is blurry or not a financial/banking document, state that honestly instead of guessing."
    )
    user_prompt = (
        question.strip()
        if question.strip()
        else f"Please examine this {document_type} document image and explain it clearly."
    )

    if provider == "ollama":
        analysis, usage, model = ollama_analyze_image(
            system_instruction=system_prompt,
            prompt=user_prompt,
            image_bytes=image_bytes,
        )
    else:
        b64_data = base64.b64encode(image_bytes).decode("ascii")
        analysis, usage, model = gemini_generate_content(
            system_instruction=system_prompt,
            parts=[
                {"text": user_prompt},
                {"inlineData": {"mimeType": mime_type, "data": b64_data}},
            ],
        )

    cost = _log_usage(
        user=user,
        feature="document_image",
        provider=provider,
        model=model,
        usage=usage,
    )
    return DocumentImageResponse(
        analysis=analysis,
        document_type=document_type,
        language=language,
        provider=provider,
        model=model,
        filename=filename,
        usage=TokenUsageMetrics(**usage),
        estimated_cost_usd=cost,
    )


def analyze_voice_question(
    *,
    user: dict[str, Any],
    mime_type: str,
    audio_bytes: bytes,
    topic: TutorTopic,
    language: LanguageCode,
) -> VoiceTutorResponse:
    """Transcribe and answer a spoken banking question using Gemini multimodal audio input."""
    topic_note = TOPIC_INSTRUCTIONS.get(topic, TOPIC_INSTRUCTIONS["general"])
    lang_note = LANGUAGE_DIRECTIVES.get(language, LANGUAGE_DIRECTIVES["en"])
    system_prompt = (
        "You are Money-Smart Banking Tutor listening to a user's spoken audio question.\n"
        f"{topic_note}\n"
        f"{lang_note}\n"
        "Return valid JSON ONLY with these exact keys:\n"
        '{"transcript": "<what the user asked>", '
        '"explanation": "<clear plain-language answer>", '
        '"key_takeaways": ["<bullet 1>", "<bullet 2>"], '
        '"safety_tip": "<one practical banking or UPI safety reminder>"}'
    )
    b64_audio = base64.b64encode(audio_bytes).decode("ascii")
    raw_text, usage, model = gemini_generate_content(
        system_instruction=system_prompt,
        parts=[
            {"text": "Transcribe this banking voice question and provide your structured JSON tutor response."},
            {"inlineData": {"mimeType": mime_type, "data": b64_audio}},
        ],
        response_mime_type="application/json",
    )

    transcript = ""
    explanation = raw_text
    key_takeaways: list[str] = []
    safety_tip = "Never share your OTP, ATM PIN, or UPI PIN with anyone—even if they claim to be from your bank."
    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict):
            transcript = str(parsed.get("transcript", "")).strip()
            explanation = str(parsed.get("explanation", raw_text)).strip()
            raw_bullets = parsed.get("key_takeaways") or []
            if isinstance(raw_bullets, list):
                key_takeaways = [str(item).strip() for item in raw_bullets if str(item).strip()]
            tip = str(parsed.get("safety_tip", "")).strip()
            if tip:
                safety_tip = tip
    except json.JSONDecodeError:
        pass

    cost = _log_usage(
        user=user,
        feature="voice",
        provider="gemini",
        model=model,
        usage=usage,
    )
    return VoiceTutorResponse(
        transcript=transcript or "(Audio processed directly by Gemini)",
        explanation=explanation,
        key_takeaways=key_takeaways,
        safety_tip=safety_tip,
        topic=topic,
        language=language,
        model=model,
        usage=TokenUsageMetrics(**usage),
        estimated_cost_usd=cost,
    )


def count_prompt_tokens(payload: TokenizeRequest) -> TokenizeResponse:
    """Count tokens and compute context-window utilization and estimated input cost."""
    settings = get_settings()
    token_count, model, source = gemini_count_tokens(payload.text)
    utilization = round((token_count / max(1, settings.context_window)) * 100.0, 4)
    input_cost = estimate_token_cost_usd(token_count, 0)
    return TokenizeResponse(
        token_count=token_count,
        context_window=settings.context_window,
        context_utilization_percent=utilization,
        estimated_input_cost_usd=input_cost,
        model=model,
        source=source,  # type: ignore[arg-type]
    )


def read_token_economics(
    *,
    user: dict[str, Any],
    scope: str,
) -> TokenEconomicsResponse:
    """Fetch token usage and cost breakdown for the current user or platform-wide (Admin)."""
    settings = get_settings()
    target_user_id = None if scope == "all" else user["id"]
    agg = get_token_economics(user_id=target_user_id, limit=25)
    return TokenEconomicsResponse(
        scope=scope,  # type: ignore[arg-type]
        model=settings.gemini_model,
        ollama_model=settings.ollama_model,
        context_window=settings.context_window,
        input_price_per_million=settings.input_price_per_million,
        output_price_per_million=settings.output_price_per_million,
        total_requests=agg["total_requests"],
        total_input_tokens=agg["total_input_tokens"],
        total_output_tokens=agg["total_output_tokens"],
        total_tokens=agg["total_tokens"],
        total_estimated_cost_usd=agg["total_estimated_cost_usd"],
        by_feature={
            k: FeatureBreakdown(**v) for k, v in agg["by_feature"].items()
        },
        recent_usage=[TokenUsageEntry(**item) for item in agg["recent_usage"]],
    )
