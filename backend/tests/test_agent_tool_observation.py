from types import SimpleNamespace

from app.core.config import Settings
from app.schemas.agents import AgentRole, ExecutionStatus, UsageMetadata
from app.schemas.missions import MissionInput
from app.schemas.tasks import ManagerOutput, TaskDefinition, TaskPriority, WorkerDecision
from app.schemas.verification import CriticOutput, ReviewVerdict, ReportingOutput, VerificationOutput, VerificationVerdict
from app.services.mission_service import MissionService


def result(output):
    return SimpleNamespace(output=output, error=None, metadata=SimpleNamespace(status=ExecutionStatus.SUCCEEDED, correction_attempts=0, usage=UsageMetadata(prompt_tokens=1, completion_tokens=1, total_tokens=2), duration_seconds=0.01))


class Manager:
    role = AgentRole.MANAGER
    def run(self, *_):
        return result(ManagerOutput(interpreted_objective="inspect and total revenue", objective_summary="dataset task", planned_tasks=[TaskDefinition(task_id="T1", assigned_agent=AgentRole.EXECUTOR, description="Inspect supplied dataset then calculate revenue total", required_capabilities=["calculate_statistics"], priority=TaskPriority.HIGH, expected_output="revenue total")]))


class Executor:
    role = AgentRole.EXECUTOR
    configuration = SimpleNamespace(structured_output_retries=0)
    def __init__(self): self.requests = []
    def decide(self, *args, **kwargs): return self.decide_with_metadata(*args, **kwargs).value
    def decide_with_metadata(self, payload, *, observations):
        self.requests.append((payload, observations))
        if len(self.requests) == 1:
            decision = WorkerDecision(decision="request_tools", tool_calls=[{"tool_id":"inspect_csv", "arguments":{"file_id":payload.input_references[0]}, "purpose":"inspect dataset", "required_permission":"read_input"}])
        elif len(self.requests) == 2:
            assert observations[0].status == "succeeded"
            assert observations[0].data["rows"] == 3
            assert observations[0].data["columns"] == ["product", "revenue"]
            decision = WorkerDecision(decision="request_tools", tool_calls=[{"tool_id":"calculate_statistics", "arguments":{"file_id":payload.input_references[0], "column":"revenue"}, "purpose":"calculate total", "required_permission":"calculate"}])
        else:
            decision = WorkerDecision(decision="complete_task", outcome="total calculated", evidence_references=[observations[-1].result_id])
        return SimpleNamespace(value=decision, correction_attempts=0, total_tokens=7)


class Governance:
    def __init__(self, role): self.role = role
    def run(self, payload, *_):
        if self.role == AgentRole.CRITIC: return result(CriticOutput(review_summary="ok", verdict=ReviewVerdict.APPROVED))
        if self.role == AgentRole.VERIFIER: return result(VerificationOutput(verification_summary="ok", verdict=VerificationVerdict.PASSED, checks=payload.deterministic_checks, recommended_next_action="complete"))
        return result(ReportingOutput(report_title="r", executive_summary="done", methodology="tools", completion_status="complete"))


class Registry:
    def __init__(self): self.executor = Executor()
    def get_by_role(self, role):
        if role == AgentRole.MANAGER: return Manager()
        if role == AgentRole.EXECUTOR: return self.executor
        return Governance(role)


def test_executor_chains_tools_and_completes_task(tmp_path):
    source = tmp_path / "sales.csv"
    original = b"product,revenue\nLaptop,100000\nMouse,5000\nLaptop,150000\n"
    source.write_bytes(original)
    registry = Registry()
    service = MissionService(settings=Settings(), registry=registry)
    service.workspace.root = tmp_path / "work"
    mission_id = service.create(MissionInput(objective="Inspect the supplied dataset and calculate total revenue"))
    service.import_input(mission_id, source)
    output = service.execute(mission_id)
    runtime = service._missions[mission_id]
    assert output.tasks[0].status.value == "completed"
    assert len(runtime.tool_results) == 2
    first, second = runtime.tool_results
    assert first["metadata"]["tool_id"] == "inspect_csv"
    assert first["data"]["rows"] == 3
    assert first["data"]["columns"] == ["product", "revenue"]
    assert second["metadata"]["tool_id"] == "calculate_statistics"
    assert second["data"]["sum"] == 255000
    assert len(registry.executor.requests) == 3
    _, second_observations = registry.executor.requests[1]
    assert second_observations[0].result_id == first["result_id"]
    assert second_observations[0].status == "succeeded"
    assert second_observations[0].data["columns"] == ["product", "revenue"]
    assert runtime.metrics.generation_requests == 7
    assert runtime.metrics.usage.total_tokens == 29
    assert service.workspace.budgets[mission_id]["tasks"]["T1"]["executions"] == 2
    assert service.workspace.budgets[mission_id]["tasks"]["T1"]["iterations"] == 3
    assert source.read_bytes() == original
