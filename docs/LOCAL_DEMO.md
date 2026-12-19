# College presentation guide

See the [six presentation recipes](../docs/PRESENTATION_DEMO_GUIDE.md) for current objectives, output switches and independent checks. Earlier run outcomes below are historical.

1. Start Ollama and double-click **start.cmd**. Open http://localhost:5173. In Settings show the local model and backend readiness.
2. Explain the six roles in Agents & Tools. Open Mission Control and choose **Analyze a CSV dataset**.
3. Attach [sales_demo.csv](../demo/sales_demo.csv). Use the [analysis objective](../demo/DEMO_OBJECTIVES.md). Check both deliverables. Starting a new mission uses local inference. Use the [recorded live run](FINAL_VERIFICATION.md) to present without generating again.
4. Follow the Manager plan, assigned task and tool events. In Results compare the grouped sums to the input. Laptop leads at 250,000 of 272,500. Explain that the model disputed the total in the recorded run. The application retained partial status.
5. Preview the chart and download the PDF. Show the evidence and source on page one and chart on page two. Reopen from History before closing the servers.
6. For the document example, show [research_demo.pdf](../demo/research_demo.pdf) and explain the saved-response citation check. No second live demonstration is needed.

## Manual startup

Use one backend process with Ollama running locally and the configured qwen2.5:7b installed. From backend run .venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000. From frontend run npm.cmd run dev -- --host localhost --port 5173. VITE_API_URL is the backend origin without /api. Open http://127.0.0.1:8000/docs for interactive OpenAPI. Open http://localhost:5173 in your browser. Restart Vite after changing frontend/.env.

## Browser walkthrough

1. From the landing page, open Mission Control. Check Settings for backend and Ollama readiness. Agents & Tools lists the six roles and current tool permissions.
2. Choose a dashboard template or New Mission. Edit the objective, attach files and select outputs. The chart requires suitable grouped data. Each file uploads as raw bytes after creation. Retry on the same form to reuse the mission and skip acknowledged files. Keep this tab open until execution starts.
3. The workspace polls the combined result every 1.5 seconds until terminal status. Inspect agent activity, task dependencies and filtered events. Cancellation is cooperative.
4. Open View results. Check verdicts, numerical tables and citations before expanding unverified report text. Preview PNG or PDF files and download authorized artifacts. History supports search and status filters until restart.

## Frontend API additions

GET /api/capabilities returns upload limits and available registry entries with categories and authorized roles. MissionSummary adds created_at and artifact_count. MissionResult adds tool_executions, successful numerical_results from calculation, statistics and grouping tools, review_verdict and verification_verdict. These are read-only projections. Artifact authorization remains a separate check.

## API details

 The tests use FastAPI TestClient and the local Vite origin header.

All mission URLs start with /api/missions. Send JSON to POST the collection, then use the returned mission_id as {id}. Example body for a grouped comparison follows.

    {"objective":"Inspect the supplied sales dataset, calculate total revenue, determine revenue by product and identify the highest-revenue product using actual tool results.","pdf_report":true,"comparison_chart":true}

Use pdf_report for reports and comparison_chart for single-key grouped CSV comparisons. These flags request deterministic delivery after analysis. Keep the objective focused on analysis. Optional text supplies an inline excerpt up to 12000 characters. No client-supplied tool evidence or runtime controls are accepted.

| Method and suffix | Contract |
|---|---|
| GET collection | Newest first MissionSummary array |
| POST collection | 201 MissionSummary with mission_id, title, objective, status, task_counts and limitations |
| POST /{id}/inputs?filename=sales.csv | 201 raw File bytes, one per request, simple ASCII CSV, PDF, TXT or MD filename. Returns file_id, filename, media_type, size_bytes and sha256 |
| POST /{id}/start | 202 summary. One execution at a time, no queue. Poll every 1-2 seconds |
| GET /{id} | Summary |
| GET /{id}/tasks | RuntimeTask array including definition, status, output and evidence_references |
| GET /{id}/events | Ordered sequence, timestamp, event_type, summary, agent_role, task_id and metadata. Use sequence to deduplicate |
| GET /{id}/result | MissionResult with summary, tasks, report, failure, metrics and events |
| POST /{id}/cancel | 202 cooperative cancellation. An in-flight call can finish first |
| GET /{id}/artifacts | Authorized artifact_id, filename, media_type, size_bytes, sha256, invocation_id, tool_id and source_refs |
| GET /{id}/artifacts/{artifact_id} | Attachment bytes after ownership and integrity checks |

Use fetch(url,{method:'POST',body:file}) for raw uploads. Health routes are GET /api/health and /api/health/llm. Errors use detail with a string or validation array. Unknown resources return 404, busy or frozen state 409, too large 413, invalid input 422, unavailable local configuration 503.

Roles are manager, researcher, executor, critic, verifier and reporter. Active states include created, planning, executing, reviewing, verifying and reporting. Terminal outcomes include completed, partially_completed, failed, cancelled, needs_clarification and awaiting_tools. Treat mission status as authoritative even if a model claims completion. Partial reviews can include disputed model prose. Prefer the labeled evidence download for partial missions.

History is process-local. Restarting loses mission and download registrations. Workspace files remain on disk. This is a trusted local single-user service. No remote authentication or multi-user isolation is provided. Keep it on loopback. The development request ledger applies to verification scripts, not normal API use.

## Executed verification

217 passed, one Windows symlink skip. All 18 tools, dependencies, frontend lint and build passed. ASGI tests verified CORS, upload, polling, duplicate protection, active cancellation, unsupported shell requests, cross-mission denial and PDF/PNG downloads. Low severity presentation-only reviews can complete with warnings when the Verifier passes. Failed verification remains partial.

The live ASGI demo used 19 requests after 54 earlier requests. The first CSV attempt hit its seven-call allowance after metric parsing failed. The six-call PDF run had a formatting dispute. The six-call CSV retry had a model ranking dispute despite correct tool results. Both ended partial before evidence delivery was added. Replaying the saved responses with fresh dispatcher operations through the API produced validated, downloadable review-pending PDFs and a chart. These are replay examples. The later live browser demonstration used six additional requests. See [final verification](FINAL_VERIFICATION.md).
