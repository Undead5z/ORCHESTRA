# Agent Responsibilities

Phase 2 implements six independently callable agents. They share `BaseAgent`, the centralized `LLMClient`, typed contracts, usage metadata, and deterministic output validators. They do **not** delegate, schedule, execute tools, retain mission state, or form a LangGraph workflow.

| Agent | Implemented responsibility | Explicit boundary |
| --- | --- | --- |
| Manager | Produces a validated future task plan | Does not delegate or execute tasks |
| Research | Analyzes supplied excerpts and metadata | Does not browse, open files, or invent sources |
| Execution | Proposes declared, permission-labelled tool calls | Does not execute code, shells, tools, or files |
| Critic | Gives actionable quality review | Does not apply corrections |
| Verification | Assesses evidence and preserves deterministic check results | Does not treat LLM judgement as proof |
| Reporting | Composes structured report content | Does not generate artifacts or hide limitations |

Capabilities and permissions are metadata and proposals; deterministic application logic enforces known tool, evidence, dependency, and verification constraints.
