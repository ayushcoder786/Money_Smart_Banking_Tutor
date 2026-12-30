# Money-Smart Banking Tutor

**Project Title:** Money-Smart Banking Tutor Explaining Statements, Loans and UPI Safety Through Voice and Document Images  
**Domain:** Financial Literacy  

## Current Scope (Phase 1 — Authentication Only)

This workspace implements **Login and Sign Up with JWT Authentication** backed by **MongoDB Atlas**.  
Core Banking Tutor features (Statement Explainer, Loan Decoder, UPI Safety Coach, Voice & Document Image pipelines) are intentionally deferred to subsequent phases.

## Project Structure

```text
├── backend/
│   ├── controller/       # FastAPI route controllers (auth_controller.py)
│   ├── core/             # App configuration & JWT/bcrypt utilities
│   ├── database/         # MongoDB Atlas persistence (mongodb.py)
│   ├── models/           # Pydantic request/response models
│   ├── service/          # Authentication business logic
│   ├── tests/            # Pytest suite for auth endpoints
│   ├── venv/             # Python virtual environment
│   ├── .env
│   ├── .env.example
│   ├── .gitignore
│   ├── main.py           # FastAPI app entrypoint
│   ├── requirements.txt
│   └── run.py            # Uvicorn launcher
├── frontend/             # React + Vite JWT login & signup application
└── README.md
```

## MongoDB Atlas Collections (`banking_tutor` database)

Stored in a dedicated `banking_tutor` database inside `Cluster1` (separate from `tutorai`):
- `users` — account creation profile (`full_name`, unique `email`, `password_hash`, `preferred_language`, `created_at`, `last_login_at`, `login_count`)
- `login_history` — signup and login activity records (`user_id`, `email`, `event_type`, `ip_address`, `user_agent`, `timestamp`)
- `revoked_tokens` — logged-out JWT IDs (`jti`) with TTL expiration cleanup

## API Endpoints

- `POST /api/auth/signup` — register account in MongoDB Atlas & issue Bearer JWT
- `POST /api/auth/login` — verify credentials, update login activity & issue Bearer JWT
- `GET /api/auth/me` — protected profile lookup using `Authorization: Bearer <token>`
- `POST /api/auth/logout` — revoke active JWT (`jti` blocklist)
- `GET /api/health` — service & MongoDB connectivity health check

## Running Locally

### 1. Python Backend (`backend/`)
```powershell
cd backend
.\venv\Scripts\python.exe run.py
```
API docs: `http://127.0.0.1:8000/docs`

Run backend tests:
```powershell
cd backend
.\venv\Scripts\python.exe -m pytest -v
```

### 2. React Frontend (`frontend/`)
```powershell
cd frontend
npm.cmd run dev
```
Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.
