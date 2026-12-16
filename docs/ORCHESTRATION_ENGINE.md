# Phase 3 Orchestration Engine

`MissionService` owns isolated in-memory `MissionRuntime` objects and invokes a compiled LangGraph `StateGraph`. The graph is synchronous because the existing agents use synchronous provider calls; a future FastAPI endpoint must dispatch it off the event loop.

```mermaid
flowchart LR
  I[initialize] --> P[plan manager]
  P -->|valid plan| S[schedule]
  P -->|clarification/failure/cancel| E((end))
  S -->|ready task| X[execute worker]
  X --> S
  S -->|all processed| C[critic]
  C --> V[verify]
  V --> R[report]
  R --> F[finalize]
  F --> E
```

Only deterministic routes select graph nodes. Manager plans are validated by its existing typed contract; Phase 3 only schedules Researcher and Executor work. Critic, Verifier, and Reporter are lifecycle stages and cannot be recursively scheduled by a plan. Tool declarations are future Phase 4 proposals only.
