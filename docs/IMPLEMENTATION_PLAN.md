# Implementation Plan

This is the intended sequence. Items 1–3 are implemented; Phase 3 adds bounded in-memory LangGraph execution.

1. **Project initialization and AI connectivity — implemented**
   - Monorepo layout, local environments, typed settings, FastAPI health checks, centralized OpenRouter client, temporary frontend, storage directories, tests, and documentation.
2. **AI foundation and specialized agents — implemented and verified**
   - Typed contracts, prompts, capability policies, structured-output validation, provider-independent Ollama/OpenRouter support, and all six agent implementations are present. `qwen2.5:7b` passed compatibility checks and genuine all-agent local verification; see `PHASE_02_VERIFICATION.md`.
3. **Multi-agent orchestration engine — implemented**
   - Compiled LangGraph state graph, deterministic lifecycle/routing, validated Manager plans, sequential dependency scheduling, scoped handoffs, budgets, cancellation, events, and in-memory MissionService. Persistence and resumability remain deferred.
4. **Real tool registry and execution — planned**
   - Introduce allowlisted tools, input/output schemas, permissions, audit records, and bounded execution.
5. **Autonomous correction and verification — planned**
   - Feed critique and independent verification into bounded correction loops.
6. **Database and persistent memory — planned**
   - Add SQLAlchemy models, migrations, mission state, artifacts, source provenance, and retention policy.
7. **Backend API and mission worker — planned**
   - Add authenticated mission APIs, queue/worker lifecycle, streaming status, cancellation, and approval gates.
8. **Complete frontend implementation — planned**
   - Replace the startup page with accessible mission-control workflows and live execution monitoring.
9. **Security, reliability and testing — planned**
   - Threat model, secret management, authorization, observability, fault injection, integration and end-to-end tests.
10. **Final deployment and demonstration — planned**
    - Production packaging, deployment configuration, runbook, demo missions, and operational acceptance.

## Phase gate

Phase 1 live provider verification was completed on 2026-12-16. Phase 2 still must not start by simply filling placeholder directories; it requires explicit authorization and approved next-phase contracts.
