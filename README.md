# Money-Smart Banking Tutor

**Project Title:** Money-Smart Banking Tutor Explaining Statements, Loans and UPI Safety Through Voice and Document Images  
**Domain:** Financial Literacy  

## Features Implemented

1. **JWT Authentication & Role-Based Access Control (`user` & `admin`)**
   - `POST /api/auth/signup` — register learner (`user`) or invite-guarded `admin` account & issue Bearer JWT
   - `POST /api/auth/login` — verify bcrypt password & issue role-bearing JWT
   - `GET /api/auth/me` — protected profile verification
   - `POST /api/auth/logout` — revoke active JWT (`jti` TTL blocklist in MongoDB Atlas)
   - `GET /api/user/workspace`, `PATCH /api/user/language` — User/Admin workspace permissions & persistent tutor language preference across English, Hindi, Hinglish, and Indian state languages
   - `GET /api/admin/overview`, `PATCH /api/admin/users/{id}/role`, `GET /api/system/ai-status` — Admin-only RBAC management & audit logs
2. **Gemini AI & Vision Banking Tutor (`backend/controller/gemini_controller.py`)**
   - `POST /api/gemini/ai` — explain **Bank Statements**, **Loans/EMIs**, and **UPI Safety** in English, Hindi, Hinglish, and 30 Indian regional/state languages
   - `POST /api/gemini/stream/ai` — live SSE streaming Banking Tutor responses
   - `POST /api/gemini/image` — analyze uploaded statement, loan, or UPI screenshot images via **Gemini Vision** or **Local Ollama (`qwen3-vl:2b-instruct`)**
   - `POST /api/gemini/voice` — transcribe and answer recorded/uploaded spoken banking questions
   - `POST /api/gemini/tokenize` — count tokens & check context-window fit (`1,000,000` ctx)
   - `GET /api/gemini/tokenEconomics` — track token usage & estimated USD costs in MongoDB Atlas (`token_usage`)
3. **RAG Implementation (`backend/controller/rag_controller.py`)**
   - `POST /rag/documentupload` — upload banking documents (`PDF`, `TXT`, `MD`, `CSV`, `JSON`, or `PNG`/`JPG`/`WEBP` statement/loan/UPI screenshots via Gemini/Ollama OCR)
   - `POST /rag/documentingestion` — chunk banking text and index `gemini-embedding-001` vectors (with local hash fallback) in MongoDB Atlas (`rag_documents` & `rag_chunks`)
   - `POST /rag/rag` — hybrid semantic + lexical retrieval with RBAC scoping (`private` user docs + `global` admin knowledge base) and grounded, cited explanations
4. **Local AI Ollama Service (`backend/controller/ollama_controller.py`)**
   - `POST /ollama/generate` — local offline-capable banking explanations, multimodal statement/loan/UPI screenshot analysis (`qwen3-vl:2b-instruct`), and optional local RAG grounding (`$0.00` cloud cost)
5. **Module 2 — Transformer Architecture (`backend/core/transformer_engine.py` & `transformer_controller.py`)**
   - `GET /transformer/architecture` — Transformer stage specifications & model mappings (`gemini-3.5-flash-lite`, `gemini-embedding-001`, `qwen3-vl:2b-instruct`)
   - `POST /transformer/inspect` — live from-scratch Transformer block forward pass (embeddings, sinusoidal positional encoding, multi-head bidirectional/causal self-attention matrix, LayerNorm, GELU FFN, and banking intent head)
6. **React Frontend (`frontend/`)**
   - `/login`, `/signup` (learner registration), `/dashboard`, `/tutor` (**Ask Tutor**, **Document Image**, **Voice Tutor** with browser `MediaRecorder` + SpeechSynthesis read-aloud, **Document RAG**, **Local AI (Ollama)**, **Transformer**, **Token Counter**, **Token Economics**), and `/admin`

See [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md) for **Problem Understanding, Project Planning, and Transformer Architecture** documentation.

## Running Locally

### 1. Python Backend (`backend/`)
```powershell
cd backend
.\venv\Scripts\python.exe run.py
```
Swagger docs: `http://127.0.0.1:8000/docs`

Run all tests:
```powershell
cd backend
.\venv\Scripts\python.exe -m pytest -v
```

### 2. React Frontend (`frontend/`)
```powershell
cd frontend
npm.cmd run dev
```
Open `http://localhost:5173`.
