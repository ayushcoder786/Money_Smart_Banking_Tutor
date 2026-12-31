"""Transformer Architecture inspection & blueprint service for Money-Smart Banking Tutor."""

from __future__ import annotations

from core.config import get_settings
from core.transformer_engine import run_transformer_forward
from models.transformer_model import (
    ProjectModelMapping,
    TransformerArchitectureResponse,
    TransformerInspectRequest,
    TransformerInspectResponse,
    TransformerStageSpec,
)


def get_transformer_architecture_spec() -> TransformerArchitectureResponse:
    """Return the Transformer architecture blueprint mapped to active project models."""
    settings = get_settings()
    return TransformerArchitectureResponse(
        title="Money-Smart Banking Tutor — Transformer Architecture",
        equation_attention="Attention(Q, K, V) = softmax((Q * K^T) / sqrt(d_k) + M) * V",
        equation_positional_encoding="PE(pos, 2i) = sin(pos / 10000^(2i/d_model)), PE(pos, 2i+1) = cos(...)",
        stages=[
            TransformerStageSpec(
                stage=1,
                component="Tokenization & Input Embeddings",
                formula="X_tok = EmbeddingLookup(token_ids) * sqrt(d_model)",
                purpose_in_banking_tutor=(
                    "Splits statement entries (NACH, AMB, INR 250), loan terms, or UPI messages "
                    "into dense semantic vectors."
                ),
            ),
            TransformerStageSpec(
                stage=2,
                component="Positional Encoding",
                formula="X = X_tok + PE(pos)",
                purpose_in_banking_tutor=(
                    "Preserves word order so 'enter PIN to send money' vs 'enter PIN to receive money' "
                    "are clearly distinguished."
                ),
            ),
            TransformerStageSpec(
                stage=3,
                component="Multi-Head Scaled Dot-Product Attention",
                formula="MultiHead(Q, K, V) = Concat(head_1, ..., head_h) W_O",
                purpose_in_banking_tutor=(
                    "Relates amounts, fee codes, and safety cues across long bank statements, "
                    "loan agreements, or OCR-extracted screenshots."
                ),
            ),
            TransformerStageSpec(
                stage=4,
                component="Residual Connection + Layer Normalization",
                formula="H = LayerNorm(X + Sublayer(X))",
                purpose_in_banking_tutor=(
                    "Prevents gradient/activation drift across deep layers during contextual encoding."
                ),
            ),
            TransformerStageSpec(
                stage=5,
                component="Position-Wise Feed-Forward Network (GELU)",
                formula="FFN(H) = GELU(H W_1 + b_1) W_2 + b_2",
                purpose_in_banking_tutor=(
                    "Transforms attended features (4x hidden expansion) into higher-level "
                    "financial reasoning representations."
                ),
            ),
            TransformerStageSpec(
                stage=6,
                component="Output Projection & Autoregressive / Embedding Heads",
                formula="P(y_t | y_<t, x) = softmax(H_last W_vocab)",
                purpose_in_banking_tutor=(
                    "Generates multilingual explanations (Gemini / Qwen3-VL) or 768-d retrieval vectors (RAG)."
                ),
            ),
        ],
        project_models=[
            ProjectModelMapping(
                name="Cloud Multimodal Transformer",
                model_id=settings.gemini_model,
                architecture_role="Multimodal Autoregressive Decoder Transformer (Text, Vision, Audio, PDF)",
                context_or_dim=f"{settings.context_window:,} token context window",
                used_in="Ask Tutor, SSE Streaming, Image Explainer, Voice Tutor, RAG Generation",
            ),
            ProjectModelMapping(
                name="RAG Embedding Transformer",
                model_id=settings.gemini_embedding_model,
                architecture_role="Transformer Encoder producing normalized semantic vectors",
                context_or_dim=f"{settings.rag_embedding_dim}-dimensional dense vectors",
                used_in="Document Ingestion (/rag/documentingestion) & Hybrid Retrieval (/rag/rag)",
            ),
            ProjectModelMapping(
                name="Local Vision-Language Transformer",
                model_id=settings.ollama_model,
                architecture_role="Local 2B Vision-Language Transformer (ViT patches + Qwen3 Decoder)",
                context_or_dim="Runs offline on local PC ($0.00 cloud cost)",
                used_in="Local AI (/ollama/generate) & Local Document Image OCR",
            ),
        ],
    )


def inspect_transformer_forward_pass(
    payload: TransformerInspectRequest,
) -> TransformerInspectResponse:
    """Run the from-scratch Transformer block on `payload.text` and return inspectable tensors."""
    result = run_transformer_forward(
        text=payload.text,
        d_model=payload.d_model,
        num_heads=payload.num_heads,
        causal_mask=payload.causal_mask,
    )
    return TransformerInspectResponse(**result)
