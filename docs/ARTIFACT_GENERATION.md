# Artifact Generation

Artifact bytes are written to an invocation-scoped `temporary` file, structurally checked, checksummed, and atomically moved with `os.replace` into the mission `outputs` directory. Only then is metadata registered. Failures remove invocation-owned staging/publication files and do not delete unrelated artifacts or inputs.

Rename and in-memory registry mutation are not one durable transaction; power-loss-safe recovery requires later persistent storage.
