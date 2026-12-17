# Mission Execution Budgets

Workspace-owned in-memory counters are shared by dispatcher instances for a mission. Every attempted delivery consumes an attempt; replay is returned without a handler execution but remains attempt-accounted. A newly started handler consumes both mission and task execution allowance, even if it fails. Missing task IDs use the application-controlled `lifecycle` scope.

Counters, cancellation controls, and deadline controls are non-persistent.

## Phase 4.2

The mission meter runs at the LLMClient transport boundary for every role. Attempts include retries and corrections. Returned usage is charged before parsing. Missing usage sets usage_complete false and totals represent known subtotals. A request may overshoot the remaining token allowance. No later request can start once the observed limit is reached. Worker iterations share one mission ceiling. Graph ticks include worker iterations. Cancellation and mission deadlines gate dispatch and publication. Synchronous inference and handlers may finish before cancellation is observed. The live harness reserves one exclusive slot per attempt under ignored storage/phase42, with cumulative reservations shared across runs.

The closure allocation adds 20 reservations to the 24 already consumed. LiveClient verifies slots 1 through 24 and exclusively creates slots 25 through 44 across processes. Both scenarios and all reruns share this limit. A failed validation script still consumes every generation it made.

## PDF acceptance update

PDF-only closure extends the historical 42 consumed requests to a ceiling of 52. Slots 43 through 48 correspond to six actual requests. Four remain for Phase 4.2 and 32 remain overall. A complete run requires at least six. The harness checks the prior reservations and stops before starting an underfunded run.

## Latest PDF verification, December 17

PDF reservations 49 through 54 correspond to six actual requests without corrections. The ceiling is 56. Two remain in Phase 4.2 and 26 remain overall. A full six-request run cannot fit.
