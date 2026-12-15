# ORCHESTRA Project Overview

## Objective

ORCHESTRA will become a functional autonomous multi-agent digital workforce. A user objective will be decomposed, delegated to specialized agents, executed through controlled tools, critiqued, independently verified, and reported with a persistent audit trail.

## Agent roles (planned)

1. **Manager Agent** — interprets the objective, builds a plan, and assigns work.
2. **Research Agent** — gathers evidence and preserves sources.
3. **Execution Agent** — performs approved, bounded tool actions.
4. **Critic Agent** — assesses gaps, quality, and unsafe assumptions.
5. **Verification Agent** — validates evidence and completion independently.
6. **Reporting Agent** — formats outcomes, limitations, and provenance.

## Phase 1 delivered scope

Phase 1 creates the repository layout, local development environments, FastAPI foundation, typed configuration, OpenRouter-compatible client, explicit live connectivity checker, startup frontend, ignored runtime storage, and tests. It does not execute objectives and it contains no agent prompts or graphs.

## Success definition

The API can start with or without an OpenRouter credential, clearly reports configuration state without polling the provider, and can perform a deliberate real check when an operator supplies a key. The temporary frontend uses the actual health API rather than simulated status.
