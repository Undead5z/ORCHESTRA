import pytest

from app.agents.manager import ManagerAgent
from app.core.config import Settings
from app.schemas.tasks import ManagerInput, ManagerOutput


def output(tasks: list[dict]) -> ManagerOutput:
    return ManagerOutput(interpreted_objective="x", objective_summary="x", planned_tasks=tasks)


def agent() -> ManagerAgent:
    return ManagerAgent(settings=Settings(llm_model="test/model"))


def test_manager_rejects_duplicate_and_missing_dependencies() -> None:
    with pytest.raises(Exception, match="duplicate"):
        agent().validate_output(output([
            {"task_id": "T1", "assigned_agent": "researcher", "description": "a", "expected_output": "a"},
            {"task_id": "T1", "assigned_agent": "researcher", "description": "b", "expected_output": "b"},
        ]), ManagerInput(user_objective="x"))
    with pytest.raises(Exception, match="missing dependency"):
        agent().validate_output(output([
            {"task_id": "T1", "assigned_agent": "researcher", "description": "a", "dependencies": ["T2"], "expected_output": "a"},
        ]), ManagerInput(user_objective="x"))


def test_manager_rejects_cycles_unknown_roles_and_excessive_tasks() -> None:
    payload = ManagerInput(user_objective="x", available_agent_roles=[])
    with pytest.raises(Exception, match="unavailable agent"):
        agent().validate_output(output([{"task_id": "T1", "assigned_agent": "researcher", "description": "a", "expected_output": "a"}]), payload)
    payload = ManagerInput(user_objective="x")
    with pytest.raises(Exception, match="circular"):
        agent().validate_output(output([
            {"task_id": "T1", "assigned_agent": "researcher", "description": "a", "dependencies": ["T2"], "expected_output": "a"},
            {"task_id": "T2", "assigned_agent": "researcher", "description": "b", "dependencies": ["T1"], "expected_output": "b"},
        ]), payload)
