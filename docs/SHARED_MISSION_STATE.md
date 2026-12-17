# Shared Mission State

Each `MissionRuntime` is keyed by an application-generated mission ID in `MissionService`; state is not shared across missions and is not persistent. The single `runtime` value is the LangGraph state. It contains validated input/configuration, plan, runtime tasks, compact structured outputs, proposed calls, review/verification/report, metrics, cancellation state, and sanitized ordered events. It excludes credentials and hidden reasoning.

## Phase 4.2

Runtime inputs hold opaque metadata. Decisions, tool results and accepted interpretations have separate collections. Mission events correlate invocation IDs and result IDs. Worker completion references are checked against the dispatcher and runtime task. Only the live verification harness retains sanitized fixture traces across processes.
