# ORCHESTRA

ORCHESTRA is being built as an autonomous multi-agent digital workforce. It supports a provider-selected LLM foundation (local Ollama by default, OpenRouter retained as an explicit optional provider) and six typed agent families. Orchestration, real tools, mission execution, and dashboard workflows are still not implemented.

## Current status

Implemented:
- React + TypeScript + Vite frontend with Tailwind CSS v4, shadcn/ui configuration, Lucide, React Router, ESLint, and a minimal connectivity page.
- FastAPI backend with typed Pydantic Settings, CORS, structured logging, lifespan initialization, OpenAPI, health routes, and storage directories.
- A reusable provider-neutral LLM client: native Ollama `/api/chat` integration, retained OpenRouter path, typed structured-output validation, bounded retry, and credential-safe errors.
- Six independently callable agents plus a bounded in-memory LangGraph MissionService with validated planning, sequential dependency scheduling, lifecycle routing, events, budgets, cancellation, review, verification, and reporting.
- Unit tests that mock provider calls only, plus real opt-in LLM and agent verification scripts.
- Local Ollama `qwen2.5:7b` compatibility and all six agent families verified on 2026-12-16; see `docs/PHASE_02_VERIFICATION.md`.

Not implemented: LangGraph orchestration, multi-agent delegation, real tools, database models/migrations, mission workers, memory, approvals, document processing, or final frontend design.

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
- [Ollama](https://ollama.com/) with a pulled local model (default `qwen2.5:7b`), or an [OpenRouter](https://openrouter.ai/) API key when explicitly selecting OpenRouter

## Installation

### Backend

From the repository root on Windows PowerShell:

```powershell
py -3.11 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
Copy-Item backend/.env.example backend/.env
```

`backend/.env.example` selects Ollama by default. Ensure `OLLAMA_BASE_URL` is loopback-only and pull the configured model (for example, `ollama pull qwen2.5:7b`). To use OpenRouter instead, set `LLM_PROVIDER=openrouter`, configure `OPENROUTER_API_KEY` and `LLM_MODEL`, and restart. There is no automatic provider fallback.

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
- `GET /api/health/llm` — reports active `provider`, `model`, and selected-provider readiness. For Ollama it performs only a bounded local tag check; it never generates text.

## Provider verification

To perform an explicit one-request check for the selected provider, run:

```powershell
Set-Location backend
.venv/Scripts/python.exe scripts/check_llm.py
```

Use `--provider ollama` or `--provider openrouter` to override the selected provider for that invocation. It makes one real request and reports normalized metadata. For a bounded local compatibility run use `scripts/check_model_compatibility.py --provider ollama --model qwen2.5:7b`; use `scripts/check_agents.py --all --provider ollama --model qwen2.5:7b` for agent acceptance. Do not put keys in source control, shell history, logs, or issue reports.

## Verification commands

```powershell
Set-Location backend
.venv/Scripts/python.exe -m pytest -q

Set-Location ../frontend
npm run lint
npm run build
```

## Repository layout

- `backend/` — API, centralized configuration, LLM client, six agents, typed schemas, tests, and scripts.
- `frontend/` — Vite application and temporary startup page.
- `storage/` — ignored runtime locations for uploads, artifacts, missions, and logs.
- `docs/` — architecture, stack, plan, and Phase 1 verification notes.

Refer to `AGENTS.md` for contributor constraints.
