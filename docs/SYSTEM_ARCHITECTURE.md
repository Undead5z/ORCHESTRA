# System Architecture

## Target architecture

```text
React mission control
        │ HTTP / live status
FastAPI API + mission workers
        │
LangGraph orchestration
        │
Manager → Research / Execution → Critic → Verification → Reporting
        │                         │
controlled tool registry     SQLite persistent memory
        │                         │
OpenRouter (OpenAI-compatible)   storage/{missions,artifacts,uploads,logs}
```

This diagram is a target architecture, not a claim that the nodes are implemented.

## Phase 1 components

- `app/core/config.py`: one typed settings source. Its `.env` path is absolute relative to `backend/`, so scripts and the API load it consistently irrespective of current working directory.
- `app/core/llm.py`: common OpenAI SDK client configured for the OpenRouter base URL. The caller can override a model for future agent-specific policies; the default comes from `LLM_MODEL`.
- `app/api/health.py`: non-billable health and configuration routes.
- `app/main.py`: FastAPI composition, CORS for the configured frontend origin, lifespan storage creation, and generic safe error response.
- `frontend/src/pages/StartupPage.tsx`: temporary view that invokes the actual backend health route.

## LLM safety and state

The client creates the SDK with its built-in retries disabled, then applies at most `LLM_MAX_RETRIES` exponential-backoff retries for rate limits, timeouts, connection errors, and transient API errors. Authentication and missing-configuration errors are never retried. It validates non-empty content and records process-local success only after a valid response. Provider exception text is not logged.

`GET /api/health/llm` never contacts OpenRouter. It reports `missing_api_key`, `configured_unverified`, or `verified` only after a successful request from the active process. The standalone check is deliberately separate because it performs a real request.

## Phase 2 agent foundation

`app/agents/base.py` provides one synchronous, dependency-injected execution boundary. The six concrete agents use their own versioned prompts and schemas, while `AgentRegistry` exposes their metadata and `AgentService` invokes exactly one selected agent. `LLMClient.complete_structured` handles JSON parsing, Pydantic validation, bounded correction requests, and usage aggregation. Future asynchronous API routes must run this synchronous client outside the FastAPI event loop.

## Phase 3 orchestration

`MissionService` invokes the compiled LangGraph workflow over isolated in-memory state. The validated Manager plan can schedule only Researcher and Executor runtime tasks. The scheduler is dependency-aware and sequential; Critic, Verifier, and Reporter run as lifecycle-owned stages. Application code enforces routing, lifecycle transitions, budgets, cancellation, and final status. See `ORCHESTRATION_ENGINE.md`.

## Deferred boundaries

No database schema, persistent graph checkpoint, real tool execution, mission worker, authorization, human approval, or complete mission API exists in Phase 3.
