# Task Scheduler

`DependencyScheduler` is deterministic and sequential. It promotes pending tasks only after all dependencies complete, blocks tasks whose dependencies fail, await tools, or are cancelled, then chooses ready work by priority (`high`, `medium`, `low`) and task ID. It never reruns a completed task. No parallel work is attempted in Phase 3.
