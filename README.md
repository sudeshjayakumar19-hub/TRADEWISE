# TRADEWISE

**TRADEWISE** is a public, multi-user trading education, market analysis, and paper trading platform supporting **Indian (NSE/BSE · INR)** and **US (NYSE/NASDAQ · USD)** financial markets.

> **Disclaimer:** TRADEWISE Phase 1 is strictly an educational and simulated paper trading platform. No real-money orders are executed, and no fake live market prices are generated.

---

## Current Status — Phase 1, Milestone 1 (Project Setup & Foundation)

This milestone establishes the modular full-stack foundation:
- **Frontend:** React + TypeScript + Vite + Tailwind CSS + React Router + Light/Dark theme switcher + responsive layout and placeholder pages.
- **Backend:** Python FastAPI + `pyproject.toml` (`pip`) + modular `api/`, `core/`, `models/`, `schemas/`, `services/`, `repositories/`, `providers/`, `brokers/` structure + `/api/v1/health` and `/api/v1/ready` endpoints.
- **Database Foundation:** Async SQLAlchemy 2.0 + Alembic migration setup configured with SQLite for zero-friction local development and designed to switch directly to PostgreSQL 16 via `DATABASE_URL`.
- **Testing:** `pytest` + `httpx` (backend) and `Vitest` + React Testing Library (frontend).

---

## Project Structure

```text
TRADEWISE/
├── frontend/               # React + TypeScript + Vite + Tailwind CSS SPA
├── backend/                # Python FastAPI + SQLAlchemy 2.0 + Alembic API
├── docker-compose.yml      # Optional PostgreSQL 16 service
├── .editorconfig
├── .gitignore
└── README.md
```

---

## Prerequisites

- **Node.js** 20+ (and `npm`)
- **Python** 3.11 – 3.13 (recommended for prebuilt binary wheels)
- **Docker** (optional, only required when running local PostgreSQL via `docker-compose.yml`)

---

## Quick Start

### 1. Backend Setup (FastAPI)

```powershell
cd backend

# Create and activate a virtual environment (Windows PowerShell)
py -3.13 -m venv .venv
# Or on macOS/Linux: python3 -m venv .venv && source .venv/bin/activate

# Install project and dev dependencies using pip + pyproject.toml
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

# Create local environment file from example
Copy-Item .env.example .env

# Run FastAPI development server
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the health endpoint:
- Liveness: `http://127.0.0.1:8000/api/v1/health`
- Readiness (checks DB): `http://127.0.0.1:8000/api/v1/ready`
- Swagger OpenAPI docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup (React + Vite)

```powershell
cd frontend

# Create local environment file from example
Copy-Item .env.example .env

# Install dependencies (use npm.cmd on Windows PowerShell if execution policy blocks npm.ps1)
npm install

# Run Vite development server (proxies /api -> http://127.0.0.1:8000)
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Running Tests

### Backend Tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe
```

### Frontend Tests & Typecheck
```powershell
cd frontend
npm run test
npm run typecheck
npm run build
```

---

## Switching from SQLite to PostgreSQL

The SQLAlchemy async engine and Alembic environment are PostgreSQL-ready:
1. Install the PostgreSQL driver extra:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -e ".[dev,postgres]"
   ```
2. Start PostgreSQL locally (or point to a managed instance):
   ```powershell
   docker compose up -d db
   ```
3. Update `DATABASE_URL` in `backend/.env`:
   ```env
   DATABASE_URL=postgresql+asyncpg://tradewise:tradewise_local_dev@localhost:5432/tradewise
   ```
4. Apply Alembic migrations once schema tables are introduced in Milestone 2:
   ```powershell
   .\.venv\Scripts\alembic.exe upgrade head
   ```

---

## Environment Variable Rules

- **Never commit `.env` files.** Only `.env.example` templates with non-sensitive defaults belong in version control.
- **Never place secrets or third-party API keys in `frontend/`.** Frontend env vars (`VITE_*`) are bundled into client-side JavaScript and are public by design.
