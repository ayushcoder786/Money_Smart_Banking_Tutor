"""Pydantic schemas for Money-Smart Banking Tutor RAG endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from models.gemini_model import (
    DocumentCategory,
    LanguageCode,
    TokenUsageMetrics,
    TutorTopic,
)

RagScope = Literal["private", "global"]
EmbeddingSource = Literal["gemini_api", "local_hash"]


class DocumentUploadResponse(BaseModel):
    """Metadata and text extraction summary returned by POST /rag/documentupload."""

    document_id: str
    title: str
    filename: str
    mime_type: str
    document_type: DocumentCategory
    scope: RagScope
    status: Literal["uploaded", "ingested"]
    extraction_method: str
    page_count: int
    char_count: int
    estimated_tokens: int
    preview: str
    created_at: str
    message: str


class DocumentIngestionRequest(BaseModel):
    """Chunking and embedding options for POST /rag/documentingestion."""

    document_id: str | None = Field(
        default=None,
        description="Optional uploaded document ID; omit to ingest all pending uploaded documents.",
    )
    chunk_size: int = Field(default=800, ge=200, le=3000)
    chunk_overlap: int = Field(default=150, ge=0, le=600)
    reingest: bool = Field(default=False)

    @model_validator(mode="after")
    def validate_chunk_bounds(self) -> DocumentIngestionRequest:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size.")
        return self


class IngestedDocumentSummary(BaseModel):
    """Summary of one ingested document and its indexed chunks."""

    document_id: str
    title: str
    filename: str
    document_type: DocumentCategory
    scope: RagScope
    chunks_created: int
    status: Literal["ingested"]


class DocumentIngestionResponse(BaseModel):
    """Ingestion result returned by POST /rag/documentingestion."""

    ingested_documents: list[IngestedDocumentSummary]
    total_documents_ingested: int
    total_chunks_created: int
    embedding_model: str
    embedding_source: EmbeddingSource
    estimated_cost_usd: float
    message: str


class RagQueryRequest(BaseModel):
    """Grounded RAG banking question payload for POST /rag/rag."""

    query: str = Field(..., min_length=2, max_length=4000)
    topic: TutorTopic = Field(default="general")
    language: LanguageCode = Field(default="en")
    document_ids: list[str] | None = Field(
        default=None,
        description="Optional list of document IDs to scope retrieval; omit to search all accessible documents.",
    )
    document_type: DocumentCategory | None = Field(default=None)
    top_k: int = Field(default=4, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def clean_query(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Please enter a banking RAG question (at least 2 characters).")
        return cleaned


class RagSourceChunk(BaseModel):
    """Retrieved banking document chunk cited in the RAG answer."""

    citation: int
    document_id: str
    title: str
    filename: str
    document_type: DocumentCategory
    scope: RagScope
    chunk_index: int
    score: float
    excerpt: str


class RagResponse(BaseModel):
    """Grounded answer and cited chunks returned by POST /rag/rag."""

    answer: str
    query: str
    topic: TutorTopic
    language: LanguageCode
    model: str
    embedding_model: str
    embedding_source: EmbeddingSource
    retrieved_chunks: int
    sources: list[RagSourceChunk]
    usage: TokenUsageMetrics
    estimated_cost_usd: float
