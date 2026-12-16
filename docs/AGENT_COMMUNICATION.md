# Agent Communication

The orchestrator builds role-scoped Pydantic inputs rather than forwarding a transcript. Research receives supplied excerpts and metadata; Execution receives dependency output references, declared future tools, and trusted results; Critic receives completed output and supplied evidence; Verifier receives deterministic checks; Reporting receives verification and limitations. Handoffs are recorded as mission events. Generated content never becomes trusted tool output.
