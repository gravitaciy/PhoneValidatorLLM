# PhoneValidatorLLM

Phone number validation + recovery service with a small dashboard.

## What it does

- **Backend (FastAPI)**: accepts lead payloads, validates/reformats phone numbers to **E.164** using deterministic rules (`phonenumbers`) and falls back to an **LLM** when needed.
- **Database (Postgres)**: stores validation attempts and failure reasons (auto-initialized on startup).
- **Frontend (React/Vite)**: dashboard that shows aggregated stats from the backend.

## Repository layout

- `backend/` — FastAPI app (`app.main:app`)
- `frontend/` — dashboard app (built with Vite, served by nginx in Docker)
- `docker-compose.yml` — runs Postgres + backend + frontend together
- `.env.example` — example environment variables

## Quickstart (Docker Compose)

1) Create an env file:

```bash
copy .env.example .env
```

2) Set `OPENAI_API_KEY` in `.env`.

3) Start everything:

```bash
docker compose up --build
```

### Services and ports

- **Frontend**: `http://localhost:5050`
- **Backend**: `http://localhost:8000` (OpenAPI docs at `http://localhost:8000/docs`)
- **Postgres**: `localhost:5444` (exposed for local access)

## API

### Webhook

- `POST /webhook/lead`

Body is a lead-like JSON payload (see `backend/app/schemas.py` for the exact schema).  
Response contains `status` and (when successful) normalized `phone` and `country`.

### Dashboard endpoints

All endpoints are under `/dashboard`:

- `GET /dashboard/leads-over-time`
- `GET /dashboard/status-distribution`
- `GET /dashboard/success-stage-distribution`
- `GET /dashboard/fail-stage-distribution`
- `GET /dashboard/fail-reason-distribution`

## Local development (backend only)

Prereqs: **Python 3.13+** and a reachable Postgres instance.

1) Create a virtualenv and install deps:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r backend\requirements.txt
```

2) Provide environment variables (either via `.env` in repo root, or real env vars):

- `DB_URL` (required) — e.g. `postgresql://user:pass@localhost:5444/phone_validator`
- `OPENAI_API_KEY` (required for LLM fallback)

3) Run the API:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run it from `backend/` so imports resolve as expected:

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Tests (backend)

```bash
cd backend
pytest
```
