# Mission Lifecycle

Allowed lifecycle: `created → planning → executing → reviewing → verifying → reporting → completed|partially_completed|awaiting_tools`. Planning may end as `needs_clarification`; any active stage may end as `failed` or `cancelled`. Terminal states cannot resume in Phase 3.

Completion requires completed work, no mandatory non-passing verification check, no critical critic issue, and a `passed` verification verdict. A reporting response never grants completion authority. Cancellation is cooperative: it is checked between graph nodes, prevents new work, preserves completed output, and marks unstarted tasks cancelled.
