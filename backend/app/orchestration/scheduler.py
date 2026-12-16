"""Deterministic sequential scheduler for validated runtime tasks."""
from app.schemas.missions import RuntimeTask, RuntimeTaskStatus
from app.schemas.tasks import TaskPriority

_PRIORITY = {TaskPriority.HIGH: 0, TaskPriority.MEDIUM: 1, TaskPriority.LOW: 2}

class DependencyScheduler:
    def refresh(self, tasks: dict[str, RuntimeTask]) -> list[RuntimeTask]:
        for task in tasks.values():
            if task.status != RuntimeTaskStatus.PENDING:
                continue
            dependencies = [tasks[item] for item in task.definition.dependencies]
            if any(item.status in {RuntimeTaskStatus.FAILED, RuntimeTaskStatus.BLOCKED, RuntimeTaskStatus.AWAITING_TOOL, RuntimeTaskStatus.CANCELLED} for item in dependencies):
                task.status = RuntimeTaskStatus.BLOCKED
            elif all(item.status == RuntimeTaskStatus.COMPLETED for item in dependencies):
                task.status = RuntimeTaskStatus.READY
        return self.ready(tasks)

    def ready(self, tasks: dict[str, RuntimeTask]) -> list[RuntimeTask]:
        return sorted((task for task in tasks.values() if task.status == RuntimeTaskStatus.READY), key=lambda task: (_PRIORITY[task.definition.priority], task.task_id))

    def next(self, tasks: dict[str, RuntimeTask]) -> RuntimeTask | None:
        ready = self.refresh(tasks)
        return ready[0] if ready else None

    @staticmethod
    def has_unprocessed(tasks: dict[str, RuntimeTask]) -> bool:
        return any(task.status in {RuntimeTaskStatus.PENDING, RuntimeTaskStatus.READY, RuntimeTaskStatus.RUNNING} for task in tasks.values())
