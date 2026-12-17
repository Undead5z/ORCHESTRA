# Latest PDF verification, December 17

**Open.** Dataset mission d60d84df8e2b4321bd113f7e7a1cba8f remains accepted and was not rerun. The prior incompatible Manager plan was rejected before worker scheduling in a controlled regression. Mixed PDF and CSV inputs retained dataset capabilities. Full and contiguous extraction enabled citation mode while gaps, foreign files and failed reads did not.

Live document-mission_e5bf6be57ce141c38ea23cdfdd06fcd6.json used one Researcher task with read_pdf only. Result result_c38f52823a1b4c33ae1dba4901c4126a for file_49eb265146124ff980eda924dfdf2214 supported Orchid 42 deliveries on page 1 and Cedar 76 on page 2. The application accepted both citations. Critic requested revision for escaped formatting. The mandatory check passed but Verification was inconclusive. Reporter completed a correct cited summary with the formatting limitation. Final status partially_completed, script exit 1. The review input had embedded Python dictionary representations inside JSON. Subsequent direct rendering passed offline tests only.

Elapsed 48.125 seconds. Six actual calls matched six reservations, zero corrections, 6686 prompt plus 1522 completion tokens, 8208 total. Cumulative 54 of 56 with 26 of 80 overall remaining. Both health routes returned HTTP 200. Pre-live and final suites passed 211 with one Windows symlink skip and 22 warnings. Dependency checks and all 18 tools passed twice. Frontend lint and build passed. All regression commands exited 0.

## Earlier records

# PDF acceptance update

**Open.** The saved dataset success d60d84df8e2b4321bd113f7e7a1cba8f remains valid and was not repeated. Its six requests used 11191 tokens. The earlier partial PDF trace lacked governance decisions, so its precise cause remains unknown.

The governance inputs now share validated findings, task requirements and rendered text. Previously Reporter lacked the structured associations and Critic could receive empty requirements. The harness saves the actual reviews, verification, report, finalization flags and exit code.

Live document-mission_f467485b3705430db414e88c9cdc8c25.json ended awaiting_tools, exit 1. Both health routes returned 200. The Manager requested read_pdf, inspect_file, inspect_csv and check_missing_values. The CSV requirements prevented the single-reader citation contract. read_pdf returned Orchid 42 deliveries on page 1 and Cedar 76 on page 2. Researcher supplied the result ID without page citations. The guard rejected completion. Critic requested revision for missing structured findings and an apparent unexecuted tool. The tool actually succeeded. Verification failed the mandatory task_task_01 check. Reporter repeated the facts with in_progress status. No validated summary was available.

Six actual Ollama requests matched six reservations, zero corrections, 6218 prompt and 1486 completion tokens, 7704 total, 35.39 seconds. Cumulative consumption is 48/52 and 32 of 80 remain overall. Four slots cannot cover another six-call mission.

After this run the planner filtered incompatible file tools and the Researcher recognized complete multi-range reads. These fixes have deterministic coverage only. No claim of general semantic verification is made. The pre-live suite passed 205 with one skip. Final pytest -v -rs passed 206 with one Windows symlink skip and 22 warnings. pip check, all 18 tools, frontend lint and build passed. All five final commands exited 0. New tests cover positive and negative governance handoffs, saved outputs, ledger exhaustion and single-PDF planning with separate page reads.

## Earlier closure record

# Phase 4.2 closure verification

**Open.** Dataset acceptance passed. The PDF worker passed its citation guard but governance left the mission partially completed. Phase 4.3 remains blocked.

The previous 24 reservations were preserved. Slots 25 through 42 account for 18 of the additional 20 requests. Two remain under the cumulative limit of 44. Phase 4 has 38 of 80 remaining. No full rerun fits in two calls.

| Mission | Exit | Logical calls / requests | Corrections | Prompt / completion / total tokens |
|---|---:|---|---|---|
| 38770ba0fde44260b4d3426dcb59d24b | 1 | unknown / 6 | unknown | unavailable |
| d60d84df8e2b4321bd113f7e7a1cba8f | 0 | 6 / 6 | 0 | 8945 / 2246 / 11191 |
| e6e0565350d8432a9e22f29e159fe1af | 1 | 6 / 6 | 0 | 5568 / 1542 / 7110 |

The first completed dataset lifecycle encountered a missing file ID argument in the harness before trace serialization. Only its ledger survives. The corrected harness now saves validation errors. The repeat planned one Executor task, inspected six rows and four columns, calculated revenue statistics and grouped by product using sum and an extra maximum in the first batch. The next decision cited all four results and correctly reported 272500 total, Laptop 250000, Keyboard 13500 and Mouse 9000. Laptop led. The inspected rows contained 32 units.

The PDF Manager planned one Researcher task. read_pdf supplied both pages. The worker cited file_f9b59ec4c3674feb8ee3241c59cdc1cc and result_21ee017144df435891080f9350f28c4f for Orchid 42 deliveries on page 1 and Cedar 76 on page 2. The report requested revision for a missing structured summary. The original trace omitted the internal review and verification outputs, so the exact finalization condition is unknown. The subsequent change passes validated structured findings to review and verification and preserves both governance outputs in future traces. This change passed deterministic tests only.

The pre-live gate passed 201 tests with one skip, pip check and 18 tools. Final verification passed 202 tests with one Windows symlink skip and 22 warnings. pytest -v -rs, pip check, check_tools.py, npm.cmd run lint and npm.cmd run build exited 0. Both health endpoints returned 200. New cases cover structured page associations and rejection, ledger limits, redundant capabilities, completion mode, governance evidence and input validation.

## Historical verification before closure


**Not accepted.** Both live scenarios failed acceptance. No Phase 4.3 work or Git staging, commit or push.

## Reproduction and baseline

The initial master checkout at c10fcbdc0689a612c901989989fd0ff532302880 already contained tracked and untracked Phase 4 work. The initial sandbox run had 31 failures, 127 passes and one skip. Long temporary paths caused file creation errors. Setting process TMP and TEMP to the absolute repository storage directory gave 158 passed and one skipped before implementation. PowerShell blocked the npm script wrapper, so npm.cmd ran the same package scripts.

| Check | Baseline | Final | Final exit |
|---|---|---|---|
| Backend virtualenv pytest | 158 passed, 1 skipped | 194 passed, 1 skipped, 22 warnings | 0 |
| pip check | clean | clean | 0 |
| scripts/check_tools.py | 18/18 | 18/18 | 0 |
| npm.cmd run lint | passed | passed | 0 |
| npm.cmd run build | passed | passed | 0 |

The successful baseline checks all exited 0. The final pytest command used -v -rs. Windows could not create a symlink in test_workspace_rejects_cross_mission_and_symlink_escape at tests/test_workspace_integrity.py line 50. The seven publication boundary tests and the original two graph regressions passed. SHA-256 before and after matched.

- test_actual_executor_integration.py 27E7F3A905F0A0FB4097C06CC61A5643F951B27FC0D556B9E51E6CB3D0CF4F1E
- test_agent_tool_observation.py C9A65FD460FBCB1502ECDC3706F45BBF07BCF452EE0ABBC7CDE3F2937BBDB382

## Live Ollama evidence

The host reported qwen2.5:7b (845dbda0ea48). The existing context was 4096. Both /api/health and /api/health/llm returned 200 with healthy and local_model_available. The host loopback worked outside the sandbox. No provider switch occurred.

From backend the virtualenv Python ran scripts/check_agent_tool_loop.py both --limit 9 and then scripts/check_agent_tool_loop.py dataset --limit 9. Both commands exited 1. The retry used a one-task mission ceiling, registry argument names and grouped-field ordering. The Manager still chose the plan and the worker chose calls. All 24 slots were used. The ignored storage/phase42 directory contains request reservations, fixture files, JSON traces and the final pytest transcript. Do not remove the reservations to rerun within this allocation.

| Run | Status | Logical calls | Requests | Corrections | Prompt | Completion | Known total | Handler starts | Iterations | Seconds |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dataset | failed | 8 | 9 | 0 | 17981 | 3150 | 21131 | 7 | 7 | 154.922 |
| document | awaiting_tools | 6 | 6 | 0 | 6033 | 1494 | 7527 | 1 | 2 | 50.828 |
| dataset | failed | 9 | 9 | 0 | 21847 | 2700 | 24547 | 8 | 8 | 88.360 |

The initial dataset run has incomplete token metadata. Its four-task plan encountered malformed group arguments and repeated calls. Its final worker invocation hit the scenario limit. The retry obtained the right data but kept asking for operations after the requested analysis, including charts. It exhausted its budget without a completion proposal. The grouped rows imply Laptop leads. No accepted model conclusion established that ranking.

The PDF plan also required inspect_file and read_text, which were not performed. The latter does not support PDF. The Researcher returned the right two facts and the read_pdf result ID but omitted source and page citations. The application rejected completion. No external facts were verified.

### dataset-mission_b18f8238803344d9b03668ff3bc9bc39.json

Inspect the supplied sales dataset, calculate total revenue, determine revenue by product and identify the highest-revenue product using actual tool results.

manager, executor, executor, executor, executor, executor, executor, executor

inspect_csv (succeeded), calculate_statistics (succeeded), group_data (rejected), calculate_statistics (succeeded), group_data (rejected), calculate_statistics (succeeded), group_data (rejected), calculate_statistics (succeeded), group_data (rejected), calculate_statistics (succeeded), group_data (succeeded), calculate_statistics (rejected)

### document-mission_abab8261bd41498da8d442e9699a020b.json

Read the supplied PDF, identify the key findings and provide an accurate structured summary with source and page references.

manager, researcher, researcher, critic, verifier, reporter

read_pdf (succeeded)

### dataset-mission_6399c62814fe40d9b09544ceca5c642e.json

Inspect the supplied sales dataset, calculate total revenue, determine revenue by product and identify the highest-revenue product using actual tool results.

manager, executor, executor, executor, executor, executor, executor, executor, executor

inspect_csv (succeeded), calculate_statistics (succeeded), group_data (succeeded), filter_data (succeeded), calculate (rejected), generate_chart (succeeded), generate_comparison_chart (succeeded), calculate (rejected), list_input_files (succeeded), inspect_file (succeeded), calculate_statistics (rejected)

## Sanitized evidence

- Live Executor observation from the retry, returned on the next decision, included calculate_statistics succeeded, column revenue, count 6, sum 272500. The group_data observation contained Keyboard 13500, Laptop 250000 and Mouse 9000.
- Live Researcher observation result_2c5379f8c36e49699bd79a321ff11038 included page 1 ?Orchid recorded 42 deliveries.? and page 2 ?Cedar recorded 76 deliveries.? The returned outcome omitted citations and triggered completion_rejected.
- Controlled external I/O, actual structured generation logic, test_correction[limits0] recorded 7 requests including 1 correction, 70 prompt and 28 completion tokens. The 2-request and 28-token caps independently prevented a correction.
- Controlled test_group_coverage[aggregate] observed actual statistics and grouped rows, dispatched through ToolExecutor. All three cited results passed the guard and the mission completed. A mean in place of a required sum and extra tool requests both failed acceptance.

## Limits and changes following live attempts

The final coverage check removes further Executor tools once required operations have evidence and requests completion or blockage. A citation reminder and omitted PDF end-page handling were also improved. These changes have deterministic coverage only. The final version has no new live pass. Remaining constraints include phrase-based legacy requirement inference, limited handling of complex multi-input requirements, partial long evidence summaries, cooperative interruption and unknown token counts for missing provider metadata. The guard verifies operations and citation scope, not semantic truth. No durable publication transaction is claimed.

## Executed new graph cases

All 36 passed using controlled provider I/O or local schema checks. The suite uses actual graph nodes, agents and deterministic tools.

- tests/test_phase42_graph.py::test_reject_evidence[missing] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[unrelated] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[wrong] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[failed] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[fake] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[path] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[pdf_missing] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[pdf_other] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[pdf_wrong_page] PASSED
- tests/test_phase42_graph.py::test_reject_evidence[pdf_uncited] PASSED
- tests/test_phase42_graph.py::test_foreign_result PASSED
- tests/test_phase42_graph.py::test_stop[shell] PASSED
- tests/test_phase42_graph.py::test_stop[pdf_forbidden] PASSED
- tests/test_phase42_graph.py::test_stop[cancel] PASSED
- tests/test_phase42_graph.py::test_stop[deadline] PASSED
- tests/test_phase42_graph.py::test_stop[iteration] PASSED
- tests/test_phase42_graph.py::test_stop[transport] PASSED
- tests/test_phase42_graph.py::test_correction[limits0] PASSED
- tests/test_phase42_graph.py::test_correction[limits1] PASSED
- tests/test_phase42_graph.py::test_correction[limits2] PASSED
- tests/test_phase42_graph.py::test_evidence_flow[pdf] PASSED
- tests/test_phase42_graph.py::test_evidence_flow[recover] PASSED
- tests/test_phase42_graph.py::test_evidence_flow[handoff] PASSED
- tests/test_phase42_graph.py::test_evidence_flow[blocked] PASSED
- tests/test_phase42_graph.py::test_chain[batch] PASSED
- tests/test_phase42_graph.py::test_chain[derived] PASSED
- tests/test_phase42_graph.py::test_shared_limits[max_tasks] PASSED
- tests/test_phase42_graph.py::test_shared_limits[max_steps] PASSED
- tests/test_phase42_graph.py::test_shared_limits[max_agent_calls] PASSED
- tests/test_phase42_graph.py::test_shared_limits[max_generation_requests] PASSED
- tests/test_phase42_graph.py::test_group_coverage[aggregate] PASSED
- tests/test_phase42_graph.py::test_group_coverage[excess] PASSED
- tests/test_phase42_graph.py::test_group_coverage[wrong_group] PASSED
- tests/test_phase42_graph.py::test_text_inputs[txt] PASSED
- tests/test_phase42_graph.py::test_text_inputs[md] PASSED
- tests/test_phase42_graph.py::test_local_covered_contract PASSED
