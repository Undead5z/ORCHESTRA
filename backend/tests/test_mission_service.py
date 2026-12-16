from datetime import datetime, timezone
from types import SimpleNamespace

from app.schemas.agents import AgentRole, ExecutionStatus, UsageMetadata
from app.schemas.evidence import ResearchCompletionStatus, ResearchOutput
from app.schemas.missions import MissionInput, MissionStatus
from app.schemas.tasks import ManagerOutput, TaskDefinition, TaskPriority
from app.schemas.verification import CriticOutput, ReviewVerdict, ReportingOutput, VerificationOutput, VerificationVerdict
from app.services.mission_service import MissionService


def result(output):
    return SimpleNamespace(output=output, error=None, metadata=SimpleNamespace(status=ExecutionStatus.SUCCEEDED, correction_attempts=0, usage=UsageMetadata(prompt_tokens=1, completion_tokens=1, total_tokens=2), duration_seconds=0.01))


class FakeAgent:
    def __init__(self, role): self.role = role
    def run(self, payload, context):
        if self.role == AgentRole.MANAGER:
            return result(ManagerOutput(interpreted_objective="Evidence review", objective_summary="Analyze supplied evidence", planned_tasks=[TaskDefinition(task_id="R1", assigned_agent=AgentRole.RESEARCHER, description="Analyze sources", required_capabilities=["supplied_evidence_analysis"], priority=TaskPriority.HIGH, expected_output="supported findings")]))
        if self.role == AgentRole.RESEARCHER:
            return result(ResearchOutput(research_summary="Supported", key_findings=[], evidence_references=[], completion_status=ResearchCompletionStatus.COMPLETE))
        if self.role == AgentRole.CRITIC:
            return result(CriticOutput(review_summary="No critical defects", verdict=ReviewVerdict.APPROVED))
        if self.role == AgentRole.VERIFIER:
            return result(VerificationOutput(verification_summary="Checks passed", verdict=VerificationVerdict.PASSED, checks=payload.deterministic_checks, recommended_next_action="Complete"))
        if self.role == AgentRole.REPORTER:
            return result(ReportingOutput(report_title="Report", executive_summary="Complete", methodology="Supplied evidence", completion_status="complete"))
        raise AssertionError("unexpected role")


class Registry:
    def get_by_role(self, role): return FakeAgent(role)


def test_compiled_graph_executes_dynamic_plan_and_emits_events() -> None:
    service = MissionService(registry=Registry())
    mission_id = service.create(MissionInput(objective="Analyze supplied evidence"))
    output = service.execute(mission_id)
    assert output.status == MissionStatus.COMPLETED
    assert output.tasks[0].task_id == "R1"
    assert output.tasks[0].status.value == "completed"
    assert [event["sequence"] for event in output.events] == list(range(1, len(output.events) + 1))
    assert output.metrics.agent_calls == 5


def test_cancelled_mission_does_not_invoke_agents() -> None:
    service = MissionService(registry=Registry())
    mission_id = service.create(MissionInput(objective="Analyze supplied evidence"))
    service.cancel(mission_id, "user request")
    output = service.execute(mission_id)
    assert output.status == MissionStatus.CANCELLED
    assert output.metrics.agent_calls == 0
