"""Pydantic schemas for Module 2 Transformer Architecture inspection endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class TransformerInspectRequest(BaseModel):
    """Input banking text and Transformer hyperparameters for live layer inspection."""

    text: str = Field(..., min_length=2, max_length=600)
    d_model: Literal[8, 16, 32] = Field(default=16)
    num_heads: Literal[2, 4] = Field(default=4)
    causal_mask: bool = Field(
        default=False,
        description="False = bidirectional encoder self-attention; True = causal decoder mask.",
    )

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Please enter a banking sentence (at least 2 characters).")
        return cleaned

    @model_validator(mode="after")
    def check_divisible(self) -> TransformerInspectRequest:
        if self.d_model % self.num_heads != 0:
            raise ValueError("d_model must be evenly divisible by num_heads.")
        return self


class AttentionHeadMatrix(BaseModel):
    """Attention weight matrix (`seq_len x seq_len`) for a single head."""

    head: int
    weights: list[list[float]]


class AttentionLink(BaseModel):
    """Strongest token-to-token attention connection discovered across heads."""

    head: int
    from_token: str
    to_token: str
    weight: float


class TransformerLayerTrace(BaseModel):
    """Tensor shape and summary of one Transformer architectural stage."""

    step: int
    name: str
    shape: str
    detail: str
    sample_norm: float


class DomainPrediction(BaseModel):
    """Banking domain classification probability produced by the output head."""

    topic: Literal["statements", "loans", "upi_safety"]
    probability: float


class TransformerInspectResponse(BaseModel):
    """Complete output of the Transformer block forward pass."""

    tokens: list[str]
    seq_len: int
    d_model: int
    d_k: int
    d_ff: int
    num_heads: int
    causal_mask: bool
    positional_encoding_preview: list[list[float]]
    attention_heads: list[AttentionHeadMatrix]
    top_attention_links: list[AttentionLink]
    layers: list[TransformerLayerTrace]
    domain_predictions: list[DomainPrediction]


class ProjectModelMapping(BaseModel):
    """Maps a live Money-Smart Banking Tutor model to its Transformer role."""

    name: str
    model_id: str
    architecture_role: str
    context_or_dim: str
    used_in: str


class TransformerStageSpec(BaseModel):
    """Conceptual stage in the standard Transformer block."""

    stage: int
    component: str
    formula: str
    purpose_in_banking_tutor: str


class TransformerArchitectureResponse(BaseModel):
    """Architectural blueprint linking Transformer theory to Money-Smart Banking Tutor."""

    title: str
    equation_attention: str
    equation_positional_encoding: str
    stages: list[TransformerStageSpec]
    project_models: list[ProjectModelMapping]
