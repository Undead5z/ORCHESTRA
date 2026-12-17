# Worker decisions and observations

```mermaid
flowchart TD
    START --> initialize --> plan
    plan -->|valid| schedule
    plan -->|failed, cancelled or clarification| END
    schedule -->|eligible| execute
    execute --> schedule
    schedule -->|failed or cancelled| END
    schedule -->|no work left| review
    review -->|ok| verify
    review -->|failed or cancelled| END
    verify -->|ok| report
    verify -->|failed or cancelled| END
    report --> finalize --> END
```

MissionService imports approved CSV, PDF, TXT and Markdown files before launch. The workspace records the copied file's SHA-256 and owner. Manager sees opaque IDs, filenames, formats, sizes, hashes and registry capabilities per available worker. Agent proposals carry no filesystem authority.

Inside execute, a worker receives the objective, assignment, constraints, registry arguments and observations. Direct dependencies contribute their cited dispatcher results. Each decision consumes a shared iteration. request_tools dispatches sequentially with fresh invocation IDs. A failed operation stops its batch. Bad arguments, bad references and handler failures may be corrected within the remaining limits. Unsupported tools, authorization failures, resource stops and blocked decisions end the attempt. A recoverable_problem may continue within the same limits.

complete_task must cite genuine successful current-task results. The guard checks required tools, explicit argument subsets, file scope and integrity of cited artifacts. It also recognizes simple aggregate phrases and checks referenced PDF page numbers against extracted pages. Ambiguous bindings may remain unresolved. A direct dependency can inform the worker but cannot substitute for a required current operation. A rejected completion leaves the task awaiting tools. Document content and worker interpretations remain untrusted. No independent semantic verifier checks every statement.

Critic, Verifier and Reporter receive typed evidence summaries with result IDs, arguments, artifacts and status. Long summaries mark partial evidence after 1,800 characters. Worker observations retain dispatcher data within tool limits. Long contexts may still exceed local model capacity. No automatic report rendering or replanning occurs.

When the current Executor results cover all accepted operations, the next request offers no more tools. Local structured generation permits completion or blockage. The completion guard still checks the worker's own citations. See the verification record for the live closure runs.

For a single file and task the scheduler scopes redundant Manager capability suggestions before execution. Explicit operation bindings remain mandatory. Grouped analyses can rank returned rows without filtering. A complete PDF read can switch a single-source Researcher to structured citations. Completion mode hides tool definitions and supplies evidence IDs. The worker must still choose completion or blockage and the application checks the cited results.

## PDF acceptance update

The PDF planner excludes incompatible dataset operations. Contiguous extracted pages starting at one and reaching a terminal read activate citation mode for single-source read_pdf work. Accepted findings travel to Critic, Verifier and Reporter. Awaiting tool work takes precedence at finalization. Revision requests, critical issues, incomplete reports, unresolved mandatory checks, unsupported requirements, unfinished tasks or a non-passing verification prevent completion. Failure and cancellation remain terminal.

## Latest PDF verification, December 17

The PDF-only registry view and role validation prevent CSV requirements from reaching scheduling. Mixed inputs retain CSV capabilities. Full and contiguous page reads activate citation mode. Gaps, foreign sources and failures do not. The last live run validated citations but ended partially completed after a formatting objection. The subsequent rendering correction has deterministic coverage only.
