from datetime import datetime, timezone
import pytest
from app.orchestration.lifecycle import transition_mission, transition_task
from app.orchestration.state import MissionRuntime
from app.schemas.missions import MissionBudget, MissionConfiguration, MissionDefinition, MissionInput, MissionStatus, RuntimeTask, RuntimeTaskStatus
from app.schemas.tasks import TaskDefinition
from app.schemas.agents import AgentRole


def runtime():
    return MissionRuntime(MissionDefinition(input=MissionInput(objective="x"), configuration=MissionConfiguration(budget=MissionBudget()), created_at=datetime.now(timezone.utc)))


def test_terminal_mission_cannot_restart() -> None:
    item = runtime(); transition_mission(item, MissionStatus.PLANNING); item.status = MissionStatus.COMPLETED
    with pytest.raises(ValueError): transition_mission(item, MissionStatus.EXECUTING)


def test_task_transition_guard_rejects_direct_completion() -> None:
    task = RuntimeTask(definition=TaskDefinition(task_id="t", assigned_agent=AgentRole.RESEARCHER, description="x", expected_output="x"))
    with pytest.raises(ValueError): transition_task(task, RuntimeTaskStatus.COMPLETED)
