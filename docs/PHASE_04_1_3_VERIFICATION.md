# Phase 4.1.3 Verification

Focused integrity tests passed: input copy/checksum and tamper rejection; atomic chart publication, artifact checksum/provenance, same-size tamper rejection; idempotent replay, conflicting reuse rejection, independent execution; cross-mission and symlink containment (symlink test skipped when Windows did not permit link creation).

| Requirement | Actual enforcement | Executed test evidence | Status |
|---|---|---|---|
| Input checksums | Streaming SHA-256 on copied input | `test_input_checksum_and_modified_input_rejection` | Pass |
| Modified input rejection | Resolve rehashes registered inputs | same | Pass |
| Artifact checksums | SHA-256 before atomic publish | `test_artifact_provenance_checksum_and_tamper_rejection` | Pass |
| Modified artifact rejection | Size and checksum revalidated | same | Pass |
| Invocation provenance | Dispatcher context populates artifacts | same | Pass |
| Derived-file provenance | Output source refs use validated file IDs | chart test | Pass |
| Duplicate invocation protection | Locked in-memory identity record | `test_idempotency_conflict_and_independent_repeat` | Pass |
| Conflicting invocation rejection | Canonical context mismatch rejected | same | Pass |
| Atomic publication | Temporary file then `os.replace` | chart test | Pass |
| Failure rollback | Invocation artifact discard on failure | existing output-contract cleanup test | Pass |
| Temporary-file cleanup | Failed write removes staging file | workspace implementation / rollback test | Pass |
| Original input preservation | Import uses copy | input integrity test | Pass |
| Unrelated artifact preservation | Invocation-only cleanup | existing output-contract cleanup test | Pass |
| Cross-mission isolation | Owner check and containment | workspace security test | Pass |
| Symlink/junction containment | Symlink/reparse component rejection | skipped: Windows link creation unavailable | Partial |

Executed verification: `pytest -v` **74 passed, 1 skipped**; `pip check` reported **No broken requirements found**; `scripts/check_tools.py` passed grouping, PNG/PDF staging/publication, input/output checksum and provenance assertions, artifact integrity success/tamper rejection, duplicate replay, and authorization rejection. Filesystem races and power-loss-safe transactions remain outside this in-memory subphase.
