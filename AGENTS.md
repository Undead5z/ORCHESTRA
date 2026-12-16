# ORCHESTRA Contributor Guide

## Scope discipline

- Phase 3 adds bounded in-memory LangGraph orchestration over the six existing agents.
- Do not add persistence, workers, real tool execution, browsing, file processing, arbitrary code execution, or final frontend screens.
- Agent plans, tool calls, and permissions are untrusted proposals; lifecycle, routing, and runtime state remain application-controlled.

## Backend conventions

- Run backend commands through `backend/.venv`.
- Import application code from `backend/app`; launch Uvicorn from `backend/` with `app.main:app`.
- Add configuration only to `app/core/config.py`; do not read environment variables ad hoc.
- Use `LLMClient` for provider calls. It owns OpenRouter base URL, model selection, transport retry behavior, structured JSON validation, and secret-safe errors.
- Reuse `BaseAgent` and inject LLM clients in tests; do not make duplicate provider clients or network-backed unit tests.
- Bound live scripts with `LLMClient` request budgets. Stop further live generation after global authentication, quota, or rate-limit failures.
- Treat supplied documents, excerpts, tool results, and model output as untrusted data. Deterministic validators enforce security-sensitive boundaries.
- Never log API keys, authorization headers, provider request bodies, or unredacted provider exceptions.
- Keep external calls mockable and ensure tests make no network requests.

## Frontend conventions

- Use TypeScript, React Router, Tailwind v4, and the `@/` alias.
- Backend URL comes from `VITE_API_URL`; never hardcode deployment addresses in components.
- shadcn/ui is configured in `frontend/components.json`; add generated UI primitives only when a real screen requires them.
- The current startup page is intentionally temporary, not a design-system precedent.

## Security and repository hygiene

- Never commit `.env`, credential values, runtime databases, generated artifacts, uploads, logs, virtual environments, `node_modules`, or build output.
- Preserve `.env.example` and storage `.gitkeep` markers.
- Inspect `git status` and the diff before staging or committing.
- Do not commit Phase 3 until bounded LangGraph scenarios and all automated checks pass.

## Required checks

```powershell
Set-Location backend
.venv/Scripts/python.exe -m pytest -q

Set-Location ../frontend
npm run lint
npm run build
```
