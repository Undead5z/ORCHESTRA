# Tool Execution Engine

The dispatcher authorizes role, validates strict arguments, reserves a locked in-memory invocation identity, establishes trusted workspace context, calls the fixed handler, validates output, and records the outcome. Matching completed delivery returns its prior result; changed context for the same invocation ID is rejected. Failed invocations preserve their recorded outcome but are not trusted successes.

Output artifacts are registered only by workspace publication under the active invocation; malformed output or handler failure triggers invocation-scoped rollback. This process is in-memory and is not durable exactly-once delivery or an atomic filesystem/database transaction.

## Phase 4.2

Graph dispatch emits authorization and start events after role, schema and budget checks. Successful registration and private staging publication share the workspace lock. The batch passes integrity and structural checks before publication. This is an in-memory boundary with no crash recovery.
