# Technology Stack

## Frontend

- **React 18 + TypeScript**: typed UI foundation.
- **Vite 6**: local dev server and production build.
- **Tailwind CSS 4**: utility styling through the Vite plugin.
- **shadcn/ui**: configured via `components.json`; no unnecessary primitives are generated in Phase 1.
- **Lucide React**: icons.
- **React Router**: application route boundary.
- **ESLint**: static checks.

## Backend

- **Python 3.11.9**: selected because Python 3.12 was not installed. The pinned Phase 1 packages support Python 3.11; `pyproject.toml` explicitly permits 3.11 through 3.12.
- **FastAPI + Uvicorn**: HTTP API and ASGI server.
- **Pydantic + Pydantic Settings**: validated settings and request/response schemas.
- **OpenAI Python SDK**: OpenAI-compatible OpenRouter client.
- **LangGraph**: installed as the planned orchestration framework; no graph is yet built.
- **SQLAlchemy + SQLite**: installed/configured as future persistence dependencies; no schema is yet created.
- **HTTPX**: provider transport dependency and test fixtures.
- **Pytest**: backend unit tests.

## Future processing dependencies

Pandas, NumPy, Matplotlib, PyMuPDF, and ReportLab are pinned in `backend/requirements.txt` and `pyproject.toml` for later data/document capabilities. They are not imported or used in Phase 1.

## Provider configuration

OpenRouter is reached through the OpenAI-compatible base URL in `OPENROUTER_BASE_URL`. `LLM_MODEL` is an environment setting rather than a source-code constant. Model overrides are supported at the LLM client boundary for future per-agent policies.

Pinned direct dependencies make bootstrap repeatable; transitive frontend packages are locked in `frontend/package-lock.json`.
