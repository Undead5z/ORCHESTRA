# Shared Mission State

Each `MissionRuntime` is keyed by an application-generated mission ID in `MissionService`; state is not shared across missions and is not persistent. The single `runtime` value is the LangGraph state. It contains validated input/configuration, plan, runtime tasks, compact structured outputs, proposed calls, review/verification/report, metrics, cancellation state, and sanitized ordered events. It excludes credentials and hidden reasoning.
