from app.agents.manager import ManagerAgent
from app.core.config import Settings
from app.schemas.agents import ExecutionStatus
from conftest import FakeStructuredLLM


def valid_manager_output() -> dict:
    return {
        "interpreted_objective": "Plan analysis", "objective_summary": "Analyze supplied data",
        "deliverables": ["summary"], "success_criteria": ["plan is valid"],
        "planned_tasks": [{"task_id": "T1", "assigned_agent": "researcher", "description": "Inspect metadata", "expected_output": "metadata summary"}],
    }


def test_base_agent_records_usage_context_and_model() -> None:
    fake = FakeStructuredLLM(valid_manager_output())
    result = ManagerAgent(settings=Settings(llm_model="test/model"), llm=fake).run(
        {"user_objective": "Analyze data", "available_capabilities": []}
    )
    assert result.metadata.status == ExecutionStatus.SUCCEEDED
    assert result.metadata.actual_model == "test/model"
    assert result.metadata.usage.total_tokens == 30
    assert result.metadata.correction_attempts == 0


def test_base_agent_returns_sanitized_invalid_input_failure() -> None:
    result = ManagerAgent(settings=Settings(llm_model="test/model"), llm=FakeStructuredLLM(valid_manager_output())).run({})
    assert result.output is None
    assert result.error is not None
    assert result.error.code == "validation_error"
