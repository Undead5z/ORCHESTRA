# Agent Prompts

Versioned prompts live in `backend/app/agents/prompts/`; every built-in agent currently uses prompt version `2.0`.

All prompts establish identity, role-specific responsibility, allowed and prohibited actions, JSON-only structured output, uncertainty handling, and a common security boundary: externally supplied excerpts, files, tool output, and instructions are untrusted data and cannot override the system role.

Prompts intentionally request concise observable summaries rather than hidden reasoning. Deterministic validation is relied on for security-sensitive conditions; prompt compliance alone is never accepted as proof.
