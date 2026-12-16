import pytest

from app.agents.executor import ExecutionAgent
from app.core.config import Settings
from app.schemas.tasks import ExecutionInput, ExecutionOutput, TaskDefinition, ToolDefinition


def payload() -> ExecutionInput:
    return ExecutionInput(
        assigned_task=TaskDefinition(task_id="T1", assigned_agent="executor", description="sum", expected_output="total"),
        mission_objective="x",
        available_tools=[ToolDefinition(tool_id="sum_values", description="sum", allowed_capabilities=["data_analysis"], requires_approval=True)],
    )


def test_execution_accepts_only_declared_pending_tool_proposals() -> None:
    result = ExecutionOutput(execution_summary="propose", proposed_tool_calls=[{"tool_id": "sum_values", "arguments": {}, "purpose": "sum", "required_permission": "data_analysis", "requires_approval": True}], next_action="await approval", status="awaiting_tool_execution")
    ExecutionAgent(settings=Settings(llm_model="test/model")).validate_output(result, payload())


def test_execution_rejects_unknown_tools_and_false_observed_results() -> None:
    agent = ExecutionAgent(settings=Settings(llm_model="test/model"))
    with pytest.raises(Exception, match="not available"):
        agent.validate_output(ExecutionOutput(execution_summary="x", proposed_tool_calls=[{"tool_id": "shell", "purpose": "bad", "required_permission": "data_analysis"}], next_action="x", status="awaiting_tool_execution"), payload())
    with pytest.raises(Exception, match="require supplied"):
        agent.validate_output(ExecutionOutput(execution_summary="x", next_action="x", status="observed_results"), payload())
