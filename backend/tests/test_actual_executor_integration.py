"""Compiled graph test using the real Executor and LLMClient; only provider I/O is faked."""
import ast
import json
from types import SimpleNamespace

from app.agents.executor import ExecutionAgent
from app.core.config import Settings
from app.core.llm import LLMClient
from app.core.providers.base import ProviderResponse
from app.schemas.agents import AgentRole, ExecutionStatus, UsageMetadata
from app.schemas.missions import MissionInput
from app.schemas.tasks import ManagerOutput, TaskDefinition, TaskPriority
from app.schemas.verification import CriticOutput, ReviewVerdict, ReportingOutput, VerificationOutput, VerificationVerdict
from app.services.mission_service import MissionService


def result(output):
    return SimpleNamespace(output=output, error=None, metadata=SimpleNamespace(status=ExecutionStatus.SUCCEEDED, correction_attempts=0, usage=UsageMetadata(prompt_tokens=1, completion_tokens=1, total_tokens=2), duration_seconds=.01))


class LifecycleAgent:
    def __init__(self, role): self.role = role
    def run(self, payload, *_):
        if self.role == AgentRole.MANAGER:
            return result(ManagerOutput(interpreted_objective="dataset", objective_summary="revenue", planned_tasks=[TaskDefinition(task_id="T1", assigned_agent=AgentRole.EXECUTOR, description="inspect and total revenue", required_capabilities=["calculate_statistics"], priority=TaskPriority.HIGH, expected_output="total")]))
        if self.role == AgentRole.CRITIC: return result(CriticOutput(review_summary="ok", verdict=ReviewVerdict.APPROVED))
        if self.role == AgentRole.VERIFIER: return result(VerificationOutput(verification_summary="ok", verdict=VerificationVerdict.PASSED, checks=payload.deterministic_checks, recommended_next_action="complete"))
        return result(ReportingOutput(report_title="r", executive_summary="done", methodology="tools", completion_status="complete"))


class ControlledProvider:
    def __init__(self): self.requests = []
    def complete(self, **kwargs):
        prompt = kwargs["messages"][1]["content"]
        self.requests.append(prompt)
        context = ast.literal_eval(prompt.split("Choose one worker decision only. ", 1)[1].split("\n\nReturn exactly", 1)[0])
        observations = context["observations"]
        if not observations:
            value = {"decision":"request_tools", "tool_calls":[{"tool_id":"inspect_csv", "arguments":{"file_id":context["inputs"][0]}, "purpose":"inspect", "required_permission":"read_input"}]}
        elif len(observations) == 1:
            assert observations[0]["status"] == "succeeded"
            assert observations[0]["data"]["rows"] == 3
            assert observations[0]["data"]["columns"] == ["product", "revenue"]
            value = {"decision":"request_tools", "tool_calls":[{"tool_id":"calculate_statistics", "arguments":{"file_id":context["inputs"][0], "column":"revenue"}, "purpose":"total", "required_permission":"calculate"}]}
        else:
            assert observations[-1]["data"]["sum"] == 255000
            value = {"decision":"complete_task", "outcome":"done", "evidence_references":[observations[-1]["result_id"]]}
        return ProviderResponse(provider="test", requested_model=kwargs["model"], actual_model="test", content=json.dumps(value), finish_reason="stop", prompt_tokens=11, completion_tokens=7, total_tokens=18, duration_seconds=.01, request_id=str(len(self.requests)))


class Registry:
    def __init__(self, executor): self.executor = executor
    def get_by_role(self, role): return self.executor if role == AgentRole.EXECUTOR else LifecycleAgent(role)


def test_actual_executor_agent_receives_tool_observation_through_llm_client(tmp_path):
    source = tmp_path / "sales.csv"; original = b"product,revenue\nLaptop,100000\nMouse,5000\nLaptop,150000\n"; source.write_bytes(original)
    settings = Settings(llm_provider="openrouter", openrouter_api_key="test", llm_model="test", execution_model="test", llm_structured_output_retries=0)
    provider = ControlledProvider(); llm = LLMClient(settings=settings); llm._openrouter_provider = provider
    executor = ExecutionAgent(settings=settings, llm=llm)
    service = MissionService(settings=settings, registry=Registry(executor)); service.workspace.root = tmp_path / "workspace"
    mission_id = service.create(MissionInput(objective="Inspect supplied CSV and total revenue")); service.import_input(mission_id, source)
    output = service.execute(mission_id); runtime = service._missions[mission_id]; first, second = runtime.tool_results
    assert output.tasks[0].status.value == "completed" and isinstance(executor, ExecutionAgent)
    assert first["data"]["rows"] == 3 and first["data"]["columns"] == ["product", "revenue"]
    assert second["data"]["sum"] == 255000 and len(provider.requests) == 3
    assert first["result_id"] in provider.requests[1] and "succeeded" in provider.requests[1] and "product" in provider.requests[1]
    assert second["result_id"] in provider.requests[2] and "255000" in provider.requests[2]
    assert runtime.metrics.generation_requests == 7 and runtime.metrics.usage.total_tokens == 62
    assert service.workspace.budgets[mission_id]["tasks"]["T1"]["iterations"] == 3 and source.read_bytes() == original
