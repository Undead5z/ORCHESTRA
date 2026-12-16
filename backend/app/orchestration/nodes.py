"""LangGraph nodes. Application code, not model output, controls all transitions."""
from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from app.agents.registry import AgentRegistry
from app.orchestration.context import MissionContextBuilder
from app.orchestration.lifecycle import transition_mission, transition_task
from app.orchestration.scheduler import DependencyScheduler
from app.orchestration.state import GraphState, MissionRuntime
from app.schemas.agents import AgentExecutionContext, AgentRole, ExecutionStatus
from app.schemas.evidence import EvidenceReference
from app.schemas.events import MissionEventType
from app.schemas.missions import MissionStatus, RuntimeTask, RuntimeTaskStatus
from app.schemas.tasks import ExecutionProposalStatus
from app.schemas.verification import CheckStatus, CriticInput, VerificationCheck, VerificationInput, VerificationVerdict, ReportingInput, VerificationOutput


class OrchestrationNodes:
    def __init__(self, registry: AgentRegistry) -> None:
        self.registry = registry
        self.scheduler = DependencyScheduler()
        self.context = MissionContextBuilder()

    @staticmethod
    def _state(runtime: MissionRuntime) -> GraphState:
        return {"runtime": runtime}

    def _tick(self, runtime: MissionRuntime) -> bool:
        runtime.metrics.graph_steps += 1
        if runtime.metrics.graph_steps > runtime.definition.configuration.budget.max_steps:
            runtime.fail("step_budget_exhausted", "Mission graph step budget exhausted.")
            runtime.event(MissionEventType.BUDGET_EXHAUSTED, "Mission graph step budget exhausted.")
            return False
        if runtime.cancellation.requested:
            self._cancel(runtime)
            return False
        if runtime.started_at and (datetime.now(timezone.utc) - runtime.started_at).total_seconds() > runtime.definition.configuration.budget.timeout_seconds:
            runtime.fail("mission_timeout", "Mission deadline exceeded.")
            return False
        return True

    def _cancel(self, runtime: MissionRuntime) -> None:
        for task in runtime.tasks.values():
            if task.status in {RuntimeTaskStatus.PENDING, RuntimeTaskStatus.READY}:
                task.status = RuntimeTaskStatus.CANCELLED
        runtime.status = MissionStatus.CANCELLED
        runtime.event(MissionEventType.MISSION_CANCELLED, runtime.cancellation.reason or "Mission cancelled.")

    def _invoke(self, runtime: MissionRuntime, role: AgentRole, payload: Any, task_id: str | None = None):
        budget = runtime.definition.configuration.budget
        agent = self.registry.get_by_role(role)
        correction_reserve = getattr(getattr(agent, "configuration", None), "structured_output_retries", 0) + 1
        if runtime.metrics.agent_calls >= budget.max_agent_calls or runtime.metrics.generation_requests + correction_reserve > budget.max_generation_requests:
            runtime.fail("request_budget_exhausted", "Mission agent or generation-request budget exhausted.", task_id)
            runtime.event(MissionEventType.BUDGET_EXHAUSTED, "Mission agent or generation-request budget exhausted.", task_id=task_id)
            return None
        runtime.metrics.agent_calls += 1
        runtime.event(MissionEventType.AGENT_STARTED, f"{role.value} agent started.", agent_role=role, task_id=task_id)
        result = self.registry.get_by_role(role).run(payload, AgentExecutionContext(mission_id=runtime.definition.mission_id, task_id=task_id))
        # A structured correction is an additional real provider request.
        runtime.metrics.generation_requests += 1 + result.metadata.correction_attempts
        usage = result.metadata.usage
        if usage.total_tokens is None:
            runtime.metrics.usage_complete = False
        else:
            runtime.metrics.usage.total_tokens = (runtime.metrics.usage.total_tokens or 0) + usage.total_tokens
        for field in ("prompt_tokens", "completion_tokens"):
            value = getattr(usage, field)
            if value is None:
                runtime.metrics.usage_complete = False
            else:
                setattr(runtime.metrics.usage, field, (getattr(runtime.metrics.usage, field) or 0) + value)
        if runtime.metrics.usage.total_tokens and runtime.metrics.usage.total_tokens > budget.max_total_tokens:
            runtime.fail("token_budget_exhausted", "Mission token budget exceeded.", task_id)
            runtime.event(MissionEventType.BUDGET_EXHAUSTED, "Mission token budget exceeded.", task_id=task_id)
            return None
        if result.metadata.status == ExecutionStatus.FAILED or result.output is None:
            runtime.event(MissionEventType.AGENT_FAILED, f"{role.value} agent failed.", agent_role=role, task_id=task_id, metadata={"code": result.error.code if result.error else "agent_error"})
            return result
        runtime.event(MissionEventType.AGENT_COMPLETED, f"{role.value} agent completed.", agent_role=role, task_id=task_id, metadata={"duration_seconds": result.metadata.duration_seconds})
        return result

    def initialize(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        runtime.started_at = datetime.now(timezone.utc)
        runtime.event(MissionEventType.MISSION_STARTED, "Mission execution started.")
        return self._state(runtime)

    def plan(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        if not self._tick(runtime): return self._state(runtime)
        transition_mission(runtime, MissionStatus.PLANNING)
        runtime.event(MissionEventType.PLANNING_STARTED, "Manager planning started.")
        result = self._invoke(runtime, AgentRole.MANAGER, self.context.manager_input(runtime))
        if result is None or result.output is None:
            if runtime.failure is None: runtime.fail("manager_failed", "Manager planning failed.")
            return self._state(runtime)
        output = result.output
        runtime.plan = output.model_dump(mode="json")
        runtime.event(MissionEventType.PLAN_GENERATED, "Manager generated a task plan.", agent_role=AgentRole.MANAGER, metadata={"task_count": len(output.planned_tasks)})
        if output.clarification_required:
            runtime.status = MissionStatus.NEEDS_CLARIFICATION
            runtime.limitations.extend(output.clarification_questions or ["Manager requires clarification."])
            return self._state(runtime)
        if len(output.planned_tasks) > runtime.definition.configuration.budget.max_tasks:
            runtime.fail("task_budget_exhausted", "Manager plan exceeds mission task budget.")
            return self._state(runtime)
        runtime.tasks = {task.task_id: RuntimeTask(definition=task) for task in output.planned_tasks}
        runtime.limitations.extend(output.unsupported_requirements)
        runtime.event(MissionEventType.PLAN_VALIDATED, "Manager plan passed deterministic validation.", agent_role=AgentRole.MANAGER)
        transition_mission(runtime, MissionStatus.EXECUTING)
        return self._state(runtime)

    def schedule(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        if not self._tick(runtime): return self._state(runtime)
        task = self.scheduler.next(runtime.tasks)
        for ready in self.scheduler.ready(runtime.tasks):
            runtime.event(MissionEventType.TASK_READY, f"Task {ready.task_id} is ready.", task_id=ready.task_id)
        runtime.current_task_id = task.task_id if task else None
        if task is None and self.scheduler.has_unprocessed(runtime.tasks):
            runtime.fail("dependency_deadlock", "No schedulable task remains; dependencies are blocked.")
        return self._state(runtime)

    def execute(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        if not self._tick(runtime) or not runtime.current_task_id: return self._state(runtime)
        task = runtime.tasks[runtime.current_task_id]
        transition_task(task, RuntimeTaskStatus.RUNNING)
        task.started_at = datetime.now(timezone.utc); task.attempt_count += 1
        runtime.event(MissionEventType.TASK_STARTED, f"Task {task.task_id} started.", task_id=task.task_id, agent_role=task.definition.assigned_agent)
        if task.definition.assigned_agent == AgentRole.RESEARCHER:
            result = self._invoke(runtime, AgentRole.RESEARCHER, self.context.research_input(runtime, task.definition), task.task_id)
        elif task.definition.assigned_agent == AgentRole.EXECUTOR:
            result = self._invoke(runtime, AgentRole.EXECUTOR, self.context.execution_input(runtime, task.definition), task.task_id)
        else:
            runtime.fail("unknown_agent", "Manager plan assigned a lifecycle-only agent.", task.task_id); return self._state(runtime)
        task.completed_at = datetime.now(timezone.utc)
        task.duration_seconds = (task.completed_at-task.started_at).total_seconds()
        if result is None or result.output is None:
            task.failure = result.error if result else None
            task.status = RuntimeTaskStatus.FAILED
            runtime.event(MissionEventType.TASK_FAILED, f"Task {task.task_id} failed.", task_id=task.task_id)
            return self._state(runtime)
        task.output = result.output.model_dump(mode="json")
        runtime.outputs[task.task_id] = task.output
        if task.definition.assigned_agent == AgentRole.RESEARCHER:
            runtime.research_findings.extend(item.finding for item in result.output.key_findings)
            task.evidence_references = [item.source_id for item in result.output.evidence_references]
            transition_task(task, RuntimeTaskStatus.COMPLETED)
        else:
            runtime.proposed_tool_calls.extend(item.model_dump(mode="json") for item in result.output.proposed_tool_calls)
            if result.output.status in {ExecutionProposalStatus.AWAITING_TOOL_EXECUTION, ExecutionProposalStatus.BLOCKED}:
                transition_task(task, RuntimeTaskStatus.AWAITING_TOOL)
                runtime.limitations.append("Required tool operations were proposed but are unavailable in Phase 3.")
                runtime.event(MissionEventType.TOOL_PROPOSED, "Execution agent proposed unexecuted tool work.", task_id=task.task_id, agent_role=AgentRole.EXECUTOR)
            else:
                transition_task(task, RuntimeTaskStatus.COMPLETED)
        runtime.event(MissionEventType.TASK_COMPLETED, f"Task {task.task_id} processed as {task.status.value}.", task_id=task.task_id)
        return self._state(runtime)

    def review(self, state: GraphState) -> GraphState:
        runtime=state["runtime"]
        if not self._tick(runtime): return self._state(runtime)
        transition_mission(runtime, MissionStatus.REVIEWING)
        runtime.event(MissionEventType.REVIEW_STARTED, "Critic review started.")
        candidate = {"tasks": runtime.outputs, "limitations": runtime.limitations}
        supplied_evidence = runtime.definition.input.evidence + [EvidenceReference(source_id=item.source_id, excerpt=item.content) for item in runtime.definition.input.source_excerpts]
        result=self._invoke(runtime, AgentRole.CRITIC, CriticInput(mission_objective=runtime.definition.input.objective, task_requirements=runtime.definition.input.requested_deliverables, expected_deliverables=runtime.definition.input.requested_deliverables, candidate_output=str(candidate), evidence=supplied_evidence, tool_results=runtime.definition.input.trusted_tool_results, quality_criteria=["Do not claim unexecuted tools or unsupported evidence."]))
        if result and result.output: runtime.critic=result.output.model_dump(mode="json"); runtime.event(MissionEventType.REVIEW_COMPLETED, "Critic review completed.")
        elif runtime.failure is None: runtime.fail("review_failed", "Critic review failed.")
        return self._state(runtime)

    def verify(self, state: GraphState) -> GraphState:
        runtime=state["runtime"]
        if not self._tick(runtime): return self._state(runtime)
        transition_mission(runtime, MissionStatus.VERIFYING)
        runtime.event(MissionEventType.VERIFICATION_STARTED, "Verification started.")
        checks=[]
        for task in runtime.tasks.values():
            checks.append(VerificationCheck(check_id=f"task_{task.task_id}", description="Required task completion", expected_condition="Task completed", observed_result=task.status.value, verification_method="runtime task state", status=CheckStatus.PASSED if task.status==RuntimeTaskStatus.COMPLETED else CheckStatus.UNVERIFIED, mandatory=True))
        values = {match.group(1) for excerpt in runtime.definition.input.source_excerpts for match in re.finditer(r"revenue was (\d+) units", excerpt.content, flags=re.IGNORECASE)}
        if len(values) > 1:
            checks.append(VerificationCheck(check_id="supplied_contradiction", description="Contradictory supplied revenue values", expected_condition="No unresolved contradictory values", observed_result="Multiple values: " + ", ".join(sorted(values)), verification_method="supplied excerpt comparison", status=CheckStatus.UNVERIFIED, mandatory=True))
            runtime.limitations.append("Supplied evidence contains unresolved contradictory revenue values.")
        supplied_evidence = runtime.definition.input.evidence + [EvidenceReference(source_id=item.source_id, excerpt=item.content) for item in runtime.definition.input.source_excerpts]
        candidate_deliverables = [task.definition.expected_output for task in runtime.tasks.values() if task.status == RuntimeTaskStatus.COMPLETED]
        research_summaries = [str(output.get("research_summary", "")) for output in runtime.outputs.values() if output.get("research_summary")]
        result=self._invoke(runtime, AgentRole.VERIFIER, VerificationInput(mission_objective=runtime.definition.input.objective, success_criteria=runtime.definition.input.success_criteria.required_deliverables, candidate_findings=runtime.research_findings + research_summaries, candidate_deliverables=candidate_deliverables, evidence=supplied_evidence, tool_results=runtime.definition.input.trusted_tool_results, deterministic_checks=checks, critic_feedback=runtime.critic))
        if result and result.output: runtime.verification=result.output.model_dump(mode="json"); runtime.event(MissionEventType.VERIFICATION_COMPLETED, "Verification completed.")
        elif runtime.failure is None: runtime.fail("verification_failed", "Verification failed.")
        return self._state(runtime)

    def report(self, state: GraphState) -> GraphState:
        runtime=state["runtime"]
        if not self._tick(runtime): return self._state(runtime)
        transition_mission(runtime, MissionStatus.REPORTING)
        runtime.event(MissionEventType.REPORTING_STARTED, "Reporting started.")
        verification=VerificationOutput.model_validate(runtime.verification) if runtime.verification else None
        if verification is None: runtime.fail("verification_missing", "No verification output is available."); return self._state(runtime)
        result=self._invoke(runtime, AgentRole.REPORTER, ReportingInput(mission_objective=runtime.definition.input.objective, research_findings=runtime.research_findings, execution_results=runtime.definition.input.trusted_tool_results, critic_feedback=runtime.critic, verification_results=verification, source_references=[item.source_id for item in runtime.definition.input.source_excerpts]+[item.source_id for item in runtime.definition.input.evidence], constraints=runtime.definition.input.constraints))
        if result and result.output: runtime.report=result.output.model_dump(mode="json"); runtime.event(MissionEventType.REPORTING_COMPLETED, "Reporting completed.")
        elif runtime.failure is None: runtime.fail("reporting_failed", "Reporting failed.")
        return self._state(runtime)

    def finalize(self, state: GraphState) -> GraphState:
        runtime=state["runtime"]
        if runtime.status == MissionStatus.FAILED: return self._state(runtime)
        if runtime.cancellation.requested: self._cancel(runtime); return self._state(runtime)
        statuses={task.status for task in runtime.tasks.values()}
        verdict=(runtime.verification or {}).get("verdict")
        mandatory_not_passed = any(check.get("mandatory", True) and check.get("status") != CheckStatus.PASSED.value for check in (runtime.verification or {}).get("checks", []))
        critical_review_issue = any(issue.get("severity") == "critical" for issue in (runtime.critic or {}).get("issues", []))
        if RuntimeTaskStatus.AWAITING_TOOL in statuses: runtime.status=MissionStatus.AWAITING_TOOLS
        elif RuntimeTaskStatus.FAILED in statuses or RuntimeTaskStatus.BLOCKED in statuses or mandatory_not_passed or critical_review_issue or verdict != VerificationVerdict.PASSED.value: runtime.status=MissionStatus.PARTIALLY_COMPLETED
        else: runtime.status=MissionStatus.COMPLETED
        event=MissionEventType.MISSION_COMPLETED if runtime.status==MissionStatus.COMPLETED else MissionEventType.MISSION_FINALIZED
        runtime.event(event, f"Mission finalized as {runtime.status.value}.")
        return self._state(runtime)
