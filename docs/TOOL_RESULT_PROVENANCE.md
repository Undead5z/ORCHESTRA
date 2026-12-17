# Tool Result Provenance

Trusted execution metadata records invocation, mission, task, agent role, tool, canonical validated arguments, source references, timestamps, duration, status, result data, artifacts, and sanitized errors. Artifact metadata records SHA-256, size, type, creation time, invocation, tool, and source references. The dispatcher—not model output—establishes these values.

Invocation IDs are in-memory idempotency keys. A matching completed request returns its recorded result; conflicting reuse is rejected. This is not persistent exactly-once delivery or crash recovery.
