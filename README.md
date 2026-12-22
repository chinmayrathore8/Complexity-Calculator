# Code Complexity Analyzer

A single-page web application for **deterministic (non-AI) Big-O time-complexity analysis** and **optional AI-powered code review**.

- **Frontend:** React + TypeScript + Vite + Monaco Editor (`frontend/`)
- **Backend:** FastAPI + Uvicorn + Python (`backend/`)
- **Supported Languages:** Python, JavaScript, TypeScript, C++, C, Go, Rust (auto-detected or manually selected)
- **Privacy:** All code is analyzed in real time and never stored. Session state lives only in memory and clears on page refresh.

## Quick Start

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# (Optional) Edit .env and add an API key for "Analyze with AI"
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://127.0.0.1:8000` (docs at `/docs`).

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

## API Endpoints

- `GET /health` — Health check
- `GET /languages` — List supported languages
- `POST /analyze` — Deterministic static analysis (`{ "code": string, "language": string | null }`)
- `POST /analyze-ai` — AI code review (`{ "code": string, "language": string | null }`)

## Configuring AI Review

Copy `backend/.env.example` to `backend/.env` and configure one provider:

- `AI_PROVIDER=groq` with `GROQ_API_KEY` (default model: `llama-3.3-70b-versatile`)
- `AI_PROVIDER=anthropic` with `ANTHROPIC_API_KEY` (default model: `claude-3-5-haiku-latest`)
- `AI_PROVIDER=gemini` with `GEMINI_API_KEY` (default model: `gemini-2.0-flash`)

API keys are read only on the backend and are never exposed to the frontend.
