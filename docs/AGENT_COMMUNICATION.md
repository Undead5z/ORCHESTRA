# Agent Communication

The orchestrator builds role-scoped Pydantic inputs rather than forwarding a transcript. Research receives supplied excerpts and metadata; Execution receives dependency output references, role-permitted tools, and trusted results; Critic receives completed output and supplied evidence; Verifier receives deterministic checks; Reporting receives verification and limitations. Handoffs are recorded as mission events. Generated content never becomes trusted tool output.

## Phase 4.2

Workers receive observations from the dispatcher and direct dependencies. The graph records supplied result IDs separately from proposed decisions. Governance inputs include successful evidence and failed attempts. Extracted text has data status only.
