# ORCHESTRA

ORCHESTRA is a local multi-agent digital workforce for analyzing files and producing evidence-backed reports. It supports a provider-selected LLM foundation (local Ollama by default, OpenRouter retained as an explicit optional provider) and six typed agent families. Mission Control connects six agents to 18 approved tools through a single local LangGraph runner. See [Local demo](docs/LOCAL_DEMO.md) for the workflow and verification limits.

![Landing page](docs/screenshots/landing.jpg)

## Problem and objectives

A fluent answer can hide arithmetic errors or missing sources. The project makes planning, execution and review visible. Its goals are to scope operations to supplied files, trace conclusions to evidence and distinguish measured results from model opinions.

## Features and technology stack

Implemented:
- React + TypeScript + Vite frontend with Tailwind CSS v4, shadcn/ui configuration, Lucide, React Router, ESLint, and eight responsive pages and a dark/light application shell.
- FastAPI backend with typed Pydantic Settings, CORS, structured logging, lifespan initialization, OpenAPI, health routes, and storage directories.
- A reusable provider-neutral LLM client: native Ollama `/api/chat` integration, retained OpenRouter path, typed structured-output validation, bounded retry, and credential-safe errors.
- Six independently callable agents plus a bounded in-memory LangGraph MissionService with validated planning, sequential dependency scheduling, lifecycle routing, events, budgets, cancellation, review, verification, and reporting.
- Unit tests that mock provider calls only, plus real opt-in LLM and agent verification scripts.
- Local Ollama `qwen2.5:7b` compatibility and all six agent families verified on 2026-12-16; see `docs/PHASE_02_VERIFICATION.md`.

History and artifact registrations last for one backend session. Only one mission runs at a time. Partial results require review.

## Agent architecture

| Agent | Responsibility |
| --- | --- |
| Manager | Plans objectives and delegates work |
| Researcher | Collects and synthesizes evidence |
| Executor | Carries out approved tool actions |
| Critic | Challenges quality and identifies defects |
| Verifier | Independently validates outcomes |
| Reporter | Produces clear mission results |

See `docs/SYSTEM_ARCHITECTURE.md` for boundaries and `docs/IMPLEMENTATION_PLAN.md` for the roadmap.

## System architecture

```mermaid
flowchart TD
  UI[React Mission Control] -->|JSON and raw uploads| API[FastAPI]
  API --> Runner[Single background runner]
  Runner --> Graph[LangGraph mission service]
  Graph --> Manager
  Manager --> Workers[Researcher or Executor]
  Workers -->|Proposals| Gate[Permission and budget checks]
  Gate --> Tools[18 deterministic tools]
  Tools -->|Observations| Workers
  Workers --> Critic --> Verifier --> Reporter
  Reporter --> Delivery[Application delivery checks]
  Delivery --> Gate
  Tools --> Files[Mission workspace]
  Graph --> State[In-memory tasks and events]
  API -->|Poll| State
  API -->|Authorized downloads| Files
  Graph -->|Agent calls through LLMClient| Ollama[Local qwen2.5:7b]
```

## Prerequisites

- Node.js 20+ (Node 26.13.1 was used for Phase 1 verification)
- Python 3.11+ (Python 3.11.9 is used because Python 3.12 was not installed; all selected dependencies support it)
- [Ollama](https://ollama.com/) with a pulled local model (default `qwen2.5:7b`). The local mission runner requires Ollama.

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

With dependencies installed, start Ollama and double-click **start.cmd** in the repository root. It checks model availability and starts missing servers in separate terminals. Open http://localhost:5173. Close each server with Ctrl+C.

For manual startup, start the backend from `backend/`:

```powershell
Set-Location backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open Swagger at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Start the frontend in another terminal:

```powershell
Set-Location frontend
npm.cmd run dev -- --host localhost --port 5173
```

Open [ORCHESTRA](http://localhost:5173). Set `VITE_API_URL=http://127.0.0.1:8000` in `frontend/.env` for the default API. Check Settings, choose a CSV or PDF template in Mission Control, attach your file and start. Follow the tasks and timeline, then open Results for evidence and authorized downloads. Starting a mission uses local generation. Health checks and template selection do not.

## API

- `GET /api/health` — application health only; never contacts an AI provider.
- `GET /api/health/llm` — reports active `provider`, `model`, and selected-provider readiness. For Ollama it performs only a bounded local tag check; it never generates text.

## Presentation examples

- With [sales_demo.csv](demo/sales_demo.csv), ask "Calculate total revenue and revenue by product. Which product leads?" Choose comparison chart and PDF.
- With [research_demo.pdf](demo/research_demo.pdf), ask "Summarize delivery counts for both teams with source and page citations." Choose PDF only.

[Mission workspace](docs/screenshots/workspace.jpg) · [Results](docs/screenshots/results.jpg) · [Chart preview](docs/screenshots/preview.jpg) · [Evidence report](docs/screenshots/report-1.png)

## Known limitations and future enhancements

The live CSV run received partial review despite independently correct revenue calculations. Read the [verification record](docs/FINAL_VERIFICATION.md) before presenting. The application trusts a single local user. It cannot browse the internet, execute arbitrary commands or recover history after restart. Future work could add durable history, authentication, multi-user isolation and stronger independent review.

## Optional provider verification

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
- `frontend/` — Vite application and Mission Control.
- `storage/` — ignored runtime locations for uploads, artifacts, missions, and logs.
- `docs/` — architecture, stack, plan, and Phase 1 verification notes.

Refer to `AGENTS.md` for contributor constraints.
