import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.schemas.tasks import ManagerInput, TaskDefinition


def test_agent_configuration_limits_are_validated() -> None:
    with pytest.raises(ValidationError):
        Settings(llm_model="test/model", llm_max_output_tokens=1)
    with pytest.raises(ValidationError):
        Settings(llm_model="test/model", llm_structured_output_mode="unsafe")


def test_task_contract_rejects_empty_descriptions() -> None:
    with pytest.raises(ValidationError):
        TaskDefinition(task_id="T1", assigned_agent="manager", description="", expected_output="x")
    assert ManagerInput(user_objective="x").available_agent_roles
