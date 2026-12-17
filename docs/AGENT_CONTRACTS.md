# Agent Contracts

## Shared execution contract

Each `BaseAgent.run(payload, context)` validates its Pydantic input, calls `LLMClient.complete_structured`, validates output against a role-specific schema, applies deterministic role rules, and returns `AgentExecutionResult`.

Metadata records ID, role, request/mission/task IDs, requested and provider model, timestamps, duration, actual token usage, transport/correction counts, status, and a sanitized failure. Agents use synchronous interfaces in Phase 2; future FastAPI routes must use a worker thread or async client to avoid event-loop blocking.

## Role contracts

- **Manager:** `ManagerInput → ManagerOutput`; rejects duplicate IDs, unavailable roles/capabilities, missing/self/cyclic dependencies, and plans exceeding `MAX_PLAN_TASKS`.
- **Research:** `ResearchInput → ResearchOutput`; all source IDs must come from supplied evidence, and non-inference findings require evidence IDs.
- **Execution:** `ExecutionInput → ExecutionOutput`; proposed calls must name supplied tools and declared permissions. Statuses never represent an executed operation.
- **Critic:** `CriticInput → CriticOutput`; approval cannot coexist with defects; revisions must be actionable.
- **Verification:** `VerificationInput → VerificationOutput`; provider output must preserve supplied deterministic checks. Failed/unverified mandatory checks cannot pass.
- **Reporting:** `ReportingInput → ReportingOutput`; source/artifact references must be supplied and inconclusive verification must remain visible.

The detailed Pydantic models are in `app/schemas/{agents,tasks,evidence,verification}.py`.

## Phase 4.2

WorkerDecision supports request_tools, complete_task, recoverable_problem and blocked. TaskDefinition.operations optionally binds tool IDs to argument subsets. Local file planning defers argument discovery to workers. The application validates proposals against the registry and accepted task before changing task status.

PageCitation binds an extractive finding to a source_id, result_id and page. The guard requires the normalized quote on that exact page, checks dispatcher ownership and renders the accepted citations. This checks provenance only. Existing inline citation contracts remain supported.

## PDF acceptance update

GovernanceInput carries validated_research with task identity, requirement, status, rendered text, limitations and validated PageCitation entries. The report retains these separately from model-authored prose. The local completion schema requires a nonempty citation array for fully read single-source PDF research.

## Latest PDF verification, December 17

For completed cited research, Critic receives the rendered text directly and typed findings separately. PDF tool summaries strip outer whitespace around extracted text. Dispatcher records retain original text.
