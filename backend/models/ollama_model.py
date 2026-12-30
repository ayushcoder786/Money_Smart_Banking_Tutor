"""Pydantic schemas for Local AI Ollama Service endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from models.gemini_model import (
    DocumentCategory,
    LanguageCode,
    TokenUsageMetrics,
    TutorTopic,
)
from models.rag_model import RagSourceChunk


class OllamaGenerateResponse(BaseModel):
    """Response returned by POST /ollama/generate using the local Ollama model."""

    answer: str
    prompt: str
    topic: TutorTopic
    document_type: DocumentCategory
    language: LanguageCode
    provider: Literal["ollama"] = "ollama"
    model: str
    mode: Literal["text", "vision", "rag", "vision_rag"]
    filename: str | None = None
    sources: list[RagSourceChunk] = Field(default_factory=list)
    usage: TokenUsageMetrics
    estimated_cost_usd: float = 0.0
    latency_ms: int
