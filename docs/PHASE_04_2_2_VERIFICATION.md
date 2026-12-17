# Phase 4.2.2 Verification

Artifacts now remain invocation-private in `temporary` staging. The dispatcher validates output/result size/deadline/cancellation before `publish_invocation` moves and registers artifacts. Focused boundary tests (7) instrument the registry boundary and pass; worker-decision contract tests (14) pass. Full backend suite: 146 passed, 1 skipped.

`ResearchAgent.decide(...)` and `ExecutionAgent.decide(...)` call the existing `LLMClient.complete_structured` pathway with `WorkerDecision` as the response model while retaining legacy `run(...)` contracts. They accept role-scoped tool definitions and trusted observations; unavailable tool proposals are rejected. `TrustedToolObservation` is constructed from `TrustedToolResult`; worker output cannot create authoritative execution identity. Focused worker invocation tests: 10 passed. Observation-loop routing remains Phase 4.2.3.
