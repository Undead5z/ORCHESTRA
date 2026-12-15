# ORCHESTRA

ORCHESTRA is being built as an autonomous multi-agent digital workforce. It will plan, delegate, execute, critique, verify, and report on user-defined objectives using real tools and persisted mission state. **Phase 1 only establishes the project foundation and OpenRouter connectivity path; it does not implement agents, mission execution, or a dashboard.**

## Current status

Implemented:
- React + TypeScript + Vite frontend with Tailwind CSS v4, shadcn/ui configuration, Lucide, React Router, ESLint, and a minimal connectivity page.
- FastAPI backend with typed Pydantic Settings, CORS, structured logging, lifespan initialization, OpenAPI, health routes, and storage directories.
- A reusable OpenAI-SDK/OpenRouter LLM client with model override, metadata, bounded exponential retry, and credential-safe errors.
- Unit tests that mock provider calls only, plus a real opt-in connectivity script.
- Live OpenRouter connectivity verified on 2026-12-16 through the configured free-model router; see `docs/PHASE_01_VERIFICATION.md` for the non-sensitive result record.

Not implemented: the six agents, LangGraph orchestration, tools, database models/migrations, mission workers, memory, approvals, document processing, or final frontend design.

## Proposed agent architecture

| Agent | Planned responsibility |
| --- | --- |
| Manager | Plans objectives and delegates work |
| Research | Collects and synthesizes evidence |
| Execution | Carries out approved tool actions |
| Critic | Challenges quality and identifies defects |
| Verification | Independently validates outcomes |
| Reporting | Produces clear mission results |

See `docs/SYSTEM_ARCHITECTURE.md` for boundaries and `docs/IMPLEMENTATION_PLAN.md` for the roadmap.

## Prerequisites

- Node.js 20+ (Node 26.13.1 was used for Phase 1 verification)
- Python 3.11+ (Python 3.11.9 is used because Python 3.12 was not installed; all selected dependencies support it)
- An [OpenRouter](https://openrouter.ai/) API key only for live LLM verification

## Installation

### Backend

From the repository root on Windows PowerShell:

```powershell
py -3.11 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
Copy-Item backend/.env.example backend/.env
```

Set `OPENROUTER_API_KEY` in `backend/.env` when ready. The backend starts safely without it, but live AI operations remain unavailable.

### Frontend

```powershell
Copy-Item frontend/.env.example frontend/.env
Set-Location frontend
npm install
```

`VITE_API_URL` defaults to `http://127.0.0.1:8000` when it is not set.

## Run locally

Start the backend from `backend/`:

```powershell
Set-Location backend
.venv/Scripts/python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open Swagger at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Start the frontend in another terminal:

```powershell
Set-Location frontend
npm run dev
```

## API

- `GET /api/health` — application health only; never contacts an AI provider.
- `GET /api/health/llm` — reports `missing_api_key`, `configured_unverified`, or process-local `verified`; it never makes an external request.

## OpenRouter verification

Live connectivity was verified on 2026-12-16. To repeat the explicit, billable provider check after changing credentials or configuration, run:

```powershell
Set-Location backend
.venv/Scripts/python.exe scripts/check_llm.py
```

It makes one real request and reports the selected model, duration, and available token usage. It returns exit code `2` without a key and does not fabricate success. Do not put keys in source control, shell history, logs, or issue reports.

## Verification commands

```powershell
Set-Location backend
.venv/Scripts/python.exe -m pytest -q

Set-Location ../frontend
npm run lint
npm run build
```

## Repository layout

- `backend/` — API, centralized configuration, LLM client, tests, and scripts.
- `frontend/` — Vite application and temporary startup page.
- `storage/` — ignored runtime locations for uploads, artifacts, missions, and logs.
- `docs/` — architecture, stack, plan, and Phase 1 verification notes.

Refer to `AGENTS.md` for contributor constraints.
