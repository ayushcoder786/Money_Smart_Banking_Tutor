# Money-Smart Banking Tutor — Problem Understanding, Project Plan & Transformer Architecture

**Project Title:** Money-Smart Banking Tutor Explaining Statements, Loans and UPI Safety Through Voice and Document Images  
**Domain:** Financial Literacy  

---

## 1. Problem Understanding

### Problem Statement
Everyday bank customers and first-time digital payment users across India often struggle to understand:
- **Bank Statements:** Cryptic line items such as `NACH debit`, `AMB non-maintenance charge`, `IMPS/NEFT/RTGS`, and recurring auto-debits.
- **Loans & EMIs:** Misleading marketing between flat vs. reducing-balance interest rates, processing charges, and prepayment/foreclosure penalties.
- **UPI Safety:** Social-engineering scams such as fake collect requests, QR-to-receive traps, and fraudsters asking users to enter a UPI PIN to receive cashback.
- **Language & Format Barriers:** Most financial documents are dense English PDFs or images, excluding millions of regional-language users.

### Objectives & Scope
- Deliver plain-language, beginner-friendly banking explanations across **33 Indian & tutor languages** (English, Hindi, Hinglish, and 30 state/regional languages).
- Support **multimodal inputs**: text questions, live SSE streaming, uploaded document images (`PNG`/`JPG`/`WEBP`), spoken voice clips, and PDF/CSV/text document RAG.
- Enforce **strict financial safety guardrails** (educational explanations only; never asking for or advising sharing OTPs, ATM PINs, CVVs, or UPI PINs).
- Provide **role-based access control (`user` & `admin`)**, **token economics**, and **offline local AI (`qwen3-vl:2b-instruct`)**.

---

## 2. Project Planning & Phased Roadmap

| Phase | Module / Milestone | Deliverables |
| --- | --- | --- |
| **Phase 1** | Authentication, RBAC & Persistence | FastAPI JWT auth (`/api/auth/*`), `user`/`admin` RBAC (`/api/user/*`, `/api/admin/*`), MongoDB Atlas indexes & audit logs |
| **Phase 2** | Module 1 — Existing AI (Text, Vision & Voice) | Gemini REST & SSE streaming (`/api/gemini/ai`, `/stream/ai`), Vision (`/image`), Audio Voice (`/voice`), Token Counter & Token Economics |
| **Phase 3** | Banking Document RAG | `/rag/documentupload` (PDF/CSV/TXT/JSON/Image OCR), `/rag/documentingestion` (`gemini-embedding-001`), `/rag/rag` (hybrid retrieval + citations) |
| **Phase 4** | Local AI (`qwen3-vl:2b-instruct`) | `/ollama/generate` supporting offline banking text, multimodal screenshots, and local RAG (`$0.00` cloud cost) |
| **Phase 5** | Module 2 — Transformer Architecture | From-scratch Transformer engine (`backend/core/transformer_engine.py`), `/transformer/architecture` & `/transformer/inspect`, interactive Heatmap Lab |
| **Phase 6** | Multilingual UX & Deployment | 33 Indian state languages (`core/languages.py`), redesigned Home dashboard, React build on Vercel + FastAPI on Render |

---

## 3. Module 2 — Transformer Architecture

```mermaid
flowchart LR
    A["Banking Input (Text / Statement / UPI)"] --> B["Tokenization + Input Embeddings (E)"]
    B --> C["Sinusoidal Positional Encoding (E + PE)"]
    C --> D["Multi-Head Scaled Dot-Product Attention"]
    D --> E["Add & LayerNorm"]
    E --> F["Feed-Forward Network (GELU)"]
    F --> G["Add & LayerNorm"]
    G --> H["Output Heads: Banking Topic / Embeddings / Autoregressive Text"]
```

### Core Equations Implemented (`backend/core/transformer_engine.py`)
1. **Positional Encoding:**  
   `PE(pos, 2i) = sin(pos / 10000^(2i / d_model))`, `PE(pos, 2i+1) = cos(...)`
2. **Scaled Dot-Product Attention:**  
   `Attention(Q, K, V) = softmax((Q * K^T) / sqrt(d_k) + M) * V`  
   - Bidirectional Encoder (`M = 0`) vs. Causal Decoder (`M[i, j] = -inf` for `j > i`).
3. **Residual & LayerNorm:** `LayerNorm(X + Sublayer(X))`
4. **Position-Wise FFN:** `GELU(X * W_1 + b_1) * W_2 + b_2` (`d_ff = 4 * d_model`)

### Project Transformer Model Mapping
- **`gemini-3.5-flash-lite`:** Cloud Multimodal Transformer (`1,000,000` context window) for explanations, SSE streaming, Vision, Voice, and RAG generation.
- **`gemini-embedding-001`:** Transformer Encoder producing `768`-dimensional vectors for RAG indexing & retrieval.
- **`qwen3-vl:2b-instruct`:** Local Vision-Language Transformer running offline via Ollama (`/ollama/generate`).

---

## 4. Risks & Mitigations
- **Financial Hallucination:** Mitigated by RAG source chunk citations (`[1]`, `[2]`), low decoding temperature (`0.3`), and explicit "missing data" instructions.
- **Sensitive Credential / Scam Exposure:** System prompts explicitly prohibit requesting OTPs, ATM PINs, or UPI PINs and warn on collect-request scams.
- **API Cost & Availability:** Token Counter (`/api/gemini/tokenize`), Token Economics ledger (`token_usage`), and Local Ollama fallback (`$0.00`).
