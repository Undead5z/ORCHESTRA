from app.orchestration.scheduler import DependencyScheduler
from app.schemas.agents import AgentRole
from app.schemas.missions import RuntimeTask, RuntimeTaskStatus
from app.schemas.tasks import TaskDefinition, TaskPriority


def task(identifier, dependencies=(), priority=TaskPriority.MEDIUM):
    return RuntimeTask(definition=TaskDefinition(task_id=identifier, assigned_agent=AgentRole.RESEARCHER, description="analyze", dependencies=list(dependencies), priority=priority, expected_output="summary"))


def test_scheduler_observes_dependencies_and_stable_priority() -> None:
    tasks = {"B": task("B", ["A"]), "A": task("A", priority=TaskPriority.LOW), "C": task("C", priority=TaskPriority.HIGH)}
    scheduler = DependencyScheduler()
    assert scheduler.next(tasks).task_id == "C"
    tasks["C"].status = RuntimeTaskStatus.COMPLETED
    assert scheduler.next(tasks).task_id == "A"
    tasks["A"].status = RuntimeTaskStatus.COMPLETED
    assert scheduler.next(tasks).task_id == "B"


def test_scheduler_blocks_dependents_of_awaiting_tool() -> None:
    tasks = {"A": task("A"), "B": task("B", ["A"])}
    tasks["A"].status = RuntimeTaskStatus.AWAITING_TOOL
    DependencyScheduler().refresh(tasks)
    assert tasks["B"].status == RuntimeTaskStatus.BLOCKED
