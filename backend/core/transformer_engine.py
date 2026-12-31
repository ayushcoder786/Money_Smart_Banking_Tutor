"""From-scratch Transformer Architecture engine tailored to Money-Smart Banking Tutor.

Implements:
- Banking-domain subword/word tokenization
- Token embeddings + Vaswani et al. (2017) sinusoidal positional encodings
- Multi-head scaled dot-product self-attention (bidirectional & causal-masked)
- Residual connections + Layer Normalization
- Position-wise GELU Feed-Forward Network (FFN)
- Banking domain classification head (statements, loans, upi_safety)
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any

BANKING_ANCHORS: dict[str, tuple[str, ...]] = {
    "statements": (
        "statement",
        "debit",
        "credit",
        "balance",
        "nach",
        "imps",
        "neft",
        "rtgs",
        "amb",
        "charge",
        "fee",
        "minimum",
        "interest",
        "closing",
        "opening",
        "withdrawal",
        "deposit",
        "auto",
        "inr",
        "atm",
    ),
    "loans": (
        "loan",
        "emi",
        "principal",
        "tenure",
        "flat",
        "reducing",
        "processing",
        "prepayment",
        "foreclosure",
        "sanction",
        "repayment",
        "rate",
        "interest",
        "apr",
        "collateral",
        "disbursement",
        "overdue",
        "installment",
        "penalty",
        "bank",
    ),
    "upi_safety": (
        "upi",
        "pin",
        "otp",
        "qr",
        "collect",
        "scam",
        "fraud",
        "phishing",
        "cashback",
        "receive",
        "send",
        "vpa",
        "link",
        "verify",
        "screen",
        "share",
        "cvv",
        "password",
        "request",
        "safe",
    ),
}


def tokenize_banking_text(text: str, max_tokens: int = 24) -> list[str]:
    """Tokenize banking text into `<BOS>`, word/numeric tokens, and `<EOS>`."""
    raw_tokens = re.findall(r"[a-zA-Z0-9₹%]+(?:'[a-zA-Z]+)?|[^\w\s]", text.strip())
    clipped = [tok for tok in raw_tokens if tok.strip()][: max(1, max_tokens - 2)]
    return ["<BOS>", *clipped, "<EOS>"]


def _deterministic_vector(seed_key: str, dim: int, scale: float = 0.35) -> list[float]:
    """Generate a deterministic pseudo-random normal-like vector without external deps."""
    out: list[float] = []
    for i in range(dim):
        digest = hashlib.blake2b(f"{seed_key}:{i}".encode("utf-8"), digest_size=8).digest()
        u1 = max(1e-7, (int.from_bytes(digest[:4], "big") % 1_000_000) / 1_000_000.0)
        u2 = (int.from_bytes(digest[4:], "big") % 1_000_000) / 1_000_000.0
        z = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
        out.append(z * scale)
    return out


def _deterministic_matrix(seed_key: str, rows: int, cols: int, scale: float) -> list[list[float]]:
    return [_deterministic_vector(f"{seed_key}:r{r}", cols, scale=scale) for r in range(rows)]


def _token_embedding(token: str, d_model: int) -> list[float]:
    """Build a token embedding combining base hash features and banking semantic cues."""
    low = token.lower()
    vec = _deterministic_vector(f"tok:{low}", d_model, scale=0.28)

    # Add structured semantic axes so related banking tokens share subspace alignment.
    for domain_idx, (_, keywords) in enumerate(BANKING_ANCHORS.items()):
        if low in keywords:
            for offset in range(3):
                axis = (domain_idx * 4 + offset) % d_model
                vec[axis] += 0.85

    if any(ch.isdigit() for ch in low):
        vec[d_model - 1] += 0.65
    return vec


def sinusoidal_positional_encoding(seq_len: int, d_model: int) -> list[list[float]]:
    """Compute exact Vaswani et al. (2017) sinusoidal positional encodings."""
    pe: list[list[float]] = []
    for pos in range(seq_len):
        row = [0.0] * d_model
        for i in range(0, d_model, 2):
            div_term = math.exp(-(i / max(1, d_model)) * math.log(10000.0))
            row[i] = math.sin(pos * div_term)
            if i + 1 < d_model:
                row[i + 1] = math.cos(pos * div_term)
        pe.append(row)
    return pe


def _matmul_vec_mat(vec: list[float], mat: list[list[float]]) -> list[float]:
    """Multiply vector `[in_dim]` by matrix `[in_dim, out_dim]` -> `[out_dim]`."""
    out_dim = len(mat[0]) if mat else 0
    return [sum(vec[r] * mat[r][c] for r in range(len(vec))) for c in range(out_dim)]


def _softmax(logits: list[float]) -> list[float]:
    """Numerically stable softmax over a 1D list."""
    if not logits:
        return []
    finite = [x for x in logits if math.isfinite(x)]
    max_val = max(finite) if finite else 0.0
    exps = [math.exp(x - max_val) if math.isfinite(x) else 0.0 for x in logits]
    total = sum(exps)
    if total <= 0.0:
        return [1.0 / len(logits)] * len(logits)
    return [e / total for e in exps]


def _layer_norm(vec: list[float], eps: float = 1e-5) -> list[float]:
    """Apply standard zero-mean, unit-variance Layer Normalization."""
    n = len(vec)
    if n == 0:
        return []
    mean = sum(vec) / n
    var = sum((x - mean) ** 2 for x in vec) / n
    denom = math.sqrt(var + eps)
    return [(x - mean) / denom for x in vec]


def _gelu(x: float) -> float:
    """Gaussian Error Linear Unit activation used in modern Transformers."""
    return 0.5 * x * (1.0 + math.tanh(math.sqrt(2.0 / math.pi) * (x + 0.044715 * (x**3))))


def _l2_norm(vec: list[float]) -> float:
    return round(math.sqrt(sum(v * v for v in vec)), 4)


def run_transformer_forward(
    *,
    text: str,
    d_model: int = 16,
    num_heads: int = 4,
    causal_mask: bool = False,
) -> dict[str, Any]:
    """Execute one full Transformer block forward pass and return inspectable tensors."""
    if d_model % num_heads != 0:
        raise ValueError("d_model must be divisible by num_heads.")

    tokens = tokenize_banking_text(text)
    seq_len = len(tokens)
    d_k = d_model // num_heads
    d_ff = d_model * 4

    # 1. Token Embeddings + Sinusoidal Positional Encodings
    tok_embs = [_token_embedding(tok, d_model) for tok in tokens]
    pos_enc = sinusoidal_positional_encoding(seq_len, d_model)
    x_input = [
        [tok_embs[t][d] + 0.35 * pos_enc[t][d] for d in range(d_model)]
        for t in range(seq_len)
    ]

    # 2. Multi-Head Scaled Dot-Product Self-Attention
    head_outputs: list[list[list[float]]] = []
    head_attention_weights: list[list[list[float]]] = []
    scale_proj = 1.0 / math.sqrt(d_model)

    for h in range(num_heads):
        wq = _deterministic_matrix(f"wq:h{h}:{d_model}:{d_k}", d_model, d_k, scale_proj)
        wk = _deterministic_matrix(f"wk:h{h}:{d_model}:{d_k}", d_model, d_k, scale_proj)
        wv = _deterministic_matrix(f"wv:h{h}:{d_model}:{d_k}", d_model, d_k, scale_proj)

        q = [_matmul_vec_mat(x_input[t], wq) for t in range(seq_len)]
        k = [_matmul_vec_mat(x_input[t], wk) for t in range(seq_len)]
        v = [_matmul_vec_mat(x_input[t], wv) for t in range(seq_len)]

        attn_matrix: list[list[float]] = []
        for i in range(seq_len):
            logits: list[float] = []
            for j in range(seq_len):
                if causal_mask and j > i:
                    logits.append(float("-inf"))
                else:
                    dot = sum(q[i][m] * k[j][m] for m in range(d_k))
                    logits.append(dot / math.sqrt(d_k))
            attn_matrix.append(_softmax(logits))

        head_attention_weights.append(
            [[round(w, 4) for w in row] for row in attn_matrix]
        )

        context_vectors: list[list[float]] = []
        for i in range(seq_len):
            ctx = [
                sum(attn_matrix[i][j] * v[j][m] for j in range(seq_len))
                for m in range(d_k)
            ]
            context_vectors.append(ctx)
        head_outputs.append(context_vectors)

    # Concatenate heads [seq_len, d_model] -> Output projection W_O
    concat_heads = [
        [val for h in range(num_heads) for val in head_outputs[h][t]]
        for t in range(seq_len)
    ]
    wo = _deterministic_matrix(f"wo:{d_model}", d_model, d_model, 1.0 / math.sqrt(d_model))
    attn_projected = [_matmul_vec_mat(concat_heads[t], wo) for t in range(seq_len)]

    # 3. Residual Connection + LayerNorm #1
    post_attn = [
        _layer_norm([x_input[t][d] + attn_projected[t][d] for d in range(d_model)])
        for t in range(seq_len)
    ]

    # 4. Position-Wise Feed-Forward Network (GELU) + Residual + LayerNorm #2
    w1 = _deterministic_matrix(f"ffn1:{d_model}:{d_ff}", d_model, d_ff, 1.0 / math.sqrt(d_model))
    w2 = _deterministic_matrix(f"ffn2:{d_ff}:{d_model}", d_ff, d_model, 1.0 / math.sqrt(d_ff))

    ffn_out: list[list[float]] = []
    for t in range(seq_len):
        hidden = [_gelu(v) for v in _matmul_vec_mat(post_attn[t], w1)]
        ffn_out.append(_matmul_vec_mat(hidden, w2))

    block_output = [
        _layer_norm([post_attn[t][d] + ffn_out[t][d] for d in range(d_model)])
        for t in range(seq_len)
    ]

    # 5. Banking Domain Classification Head (mean-pooled Transformer representation + semantic cues)
    pooled = [
        sum(block_output[t][d] for t in range(seq_len)) / seq_len
        for d in range(d_model)
    ]
    lowered_tokens = {tok.lower() for tok in tokens}
    domain_logits: list[float] = []
    domains = ("statements", "loans", "upi_safety")
    for idx, domain in enumerate(domains):
        hits = sum(1 for tok in lowered_tokens if tok in BANKING_ANCHORS[domain])
        w_cls = _deterministic_vector(f"cls:{domain}:{d_model}", d_model, scale=0.25)
        proj = sum(pooled[d] * w_cls[d] for d in range(d_model))
        domain_logits.append(proj + hits * 1.45)

    domain_probs = _softmax(domain_logits)
    domain_scores = [
        {"topic": domains[i], "probability": round(domain_probs[i], 4)}
        for i in range(len(domains))
    ]
    domain_scores.sort(key=lambda item: item["probability"], reverse=True)

    # Extract top non-special token-to-token attention links across heads
    top_links: list[dict[str, Any]] = []
    for h_idx, matrix in enumerate(head_attention_weights, start=1):
        for i in range(1, max(1, seq_len - 1)):
            for j in range(1, max(1, seq_len - 1)):
                if i == j:
                    continue
                weight = matrix[i][j]
                top_links.append(
                    {
                        "head": h_idx,
                        "from_token": tokens[i],
                        "to_token": tokens[j],
                        "weight": weight,
                    }
                )
    top_links.sort(key=lambda item: item["weight"], reverse=True)

    layers = [
        {
            "step": 1,
            "name": "Tokenization & Token Embeddings",
            "shape": f"[{seq_len}, {d_model}]",
            "detail": f"Split input into {seq_len} tokens (<BOS> ... <EOS>) mapped into d_model={d_model}.",
            "sample_norm": _l2_norm(tok_embs[1] if seq_len > 1 else tok_embs[0]),
        },
        {
            "step": 2,
            "name": "Sinusoidal Positional Encoding (E + PE)",
            "shape": f"[{seq_len}, {d_model}]",
            "detail": "Added sin/cos position frequencies so token order ('send' vs 'receive') is preserved.",
            "sample_norm": _l2_norm(x_input[1] if seq_len > 1 else x_input[0]),
        },
        {
            "step": 3,
            "name": "Multi-Head Scaled Dot-Product Attention",
            "shape": f"[{num_heads}, {seq_len}, {seq_len}] -> [{seq_len}, {d_model}]",
            "detail": (
                f"{num_heads} parallel heads (d_k={d_k}) using "
                f"{'causal triangular masking (decoder)' if causal_mask else 'full bidirectional context (encoder)'}."
            ),
            "sample_norm": _l2_norm(attn_projected[1] if seq_len > 1 else attn_projected[0]),
        },
        {
            "step": 4,
            "name": "Residual Add & LayerNorm #1",
            "shape": f"[{seq_len}, {d_model}]",
            "detail": "Stabilizes activations via LayerNorm(X + MultiHeadAttention(X)).",
            "sample_norm": _l2_norm(post_attn[1] if seq_len > 1 else post_attn[0]),
        },
        {
            "step": 5,
            "name": "Feed-Forward Network (GELU) + Add & LayerNorm #2",
            "shape": f"[{seq_len}, {d_ff}] -> [{seq_len}, {d_model}]",
            "detail": f"Two-layer MLP expansion (4x -> d_ff={d_ff}) with GELU nonlinearity and residual norm.",
            "sample_norm": _l2_norm(block_output[1] if seq_len > 1 else block_output[0]),
        },
        {
            "step": 6,
            "name": "Pooled Banking Intent Head",
            "shape": f"[{d_model}] -> [3]",
            "detail": f"Top predicted banking pillar: {domain_scores[0]['topic']} ({round(domain_scores[0]['probability'] * 100, 1)}%).",
            "sample_norm": _l2_norm(pooled),
        },
    ]

    return {
        "tokens": tokens,
        "seq_len": seq_len,
        "d_model": d_model,
        "d_k": d_k,
        "d_ff": d_ff,
        "num_heads": num_heads,
        "causal_mask": causal_mask,
        "positional_encoding_preview": [
            [round(v, 4) for v in row[: min(6, d_model)]] for row in pos_enc
        ],
        "attention_heads": [
            {"head": idx + 1, "weights": matrix}
            for idx, matrix in enumerate(head_attention_weights)
        ],
        "top_attention_links": top_links[:8],
        "layers": layers,
        "domain_predictions": domain_scores,
    }
