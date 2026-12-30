"""AI provider clients (Gemini REST API + local Ollama Vision) and token/cost utilities."""

from __future__ import annotations

import base64
import hashlib
import json
import math
import re
from collections.abc import Iterator
from typing import Any

import httpx

from core.config import get_settings

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


class AIConfigError(Exception):
    """Raised when an AI provider key or endpoint is not configured."""


class AIProviderError(Exception):
    """Raised when Gemini or Ollama returns an error or cannot be reached."""


def estimate_token_cost_usd(input_tokens: int, output_tokens: int) -> float:
    """Estimate Gemini API request cost in USD from configured per-million token rates."""
    settings = get_settings()
    in_cost = (max(0, input_tokens) / 1_000_000.0) * settings.input_price_per_million
    out_cost = (max(0, output_tokens) / 1_000_000.0) * settings.output_price_per_million
    return round(in_cost + out_cost, 8)


def estimate_local_tokens(text: str) -> int:
    """Lightweight heuristic token counter (~4 chars per token) for offline fallback."""
    stripped = text.strip()
    if not stripped:
        return 0
    return max(1, (len(stripped) + 3) // 4)


def get_ai_config_summary() -> dict[str, Any]:
    """Return non-sensitive Gemini, Ollama, and token pricing configuration metadata."""
    settings = get_settings()
    return {
        "gemini": {
            "model": settings.gemini_model,
            "embedding_model": settings.gemini_embedding_model,
            "rag_embedding_dim": settings.rag_embedding_dim,
            "configured": settings.is_gemini_configured,
            "context_window": settings.context_window,
            "input_price_per_million": settings.input_price_per_million,
            "output_price_per_million": settings.output_price_per_million,
        },
        "ollama": {
            "baseurl": settings.ollama_baseurl,
            "model": settings.ollama_model,
        },
    }


def probe_ollama_status(timeout_seconds: float = 1.0) -> dict[str, Any]:
    """Check whether the local Ollama server and configured vision model are reachable."""
    settings = get_settings()
    url = f"{settings.ollama_baseurl}/api/tags"
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.get(url)
            resp.raise_for_status()
            payload = resp.json()
    except (httpx.HTTPError, ValueError):
        return {
            "baseurl": settings.ollama_baseurl,
            "model": settings.ollama_model,
            "reachable": False,
            "model_available": False,
        }

    models = payload.get("models", []) if isinstance(payload, dict) else []
    available_names = {
        str(m.get("name", "")).strip()
        for m in models
        if isinstance(m, dict)
    }
    target = settings.ollama_model
    model_available = target in available_names or f"{target}:latest" in available_names

    return {
        "baseurl": settings.ollama_baseurl,
        "model": settings.ollama_model,
        "reachable": True,
        "model_available": model_available,
    }


def _require_gemini_key() -> tuple[str, str]:
    settings = get_settings()
    if not settings.is_gemini_configured:
        raise AIConfigError(
            "Gemini API key is not configured. Set a valid `gemini_apikey` in backend/.env."
        )
    return settings.gemini_apikey, settings.gemini_model


def _extract_gemini_text(payload: dict[str, Any]) -> str:
    candidates = payload.get("candidates") or []
    if not candidates:
        raise AIProviderError("Gemini returned no candidate response.")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    texts = [str(part.get("text", "")) for part in parts if isinstance(part, dict) and part.get("text")]
    return "\n".join(texts).strip()


def _extract_gemini_usage(payload: dict[str, Any]) -> dict[str, int]:
    meta = payload.get("usageMetadata") or {}
    in_tok = int(meta.get("promptTokenCount", 0) or 0)
    out_tok = int(meta.get("candidatesTokenCount", 0) or 0)
    total_tok = int(meta.get("totalTokenCount", in_tok + out_tok) or (in_tok + out_tok))
    return {
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "total_tokens": total_tok,
    }


def _raise_for_gemini_http_error(resp: httpx.Response) -> None:
    if resp.is_success:
        return
    detail = f"Gemini API error ({resp.status_code})."
    try:
        err_json = resp.json()
        msg = (err_json.get("error") or {}).get("message")
        if msg:
            detail = f"Gemini API error ({resp.status_code}): {msg}"
    except ValueError:
        pass
    raise AIProviderError(detail)


def gemini_generate_content(
    *,
    system_instruction: str,
    parts: list[dict[str, Any]],
    response_mime_type: str | None = None,
    timeout_seconds: float = 45.0,
) -> tuple[str, dict[str, int], str]:
    """Call Gemini `generateContent` and return `(text, usage_dict, model_name)`."""
    api_key, model = _require_gemini_key()
    url = f"{GEMINI_API_BASE}/models/{model}:generateContent"

    body: dict[str, Any] = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": 0.3},
    }
    if response_mime_type:
        body["generationConfig"]["responseMimeType"] = response_mime_type

    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(url, params={"key": api_key}, json=body)
    except httpx.HTTPError as exc:
        raise AIProviderError(f"Failed to connect to Gemini API: {exc}") from exc

    _raise_for_gemini_http_error(resp)
    payload = resp.json()
    return _extract_gemini_text(payload), _extract_gemini_usage(payload), model


def gemini_stream_content(
    *,
    system_instruction: str,
    parts: list[dict[str, Any]],
    timeout_seconds: float = 60.0,
) -> Iterator[dict[str, Any]]:
    """Stream Gemini SSE chunks, yielding `chunk` and final `done` events."""
    api_key, model = _require_gemini_key()
    url = f"{GEMINI_API_BASE}/models/{model}:streamGenerateContent"

    body: dict[str, Any] = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": 0.3},
    }

    last_usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            with client.stream(
                "POST",
                url,
                params={"key": api_key, "alt": "sse"},
                json=body,
            ) as resp:
                if not resp.is_success:
                    resp.read()
                    _raise_for_gemini_http_error(resp)

                for raw_line in resp.iter_lines():
                    line = raw_line.strip()
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if not data_str or data_str == "[DONE]":
                        continue
                    try:
                        chunk_json = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    if chunk_json.get("usageMetadata"):
                        last_usage = _extract_gemini_usage(chunk_json)

                    candidates = chunk_json.get("candidates") or []
                    if candidates:
                        c_parts = (candidates[0].get("content") or {}).get("parts") or []
                        for part in c_parts:
                            text = part.get("text") if isinstance(part, dict) else None
                            if text:
                                yield {"type": "chunk", "text": text}
    except httpx.HTTPError as exc:
        raise AIProviderError(f"Gemini streaming error: {exc}") from exc

    yield {"type": "done", "usage": last_usage, "model": model}


def gemini_count_tokens(text: str, timeout_seconds: float = 15.0) -> tuple[int, str, str]:
    """Count tokens via Gemini `:countTokens`, falling back to local estimate if unconfigured/offline."""
    settings = get_settings()
    if not settings.is_gemini_configured:
        return estimate_local_tokens(text), settings.gemini_model, "local_estimate"

    url = f"{GEMINI_API_BASE}/models/{settings.gemini_model}:countTokens"
    body = {"contents": [{"role": "user", "parts": [{"text": text}]}]}
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(url, params={"key": settings.gemini_apikey}, json=body)
            _raise_for_gemini_http_error(resp)
            data = resp.json()
            return int(data.get("totalTokens", 0)), settings.gemini_model, "gemini_api"
    except (httpx.HTTPError, AIProviderError, ValueError):
        return estimate_local_tokens(text), settings.gemini_model, "local_estimate"


def ollama_chat_generate(
    *,
    system_instruction: str,
    prompt: str,
    image_bytes: bytes | None = None,
    temperature: float = 0.3,
    timeout_seconds: float = 120.0,
) -> tuple[str, dict[str, int], str]:
    """Generate a text or multimodal response using the configured local Ollama model."""
    settings = get_settings()
    url = f"{settings.ollama_baseurl}/api/chat"
    user_message: dict[str, Any] = {"role": "user", "content": prompt}
    if image_bytes:
        user_message["images"] = [base64.b64encode(image_bytes).decode("ascii")]

    body: dict[str, Any] = {
        "model": settings.ollama_model,
        "stream": False,
        "options": {"temperature": temperature},
        "messages": [
            {"role": "system", "content": system_instruction},
            user_message,
        ],
    }

    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(url, json=body)
    except httpx.HTTPError as exc:
        raise AIProviderError(
            f"Cannot reach local Ollama at {settings.ollama_baseurl}. Start Ollama and pull {settings.ollama_model}."
        ) from exc

    if not resp.is_success:
        raise AIProviderError(
            f"Ollama returned {resp.status_code} for model {settings.ollama_model}: {resp.text}"
        )

    try:
        data = resp.json()
    except ValueError as exc:
        raise AIProviderError("Ollama returned invalid JSON.") from exc

    if isinstance(data, dict) and data.get("error"):
        raise AIProviderError(f"Ollama error for {settings.ollama_model}: {data['error']}")

    message = data.get("message") if isinstance(data, dict) else None
    answer = str((message or {}).get("content", "")).strip()
    if not answer:
        raise AIProviderError(f"Ollama model {settings.ollama_model} returned an empty response.")

    in_tok = int((data.get("prompt_eval_count") if isinstance(data, dict) else 0) or estimate_local_tokens(prompt))
    out_tok = int((data.get("eval_count") if isinstance(data, dict) else 0) or estimate_local_tokens(answer))
    return answer, {
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "total_tokens": in_tok + out_tok,
    }, settings.ollama_model


def ollama_analyze_image(
    *,
    system_instruction: str,
    prompt: str,
    image_bytes: bytes,
    timeout_seconds: float = 90.0,
) -> tuple[str, dict[str, int], str]:
    """Analyze a document image using the configured local Ollama vision model."""
    return ollama_chat_generate(
        system_instruction=system_instruction,
        prompt=prompt,
        image_bytes=image_bytes,
        timeout_seconds=timeout_seconds,
    )


def local_hash_embedding(text: str, dim: int = 256) -> list[float]:
    """Build a deterministic L2-normalized local feature vector for offline RAG fallback."""
    vec = [0.0] * max(1, dim)
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return vec

    features: list[str] = list(tokens)
    for token in tokens:
        if len(token) >= 4:
            for idx in range(len(token) - 2):
                features.append(f"3g:{token[idx:idx + 3]}")

    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        val = int.from_bytes(digest, "big")
        bucket = val % dim
        sign = 1.0 if ((val >> 8) & 1) == 0 else -1.0
        vec[bucket] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def gemini_embed_texts(
    texts: list[str],
    *,
    task_type: str = "RETRIEVAL_DOCUMENT",
    timeout_seconds: float = 45.0,
) -> tuple[list[list[float]], str, int]:
    """Generate dense embeddings via Gemini `:batchEmbedContents`."""
    if not texts:
        settings = get_settings()
        return [], settings.gemini_embedding_model, 0

    settings = get_settings()
    if not settings.is_gemini_configured:
        raise AIConfigError(
            "Gemini API key is not configured. Set a valid `gemini_apikey` in backend/.env."
        )

    model = settings.gemini_embedding_model
    url = f"{GEMINI_API_BASE}/models/{model}:batchEmbedContents"
    dim = settings.rag_embedding_dim
    vectors: list[list[float]] = []

    for start in range(0, len(texts), 50):
        batch = texts[start : start + 50]
        body = {
            "requests": [
                {
                    "model": f"models/{model}",
                    "content": {"parts": [{"text": chunk}]},
                    "taskType": task_type,
                    "outputDimensionality": dim,
                }
                for chunk in batch
            ]
        }
        try:
            with httpx.Client(timeout=timeout_seconds) as client:
                resp = client.post(url, params={"key": settings.gemini_apikey}, json=body)
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Failed to connect to Gemini Embeddings API: {exc}") from exc

        _raise_for_gemini_http_error(resp)
        payload = resp.json()
        raw_embeddings = payload.get("embeddings") or []
        if len(raw_embeddings) != len(batch):
            raise AIProviderError("Gemini Embeddings API returned an unexpected embedding count.")
        for item in raw_embeddings:
            values = [float(x) for x in (item.get("values") or [])]
            vectors.append(values)

    est_tokens = sum(estimate_local_tokens(t) for t in texts)
    return vectors, model, est_tokens


def gemini_embed_query(
    text: str,
    *,
    timeout_seconds: float = 20.0,
) -> tuple[list[float], str, int]:
    """Generate a query embedding via Gemini `:embedContent`."""
    settings = get_settings()
    if not settings.is_gemini_configured:
        raise AIConfigError(
            "Gemini API key is not configured. Set a valid `gemini_apikey` in backend/.env."
        )

    model = settings.gemini_embedding_model
    url = f"{GEMINI_API_BASE}/models/{model}:embedContent"
    body = {
        "model": f"models/{model}",
        "content": {"parts": [{"text": text}]},
        "taskType": "RETRIEVAL_QUERY",
        "outputDimensionality": settings.rag_embedding_dim,
    }
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(url, params={"key": settings.gemini_apikey}, json=body)
    except httpx.HTTPError as exc:
        raise AIProviderError(f"Failed to connect to Gemini Embeddings API: {exc}") from exc

    _raise_for_gemini_http_error(resp)
    payload = resp.json()
    values = [float(x) for x in ((payload.get("embedding") or {}).get("values") or [])]
    if not values:
        raise AIProviderError("Gemini Embeddings API returned an empty embedding vector.")
    return values, model, estimate_local_tokens(text)
