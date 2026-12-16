# Phase 2.1 Reliability Verification

**Verification date:** 2026-12-16
**Live generation budget:** 25 maximum. This remediation used 2 generation requests: one per approved explicit candidate. No agent verification requests were made after both candidates returned 429.

## Investigation summary

The prior empty-content events were not assumed to have one cause. The LLM client now creates sanitized diagnostics for absent choices, null/empty final content, finish reason, provider model/ID, provider usage, and reasoning-token metadata. It deliberately does not read or expose hidden reasoning. The Phase 2.1 live evidence established a new external blocker: both approved explicit zero-cost models returned rate-limit errors on their first basic-text request.

This confirms neither model can currently be live-verified. It does not prove that the prior empty content was caused by rate limiting; possible earlier contributors remain provider routing variability or failed upstream generation. The earlier `openrouter/free` request selected different providers across calls, which remains a confirmed routing characteristic.

## Changes

- Added `LLMDiagnostic`, safe empty/no-choice/truncation classification, usage preservation, reasoning-token capture, and request-budget enforcement to `LLMClient`.
- Added modes `auto`, `prompt_json`, `json_object`, and `json_schema`; legacy `json`/`native` configuration values normalize safely.
- Kept `auto` on prompt JSON until native compatibility is positively verified.
- Compacted prompt schemas by removing display-only fields while retaining types, enums, required fields, nested definitions, Pydantic validation, and deterministic semantic rules.
- Added `check_model_compatibility.py` and bounded `check_agents.py` generation budgets.
- Added regression tests for reasoning-only/empty responses, absent choices, truncation, request budgets, and JSON-object formatting.
- Fresh FastAPI smoke check passed: `/api/health`, `/api/health/llm` (`configured_unverified` in a new process), and `/docs` each returned HTTP 200. The health route did not make a provider request.

## Compatibility attempts

| Candidate | Catalog status | Basic text request | Structured tests | Verdict |
| --- | --- | --- | --- | --- |
| `google/gemma-4-26b-a4b-it:free` | Listed, text, zero price | 429 rate limited | Not attempted | Pending external availability |
| `google/gemma-4-31b-it:free` | Listed, text, zero price | 429 rate limited | Not attempted | Pending external availability |
| `openrouter/free` | Not re-invoked in this remediation | Not re-invoked | Not re-invoked | Existing configuration retained |

No local `.env` model change was made: a model is selected only after passing actual compatibility tests. No reasoning request parameter was sent because no verified model-specific reasoning policy was established.

## Remaining acceptance blocker

All six agents require independent live structured responses. Wait for rate limits to clear, run the primary compatibility command, select it only if it passes, then run `scripts/check_agents.py --all`. Phase 2 remains uncommitted until those mandatory checks pass.
