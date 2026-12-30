"""Pydantic schemas for Money-Smart Banking Tutor Gemini AI & Vision endpoints."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

TutorTopic = Literal["general", "statements", "loans", "upi_safety"]
DocumentCategory = Literal["statement", "loan", "upi", "general"]
LanguageCode = Literal["en", "hi", "hinglish"]
VisionProvider = Literal["gemini", "ollama"]


class TokenUsageMetrics(BaseModel):
    """Token counts returned for an AI request."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class ExplainRequest(BaseModel):
    """Text question payload for the Banking Tutor."""

    prompt: str = Field(..., min_length=2, max_length=8000)
    topic: TutorTopic = Field(default="general")
    language: LanguageCode = Field(default="en")

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Please enter a banking question (at least 2 characters).")
        return cleaned


class ExplainResponse(BaseModel):
    """Structured explanation returned by POST /api/gemini/ai."""

    answer: str
    topic: TutorTopic
    language: LanguageCode
    model: str
    usage: TokenUsageMetrics
    estimated_cost_usd: float


class DocumentImageResponse(BaseModel):
    """Analysis of an uploaded bank statement, loan document, or UPI screenshot."""

    analysis: str
    document_type: DocumentCategory
    language: LanguageCode
    provider: VisionProvider
    model: str
    filename: str
    usage: TokenUsageMetrics
    estimated_cost_usd: float


class VoiceTutorResponse(BaseModel):
    """Transcription and explanation for an uploaded or recorded voice question."""

    transcript: str
    explanation: str
    key_takeaways: list[str]
    safety_tip: str
    topic: TutorTopic
    language: LanguageCode
    model: str
    usage: TokenUsageMetrics
    estimated_cost_usd: float


class TokenizeRequest(BaseModel):
    """Text payload to count tokens and inspect context-window usage."""

    text: str = Field(..., min_length=1, max_length=200_000)


class TokenizeResponse(BaseModel):
    """Token count, context utilization, and estimated input cost."""

    token_count: int
    context_window: int
    context_utilization_percent: float
    estimated_input_cost_usd: float
    model: str
    source: Literal["gemini_api", "local_estimate"]


class TokenUsageEntry(BaseModel):
    """Logged AI usage event stored in MongoDB Atlas `token_usage`."""

    id: str
    user_id: str
    email: str
    feature: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    timestamp: str


class FeatureBreakdown(BaseModel):
    """Aggregated token & cost totals per tutor feature."""

    requests: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float


class TokenEconomicsResponse(BaseModel):
    """Configured pricing rates plus cumulative MongoDB usage metrics."""

    scope: Literal["me", "all"]
    model: str
    ollama_model: str
    context_window: int
    input_price_per_million: float
    output_price_per_million: float
    total_requests: int
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
    total_estimated_cost_usd: float
    by_feature: dict[str, FeatureBreakdown]
    recent_usage: list[TokenUsageEntry]
    extra: dict[str, Any] = Field(default_factory=dict)
