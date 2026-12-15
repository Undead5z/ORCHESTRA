# ORCHESTRA Contributor Guide

## Scope discipline

- Phase 1 is limited to initialization, configuration, health checks, storage layout, frontend startup status, and real OpenRouter connectivity verification.
- Do not simulate agent work or add the Manager, Research, Execution, Critic, Verification, or Reporting agents before their planned phase.
- Do not add arbitrary command execution, document processing, mission execution, or approval flows prematurely.

## Backend conventions

- Run backend commands through `backend/.venv`.
- Import application code from `backend/app`; launch Uvicorn from `backend/` with `app.main:app`.
- Add configuration only to `app/core/config.py`; do not read environment variables ad hoc.
- Use `LLMClient` for provider calls. It owns OpenRouter base URL, model selection, retry behavior, response validation, and secret-safe errors.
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
- Do not commit Phase 1 until live OpenRouter verification is actually successful.

## Required checks

```powershell
Set-Location backend
.venv/Scripts/python.exe -m pytest -q

Set-Location ../frontend
npm run lint
npm run build
```
