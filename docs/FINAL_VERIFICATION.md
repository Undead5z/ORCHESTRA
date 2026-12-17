# Final verification · 17 December 2026

## Submission decision

Ready for the local college demonstration under the independent evidence criterion. The live mission remains **partially_completed**. The Critic requested revision and the Verifier was inconclusive. Model commentary disputed the total. The executor, independent CSV calculation, grouped sums and downloaded evidence report all agree. There was no mission failure or missing deliverable. The report explicitly says review pending and excludes the disputed prose.

## Genuine CSV run

Chrome opened http://localhost:5173. The test browser routed API traffic to a separate Uvicorn instance on loopback port 8023 running the actual FastAPI app with the ledger-counting LLMClient subclass. It used local Ollama qwen2.5:7b. No saved responses were used for this run. The production startup path retains normal per-mission budgets.

Mission `mission_adfb6c2782c847e19ccddbdab716acea` used the [sales objective](../demo/DEMO_OBJECTIVES.md) with both outputs enabled. The Manager created one Executor task. It completed with four evidence references. Eight tool executions included CSV inspection, statistics, two group operations, chart and PDF generation and two validations. Six generation attempts, zero corrections and 11,661 tokens were recorded. Slots 74 through 79 belong to this mission. One of 80 remains unused.

| Check | Value |
| --- | ---: |
| Revenue across six rows | 272,500 |
| Laptop, highest grouped sum | 250,000 |
| Keyboard | 13,500 |
| Mouse | 9,000 |
| Units, independent input check only | 32 |

Statistics reference `result_99a110db04854f319582a41dbad02528` and grouped sum `result_12851c65621b4f76ad5bf1bf7db04d42` appear in the live results. The separate maximum operation measures individual rows. Both downloads were opened and visually inspected. The two-page PDF has source identification and an embedded comparison chart. Original downloads stay in ignored storage.

| Live artifact | SHA-256 |
| --- | --- |
| PNG | `ccb13753dc25e4b28aed947b082c332531e6007e94b9f02deb03204e147941c1` |
| PDF | `48156d68d460da5e73bf00523d719d7e9b7edcbae61825e0a6d7fcbf3dcb9477` |

## Screenshots from the live session

[Landing](screenshots/landing.jpg) · [Dashboard](screenshots/dashboard.jpg) · [Creation](screenshots/create.jpg) · [Workspace](screenshots/workspace.jpg) · [Results](screenshots/results.jpg) · [Chart](screenshots/preview.jpg) · [PDF page 1](screenshots/report-1.png) · [PDF page 2](screenshots/report-2.png) · [History](screenshots/history.jpg) · [Agents](screenshots/agents.jpg) · [Settings](screenshots/settings.jpg)

## Separate controlled checks

Saved model responses with real PDF upload, extraction and report generation verified [research_demo.pdf](../demo/research_demo.pdf). The downloaded review-pending PDF cited Orchid 42 on page 1 and Cedar 76 on page 2. No live PDF inference was repeated. Earlier partial live outcomes are retained in [Local demo](LOCAL_DEMO.md). Deterministic tests covered unsupported shell operations, cross-mission artifact denial, cancellation and workspace boundaries.

## Regression

- Backend pytest passed 217 with 22 warnings. Windows could not create the symlink in test_workspace_integrity.py, so one test was skipped. An isolated rerun with the sandbox default temporary directory failed four file tests. The full suite passed both with a workspace temporary directory and with normal Windows access.
- pip check found no broken requirements. All 18 standalone tools passed.
- Frontend lint and production build passed. Chrome checked navigation, mobile drawer, theme switching, loading, upload, polling, task events, results, previews and downloads. Earlier controlled checks covered widths from 390 to 1440 pixels.
- Application and model health passed. The Windows launcher detected existing services and its launch commands started both servers on alternate test ports.
- One active mission at a time. History and download authorization expire on restart. Model review can disagree with evidence. Preserve the status and use the underlying sources during presentation.

## Reliability recheck after submission

The running API for `mission_201781fa6f9b4fd3bd9421e1f0321f40` showed correct statistics and grouped sums before a chart, an unrequested export, file inspection and repeated statistics and grouping consumed the eight task executions. The next chart proposal hit the limit. The task never accepted evidence and no authorized report was delivered.

One fresh browser mission, `mission_d889ed326c9a42508f83f15aa6553b16`, used the normal localhost application and qwen2.5:7b with both output flags. Its objective was “Analyze the supplied sales dataset, calculate total revenue and revenue by product, identify the highest-revenue product, and generate a comparison chart and PDF report.”

The Executor completed one of one tasks with three calls (inspection, statistics and grouped sum). Delivery and validation used four separate calls. Independent CSV totals matched the task and PDF. Laptop led at 250,000, followed by Keyboard at 13,500 and Mouse at 9,000, for 272,500 overall. Both browser downloads matched the artifact SHA-256 values. The review flagged a missing chart before publication. The downloaded two-page PDF contains the chart on page two. Status remained partially_completed with revision requested and verification inconclusive.

This run used seven local generation requests, zero corrections and 12,530 tokens outside the historical ledger, which stayed at 79. A poll during delivery exposed partial status before files were ready. After the run, publication ordering was corrected and tested deterministically for both approved and partial outcomes. No second live generation run was made.

## Governance and delivery investigation

The running API for mission `52d0cbbc8f054882ba2b2512654e46dc` (ID suffix) recorded a rejected proposal at event 24, before authorization. It did not include the invalid field. The corrected grouping succeeded at event 34. Review ran at events 38–45. Both files were generated and validated at events 50–55, after review. The old review context mixed rejected attempts with accepted evidence and asked for deliverables before publication.

The updated process keeps the event history, presents accepted records to the reviewers, checks source statistics and group membership independently, and separates publication from content review. Missing or corrupt mandatory files block completion. Original model verdicts remain visible. The results page distinguishes recovered attempts and review notes from unresolved requirements.

The first five local browser checks on intermediate builds remained partial. Each used the supplied CSV and requested both outputs. Their individual Ollama generation counts are separate from the historical ledger.

| Mission ID suffix | Calls | Review issue investigated |
| --- | ---: | --- |
| 55b6a40c8fca4c6293492d0ef16a75d6 | 5 | Candidate lacked explicit references |
| e019a3c6bfd842089b53a9feb46a9a79 | 6 | Disputed presence of a group |
| a33d0d35f27d404a8edce37357f16e85 | 7 | Suggested additional monthly grouping |
| 4a7ff336153342aa962d012f0f2abdec | 6 | Empty review evidence list |
| ab6f02440326423294a892a98733fa66 | 6 | Disputed completeness of grouped values |
| 057572a1f3f24574a92a7fa92b066528 | 7 | Disputed support for individual product amounts |

The sixth genuine browser run remained partially completed. Its initial grouping proposal was rejected for invalid arguments and the corrected grouping was accepted. Both authorized files were downloaded and their hashes matched. The PDF included the chart, all three product amounts, the 272,500 total and the Laptop ranking. These six normal local runs used 37 calls in total, separate from the unchanged 79 historical slots.

After the final reconciliation adjustment, a controlled integration run with the same sales CSV, recorded objections and deterministic provider responses completed and produced both files. This was not a new live success. Unknown or mixed review objections can still result in partial completion. The final regression had 236 passes and one Windows symlink skip. All 18 standalone tools, pip check, frontend lint and production build passed.

## Source-verified CSV analysis, 18 December 2026

Mission `mission_2b8b614fc5f04657a1f3df5139b04b7b` had matching product amounts in the CSV, dispatcher output and candidate. The candidate ranked products by amount while the tool listed them alphabetically. The review disputed those same amounts. No mandatory application check was marked unresolved.

A fresh Chrome run of the same objective with sales_demo.csv and both options enabled completed as `mission_e2842820e3214e26b566b7c71046c856`. Ollama qwen2.5:7b used six local generations, 12,768 tokens and zero corrections. The historical ledger remained at 79 slots. Both reviewers returned observations, producing raw revision_required and inconclusive labels. The independent checks confirmed the figures and there were no unresolved qualitative issues.

The total was 272,500. Laptop led with 250,000, followed by Keyboard at 13,500 and Mouse at 9,000. Both browser downloads matched their registered SHA-256 hashes. The two-page PDF contained the grouped figures, source and calculation references, and the comparison chart.

Regression checks passed with 254 tests and one skip, 18 of 18 standalone tools, pip check, frontend lint and the production build.
