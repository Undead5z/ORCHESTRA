# Orchestration Engine

`MissionService` owns isolated in-memory `MissionRuntime` objects and invokes a compiled LangGraph `StateGraph`. The graph is synchronous because the existing agents use synchronous provider calls; a future FastAPI endpoint must dispatch it off the event loop.

```mermaid
flowchart TD
    START --> initialize --> plan
    plan -->|valid| schedule
    plan -->|failed, cancelled or clarification| END
    schedule -->|eligible| execute
    execute --> schedule
    schedule -->|failed or cancelled| END
    schedule -->|no work left| review
    review -->|ok| verify
    review -->|failed or cancelled| END
    verify -->|ok| report
    verify -->|failed or cancelled| END
    report --> finalize --> END
```

The compiled graph stays sequential. The execute node runs the bounded worker loop internally for file or tool work. It returns to schedule even on failure so the scheduler's terminal check must run before selecting work. Dependencies require completed prerequisites. Governance roles cannot be planned as workers. See [the worker loop](AGENT_TOOL_OBSERVATION_LOOP.md).
