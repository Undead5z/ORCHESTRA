"""LangGraph nodes. Application code, not model output, controls all transitions."""
from __future__ import annotations

from datetime import datetime, timezone
import re
import json
from pydantic import ValidationError
from typing import Any
from app.core.llm import LLMClient, LLMError, request_meter
from app.core.exceptions import AgentExecutionException
from app.services.workspace_service import WorkspaceError
from app.orchestration.governance import review_objective, reconcile
from app.orchestration import documents
from app.tools.compatibility import document_comparison, READERS
from app.orchestration.checks import verify_operations
from app.orchestration.numeric import assess_requirements
from app.orchestration.csv_steps import csv_steps, recap
from app.orchestration.numeric import candidate as numeric_candidate, verify_numbers, assessment, render
from app.orchestration.requirements import accepts, covers, required_tools, grouped_analysis, grouped_findings
from app.schemas.events import MissionEventType as Event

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
from app.schemas.tools import ToolInvocation, ToolExecutionStatus
from app.schemas.verification import CheckStatus, CriticInput, VerificationCheck, VerificationInput, VerificationVerdict, ReportingInput, VerificationOutput


class OrchestrationNodes:
    def __init__(self, registry: AgentRegistry, tool_executor: Any | None = None) -> None:
        self.registry = registry
        self.tool_executor = tool_executor
        self.scheduler = DependencyScheduler()
        self.context = MissionContextBuilder(getattr(tool_executor, "registry", None))

    @staticmethod
    def _state(runtime: MissionRuntime) -> GraphState:
        return {"runtime": runtime}

    def _tick(self, runtime: MissionRuntime) -> bool:
        if runtime.failure or runtime.status == MissionStatus.CANCELLED:
            return False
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

        if (runtime.metrics.usage.total_tokens or 0) >= budget.max_total_tokens:
            runtime.fail("token_budget_exhausted", "Token budget exhausted.", task_id)
            runtime.event(Event.BUDGET_EXHAUSTED, "Token budget exhausted.", task_id=task_id)
            return None
        if runtime.metrics.agent_calls >= budget.max_agent_calls or runtime.metrics.generation_requests >= budget.max_generation_requests:
            runtime.fail("request_budget_exhausted", "Mission agent or generation-request budget exhausted.", task_id)
            runtime.event(MissionEventType.BUDGET_EXHAUSTED, "Mission agent or generation-request budget exhausted.", task_id=task_id)
            return None
        runtime.metrics.agent_calls += 1
        runtime.event(MissionEventType.AGENT_STARTED, f"{role.value} agent started.", agent_role=role, task_id=task_id)
        result = self.registry.get_by_role(role).run(payload, AgentExecutionContext(mission_id=runtime.definition.mission_id, task_id=task_id))
        if not isinstance(getattr(agent, "llm", None), LLMClient):
            runtime.metrics.generation_requests += 1 + result.metadata.correction_attempts
            request_meter.get().record(result.metadata.usage)
        if runtime.cancellation.requested:
            self._cancel(runtime)
            return None
        if runtime.failure:
            return None
        if runtime.metrics.usage.total_tokens and runtime.metrics.usage.total_tokens > budget.max_total_tokens:
            runtime.fail("token_budget_exhausted", "Mission token budget exceeded.", task_id)
            runtime.event(MissionEventType.BUDGET_EXHAUSTED, "Mission token budget exceeded.", task_id=task_id)
            return None
        if (datetime.now(timezone.utc)-runtime.started_at).total_seconds() >= budget.timeout_seconds:
            runtime.fail("mission_timeout", "Mission deadline exceeded.", task_id)
            return None
        if result.metadata.status == ExecutionStatus.FAILED or result.output is None:
            metadata = {"code": result.error.code if result.error else "agent_error"}
            if metadata["code"] == "invalid_report":
                diagnostics = {
                    "unknown source": "Unknown source reference",
                    "unavailable artifact": "Unavailable artifact reference",
                    "verification limitations": "Missing verification limitations",
                }
                metadata["diagnostic"] = next(
                    (label for token, label in diagnostics.items() if token in result.error.message),
                    "Report schema validation failed",
                )
            runtime.event(MissionEventType.AGENT_FAILED, f"{role.value} agent failed.",
                          agent_role=role, task_id=task_id, metadata=metadata)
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
            if runtime.failure is None and not runtime.cancellation.requested: runtime.fail("manager_failed", "Manager planning failed.")
            return self._state(runtime)
        output = result.output
        runtime.plan = output.model_dump(mode="json")
        runtime.event(MissionEventType.PLAN_GENERATED, "Manager generated a task plan.", agent_role=AgentRole.MANAGER, metadata={"task_count": len(output.planned_tasks)})
        if output.clarification_required:
            runtime.status = MissionStatus.NEEDS_CLARIFICATION
            runtime.limitations.extend(output.clarification_questions or ["Manager requires clarification."])
            return self._state(runtime)
        if document_comparison(runtime):
            # Compile the Manager's approved research scope into one authorized read
            # per source and a dependent comparison. Never reuse proposed arguments.
            if not all(t.assigned_agent == AgentRole.RESEARCHER for t in output.planned_tasks):
                runtime.fail("invalid_plan", "Document comparison requires page-aware research.")
                return self._state(runtime)
            if output.planned_tasks:
                output = output.model_copy(update={"planned_tasks": documents.tasks_for(runtime)})
        if len(output.planned_tasks) > runtime.definition.configuration.budget.max_tasks:
            runtime.event(Event.BUDGET_EXHAUSTED, "Plan exceeds task limit.")
            runtime.fail("task_budget_exhausted", "Manager plan exceeds mission task budget.")
            return self._state(runtime)
        if not output.planned_tasks:
            runtime.fail("empty_plan", "No executable work was planned.")
            return self._state(runtime)
        # Scope optional model suggestions before accepting a simple file plan.
        if len(output.planned_tasks) == 1 and len(runtime.inputs) == 1:
            proposal = output.planned_tasks[0].model_copy(deep=True)
            objective = runtime.definition.input.objective.lower()
            fmt = next(iter(runtime.inputs.values()))["media_type"]
            analysis = grouped_analysis(runtime)
            if analysis and proposal.assigned_agent == AgentRole.EXECUTOR and not proposal.operations:
                proposal.required_capabilities = list(analysis)
            steps = csv_steps(runtime)
            if steps and proposal.assigned_agent == AgentRole.EXECUTOR:
                proposal.required_capabilities = list(dict(steps))
            redundant = set()
            if fmt == ".pdf" and "read_pdf" in required_tools(proposal):
                redundant.add("read_text")
                if not re.search("metadata|inspect|page count", objective):
                    redundant.add("inspect_file")
            if fmt == ".csv" and "group_data" in required_tools(proposal):
                if not re.search("filter|subset|where|only|above|below|exclude|greater|less|threshold", objective):
                    redundant.add("filter_data")
                if not re.search("chart|plot|graph|visual", objective):
                    redundant.update(["generate_chart","generate_comparison_chart"])
            proposal.required_capabilities = list(dict.fromkeys(
                c for c in proposal.required_capabilities if c.removeprefix("tool:") not in redundant))
            output = output.model_copy(update={"planned_tasks":[proposal]})
        runtime.tasks = {task.task_id: RuntimeTask(definition=task) for task in output.planned_tasks}
        runtime.limitations.extend(output.unsupported_requirements)
        runtime.event(MissionEventType.PLAN_VALIDATED, "Manager plan passed deterministic validation.", agent_role=AgentRole.MANAGER)
        transition_mission(runtime, MissionStatus.EXECUTING)
        return self._state(runtime)

    def schedule(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        if not self._tick(runtime): return self._state(runtime)
        pending = [t for t in runtime.tasks.values() if t.status == RuntimeTaskStatus.PENDING]
        task = self.scheduler.next(runtime.tasks)
        for t in pending:
            if t.status == RuntimeTaskStatus.BLOCKED:
                runtime.event(Event.TASK_BLOCKED, "Dependency unresolved.", task_id=t.task_id)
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
        role = task.definition.assigned_agent
        if task.task_id in runtime.document_sources:
            return self._extract(runtime, task)
        if runtime.inputs or required_tools(task.definition):
            if role in {AgentRole.RESEARCHER, AgentRole.EXECUTOR} and hasattr(self.registry.get_by_role(role), "decide_with_metadata"):
                return self._worker_loop(runtime, task)
            task.status = RuntimeTaskStatus.BLOCKED
            runtime.event(Event.TASK_BLOCKED, "Tool worker unavailable.", task_id=task.task_id)
            return self._state(runtime)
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
            if result.output.status in {ExecutionProposalStatus.AWAITING_TOOL_EXECUTION, ExecutionProposalStatus.BLOCKED} or result.output.proposed_tool_calls:
                transition_task(task, RuntimeTaskStatus.AWAITING_TOOL)
                runtime.limitations.append("Required tool operations were not completed.")
                runtime.event(MissionEventType.TOOL_PROPOSED, "Execution agent proposed controlled tool work.", task_id=task.task_id, agent_role=AgentRole.EXECUTOR)
            else:
                transition_task(task, RuntimeTaskStatus.COMPLETED)
        runtime.event(MissionEventType.TASK_COMPLETED, f"Task {task.task_id} processed as {task.status.value}.", task_id=task.task_id)
        return self._state(runtime)

    def _extract(self, runtime, task):
        source = runtime.document_sources[task.task_id]
        tool = READERS[runtime.inputs[source]["media_type"]]
        role = task.definition.assigned_agent
        mid = runtime.definition.mission_id

        def emit(event, **metadata):
            runtime.event(event, event.value, task_id=task.task_id, agent_role=role, metadata=metadata)

        try:
            self.tool_executor.workspace.consume_tool_iteration(mid, task.task_id)
            call = ToolInvocation(mission_id=mid, task_id=task.task_id, agent_role=role,
                                  tool_id=tool, arguments={"file_id": source})
            ids = dict(tool_id=tool, invocation_id=call.invocation_id)
            emit(Event.TOOL_PROPOSED, **ids)
            result = self.tool_executor.execute(call, notify=lambda kind: emit(Event(kind), **ids))
            runtime.tool_results.append(result.model_dump(mode="json"))
            if result.metadata.status == ToolExecutionStatus.SUCCEEDED:
                runtime.task_observations.setdefault(task.task_id, []).append(result.result_id)
            if result.error:
                emit(Event.TOOL_FAILED, code=result.error.code, result_id=result.result_id, **ids)
                raise ValueError("Extraction failed")
            emit(Event.TOOL_COMPLETED, result_id=result.result_id, **ids)
            documents.validate_read(result, source, mid, task.task_id, tool)
            task.evidence_references = [result.result_id]
            task.output = dict(status="completed", results=task.evidence_references,
                               interpretation="Extracted " + runtime.inputs[source]["filename"])
            runtime.outputs[task.task_id] = task.output
            transition_task(task, RuntimeTaskStatus.COMPLETED)
            emit(Event.TASK_COMPLETED)
        except (ValueError, WorkspaceError):
            transition_task(task, RuntimeTaskStatus.FAILED)
            emit(Event.TASK_FAILED)
            runtime.fail("extraction_failed", "A complete, readable source is required for comparison.", task.task_id)
        task.completed_at = datetime.now(timezone.utc)
        task.duration_seconds = (task.completed_at-task.started_at).total_seconds()
        return self._state(runtime)

    def _operations_complete(self, runtime, task) -> bool:
        """Resolve accepted operations against dispatcher-owned, scoped records."""
        required = list(task.definition.operations)
        # A plan may name additional required tools outside `operations` (for
        # example a derived-artifact inspection).  Do not hide those tools until
        # every required tool has an argument-bearing operation requirement.
        if not required or {item.tool_id for item in required} != required_tools(task.definition):
            return False
        mid = runtime.definition.mission_id
        records = [r for r in runtime.tool_results if r["metadata"].get("mission_id") == mid
                   and r["metadata"].get("task_id") == task.task_id
                   and r["metadata"].get("status") == "succeeded"]
        for requirement in required:
            spec = self.tool_executor.registry.get(requirement.tool_id)
            if requirement.arguments is None:
                if not any(r["metadata"].get("tool_id") == requirement.tool_id
                           and r["result_id"] in self.tool_executor.results
                           and self.tool_executor.results[r["result_id"]].metadata.mission_id == mid
                           and self.tool_executor.results[r["result_id"]].metadata.task_id == task.task_id
                           for r in records):
                    return False
                continue
            expected = dict(requirement.arguments)
            if "file_id" in spec.input_model.model_fields and "file_id" not in expected:
                if len(runtime.inputs) != 1:
                    return False
                expected["file_id"] = next(iter(runtime.inputs))
            try:
                expected = spec.input_model.model_validate(expected).model_dump(mode="json")
            except ValidationError:
                return False
            canonical = json.dumps(expected, sort_keys=True, separators=(",", ":"), default=str)
            if not any(r["metadata"].get("tool_id") == requirement.tool_id
                       and json.dumps(r["metadata"].get("validated_arguments", {}), sort_keys=True, separators=(",", ":"), default=str) == canonical
                       and r["result_id"] in self.tool_executor.results
                       and self.tool_executor.results[r["result_id"]].metadata.mission_id == mid
                       and self.tool_executor.results[r["result_id"]].metadata.task_id == task.task_id
                       for r in records):
                return False
        return True

    def _worker_loop(self, runtime, task):
        role = task.definition.assigned_agent
        agent = self.registry.get_by_role(role)
        mid = runtime.definition.mission_id
        budget = runtime.definition.configuration.budget
        metrics = runtime.metrics
        tools = self.context.tools(role)
        observations = [self.tool_executor.observation(self.tool_executor.results[ref])
                        for dep in task.definition.dependencies for ref in runtime.tasks[dep].evidence_references
                        if ref in self.tool_executor.results]
        interpretation = None
        findings = []
        analysis = grouped_analysis(runtime) if (
            role == AgentRole.EXECUTOR and len(runtime.tasks) == 1 and not task.definition.operations
        ) else None
        steps = csv_steps(runtime)
        completed_steps = []
        if steps and (role != AgentRole.EXECUTOR or len(runtime.tasks) != 1):
            runtime.fail("invalid_plan", "This CSV workflow requires a single Executor task.")
            return self._state(runtime)
        collected = {}
        numeric = None
        # Persist duplicate protection across loop restarts as well as within a
        # single decision cycle; identities use validated dispatcher arguments.
        seen = {(r["metadata"]["tool_id"], json.dumps(r["metadata"]["validated_arguments"], sort_keys=True))
                for r in runtime.tool_results if r["metadata"].get("task_id") == task.task_id
                and r["metadata"].get("status") == "succeeded"}
        rejected = set()
        comparison = bool(runtime.document_sources)
        rows = []

        def emit(kind, **metadata):
            runtime.event(kind, kind.value, task_id=task.task_id, agent_role=role, metadata=metadata)

        def active():
            if runtime.cancellation.requested:
                self._cancel(runtime)
                return False
            if (datetime.now(timezone.utc)-runtime.started_at).total_seconds() >= budget.timeout_seconds:
                runtime.fail("mission_timeout", "Mission deadline exceeded.", task.task_id)
            return not runtime.failure

        while self._tick(runtime):
            if (metrics.usage.total_tokens or 0) >= budget.max_total_tokens:
                emit(Event.BUDGET_EXHAUSTED, code="token_budget_exhausted")
                runtime.fail("token_budget_exhausted", "Token limit reached.", task.task_id)
                break
            if metrics.agent_calls >= budget.max_agent_calls or metrics.generation_requests >= budget.max_generation_requests:
                emit(Event.BUDGET_EXHAUSTED)
                runtime.fail("request_budget_exhausted", "Agent, generation or token limit reached.", task.task_id)
                break
            try:
                self.tool_executor.workspace.consume_tool_iteration(mid, task.task_id)
            except WorkspaceError:
                emit(Event.BUDGET_EXHAUSTED, code="tool_iteration_budget_exhausted")
                runtime.limitations.append("tool_iteration_budget_exhausted")
                break
            extra = {}
            if role == AgentRole.RESEARCHER:
                payload = self.context.research_input(runtime, task.definition)
                extra["available_tools"] = tools
                payload.assigned_task += " "+task.definition.expected_output
                if comparison:
                    try:
                        lines = documents.catalog(observations)
                    except ValueError:
                        runtime.fail("comparison_limit", "Supply shorter, readable documents.", task.task_id)
                        break
                    extra = dict(available_tools=[], passages=[
                        (i, runtime.inputs[c["source_id"]]["filename"], c["page"], c["finding"])
                        for i, c in enumerate(lines, 1)])
            else:
                payload = self.context.execution_input(runtime, task.definition)
                successful_records = [r for r in runtime.tool_results
                                      if r["metadata"]["task_id"] == task.task_id
                                      and r["metadata"]["status"] == "succeeded"]
                successful = {r["result_id"] for r in successful_records}
                # Explicit Manager operations use canonical operation identity.
                # Legacy capability-only plans retain their existing deterministic
                # coverage path, which derives requirements from the objective.
                payload.operations_covered = (
                    self._operations_complete(runtime, task)
                    if task.definition.operations
                    else covers(runtime, task, self.tool_executor, successful)
                )
            remaining = budget.max_generation_requests - metrics.generation_requests
            payload.constraints = [*payload.constraints, f"Requests left including governance: {remaining}",
                                   str({k:v["media_type"] for k,v in runtime.inputs.items()})]
            if len(runtime.inputs)==1 and not task.definition.operations:
                needed = required_tools(task.definition)
                if role == AgentRole.RESEARCHER and needed == {"read_pdf"}:
                    extra["available_tools"] = [t for t in tools if t.tool_id in needed]
                if role == AgentRole.EXECUTOR and "group_data" in needed and needed <= {"group_data","calculate_statistics","inspect_csv"}:
                    payload.available_tools = [t for t in tools if t.tool_id in needed | {"inspect_csv","calculate_statistics"}]
            if analysis:
                missing = {k: v for k, v in analysis.items() if k not in collected}
                payload.constraints.append(f"Request only outstanding operations: {missing}. "
                                           "The application handles delivery and ranking.")
                payload.available_tools = [t for t in tools if t.tool_id in analysis]
                payload.outstanding_tools = list(missing)
            if steps:
                name, arguments = steps[len(completed_steps)]
                if name == "export_csv":
                    arguments["file_id"] = completed_steps[-1].artifacts[0].artifact_id
                payload.operations_covered = False
                payload.outstanding_tools = [name]
                payload.available_tools = [t.model_copy(deep=True) for t in tools if t.tool_id == name]
                if name == "group_data":
                    # The same tool may satisfy several distinct grouping requirements.
                    for tool in payload.available_tools:
                        fields = tool.arguments_schema["properties"]
                        fields["group_by"] = {"type": "array", "minItems": 1, "maxItems": 1,
                                              "items": {"type": "string", "enum": arguments["group_by"]}}
                        for field in ("operation", "column"):
                            fields[field] = {"type": "string", "enum": [arguments[field]]}
                payload.constraints.append(f"Request this operation only: {name} {arguments}.")
            metrics.agent_calls += 1
            emit(Event.AGENT_STARTED)
            emit(Event.WORKER_REQUESTED)
            if observations:
                emit(Event.OBSERVATION_SUPPLIED, results=[o.result_id for o in observations])
            try:
                structured = agent.decide_with_metadata(payload, observations=observations.copy(), **extra)
            except (AgentExecutionException, LLMError) as exc:
                emit(Event.AGENT_FAILED, code=type(exc).__name__)
                if isinstance(exc, AgentExecutionException):
                    emit(Event.TOOL_REJECTED, code=exc.code)
                    task.status = RuntimeTaskStatus.BLOCKED
                elif active():
                    runtime.fail("worker_failed", "Worker generation failed.", task.task_id)
                break
            if not isinstance(getattr(agent, "llm", None), LLMClient):
                metrics.generation_requests += 1 + structured.correction_attempts
                request_meter.get().record(structured)
            decision = structured.value
            runtime.decisions.append(dict(task=task.task_id, decision=decision.model_dump(mode="json")))
            emit(Event.AGENT_COMPLETED, decision=decision.decision.value)
            if not active():
                break
            if (metrics.usage.total_tokens or 0) > budget.max_total_tokens:
                emit(Event.BUDGET_EXHAUSTED)
                runtime.fail("token_budget_exhausted", "Token limit exceeded.", task.task_id)
                break
            if comparison:
                try:
                    if decision.decision != "complete_task":
                        raise ValueError("Comparison not supplied")
                    rows = documents.compare(observations, decision)
                except ValueError:
                    runtime.fail("comparison_unresolved", "The comparison lacks matching source passages.", task.task_id)
                    break
                findings = [c for row in rows for c in row["citations"]]
                task.evidence_references = [o.result_id for o in observations]
                interpretation = "\n".join(documents.render(runtime, rows))
                runtime.research_findings.append(interpretation)
                transition_task(task, RuntimeTaskStatus.COMPLETED)
                emit(Event.COMPLETION_ACCEPTED, results=task.evidence_references)
                break
            if decision.decision == "complete_task":
                if not steps and not analysis and accepts(runtime, task, decision, self.tool_executor):
                    transition_task(task, RuntimeTaskStatus.COMPLETED)
                    task.evidence_references = decision.evidence_references
                    interpretation = decision.outcome
                    if decision.citations:
                        findings = [item.model_dump(mode="json") for item in decision.citations]
                        interpretation = " ".join(f"{c.source_id} Page {c.page}: {c.finding}" for c in decision.citations)
                    if role == AgentRole.RESEARCHER:
                        runtime.research_findings.append(interpretation)
                    emit(Event.COMPLETION_ACCEPTED, results=task.evidence_references)
                else:
                    emit(Event.COMPLETION_REJECTED)
                    runtime.limitations.append("Completion lacks matching successful evidence.")
                break
            if decision.decision == "blocked" or (decision.decision == "recoverable_problem" and decision.correction_possible is False):
                task.status = RuntimeTaskStatus.BLOCKED
                runtime.limitations.append(decision.blocking_reason or decision.problem or "Blocked")
                break
            if decision.tool_calls and getattr(payload,"operations_covered",False):
                emit(Event.TOOL_REJECTED, code="operations_already_covered")
                runtime.limitations.append("Worker requested extra tools after required operations succeeded.")
                break
            stop = False
            for call in decision.tool_calls:
                if not active():
                    stop = True
                    break
                invocation = ToolInvocation(mission_id=mid, task_id=task.task_id, agent_role=role,
                                            tool_id=call.tool_id, arguments=call.arguments)
                ids = dict(tool_id=call.tool_id, invocation_id=invocation.invocation_id)
                runtime.proposed_tool_calls.append(call.model_dump(mode="json"))
                emit(Event.TOOL_PROPOSED, **ids)
                spec = self.tool_executor.registry.get(call.tool_id)
                try:
                    args = spec.input_model.model_validate(call.arguments).model_dump()
                except ValidationError:
                    args = None
                if steps:
                    try:
                        expected = spec.input_model.model_validate(arguments).model_dump() if call.tool_id == name else None
                    except ValidationError:
                        expected = None
                if steps and (expected is None or args != expected):
                    emit(Event.TOOL_REJECTED, code="outside_analysis", **ids)
                    continue
                signature = (call.tool_id, json.dumps(args, sort_keys=True))
                if signature in rejected:
                    emit(Event.TOOL_REJECTED, code="duplicate_invalid_proposal", **ids)
                    continue
                if signature in seen:
                    emit(Event.TOOL_REJECTED, code="duplicate_success", **ids)
                    continue
                if analysis and args is not None and (
                    call.tool_id in collected or call.tool_id not in analysis or
                    any(args.get(k) != v for k, v in analysis[call.tool_id].items())
                ):
                    emit(Event.TOOL_REJECTED, code="outside_analysis", **ids)
                    continue
                result = self.tool_executor.execute(invocation, notify=lambda kind: emit(Event(kind), **ids))
                runtime.tool_results.append(result.model_dump(mode="json"))
                ids["result_id"] = result.result_id
                if result.error:
                    ids["code"] = result.error.code
                emit(Event("tool_"+{"succeeded":"completed","rejected":"rejected","failed":"failed"}[result.metadata.status.value]), **ids)
                for artifact in result.artifacts:
                    emit(Event.ARTIFACT_GENERATED, artifact_id=artifact.artifact_id, **ids)
                observations.append(self.tool_executor.observation(result))
                if result.metadata.status == ToolExecutionStatus.SUCCEEDED:
                    refs = runtime.task_observations.setdefault(task.task_id, [])
                    if result.result_id not in refs:
                        refs.append(result.result_id)
                emit(Event.OBSERVATION_CREATED, **ids)
                if result.metadata.status == ToolExecutionStatus.SUCCEEDED:
                    seen.add(signature)
                    if steps:
                        completed_steps.append(result)
                        break
                    if analysis:
                        collected[call.tool_id] = result
                        if collected.keys() == analysis.keys():
                            break
                if result.error:
                    code = result.error.code
                    if code in {"invalid_arguments", "invalid_file_reference", "incompatible_file_type"}:
                        rejected.add(signature)
                    if "budget" in code:
                        emit(Event.BUDGET_EXHAUSTED, code=code)
                    stop = code not in {"invalid_arguments","invalid_file_reference","incompatible_file_type","tool_execution_failed"}
                    if stop:
                        runtime.limitations.append(code)
                    break
            if not active() or stop:
                break
            if steps and len(completed_steps) == len(steps):
                task.evidence_references = [r.result_id for r in completed_steps]
                interpretation = "\n".join(recap(completed_steps))
                transition_task(task, RuntimeTaskStatus.COMPLETED)
                emit(Event.COMPLETION_ACCEPTED, results=task.evidence_references)
                break
            if analysis and collected.keys() == analysis.keys():
                refs = [r.result_id for r in collected.values()]
                if covers(runtime, task, self.tool_executor, set(refs)):
                    numeric = grouped_findings(collected)
                if not numeric:
                    emit(Event.COMPLETION_REJECTED)
                    runtime.limitations.append("The grouped values could not be reconciled with the total.")
                    break
                task.evidence_references = refs
                references = [f"Source: {analysis['inspect_csv']['file_id']}"]
                references.extend(f"{tool}: {record.result_id}" for tool, record in collected.items())
                interpretation = "\n".join(numeric + references)
                transition_task(task, RuntimeTaskStatus.COMPLETED)
                emit(Event.COMPLETION_ACCEPTED, results=refs)
                break
            emit(Event.WORKER_CONTINUED)
        if task.status == RuntimeTaskStatus.RUNNING:
            task.status = (RuntimeTaskStatus.CANCELLED if runtime.cancellation.requested else
                           RuntimeTaskStatus.FAILED if runtime.failure else RuntimeTaskStatus.AWAITING_TOOL)
        task.completed_at = datetime.now(timezone.utc)
        task.duration_seconds = (task.completed_at-task.started_at).total_seconds()
        task.output = {"interpretation":interpretation, "results":task.evidence_references, "status":task.status.value}
        if (not numeric and role == AgentRole.EXECUTOR and task.status == RuntimeTaskStatus.COMPLETED
                and len(runtime.tasks) == 1 and not task.definition.operations
                and grouped_analysis(runtime, require_delivery=False)):
            collected = {self.tool_executor.results[ref].metadata.tool_id: self.tool_executor.results[ref]
                         for ref in task.evidence_references}
            if set(collected) == {"inspect_csv", "calculate_statistics", "group_data"}:
                numeric = grouped_findings(collected)
                if numeric:
                    task.output["interpretation"] = "\n".join(numeric)
        if numeric:
            task.output["numeric_findings"] = numeric
            task.output["numerical_evidence"] = numeric_candidate(collected)
        if rows:
            task.output["comparison"] = rows
        if findings:
            task.output["structured_summary"] = {"findings": findings}
        runtime.outputs[task.task_id] = task.output
        emit(Event.TASK_COMPLETED if task.status == RuntimeTaskStatus.COMPLETED else
             Event.TASK_FAILED if task.status == RuntimeTaskStatus.FAILED else Event.TASK_BLOCKED)
        return self._state(runtime)

    def _review_evidence(self, runtime):
        evidence = list(runtime.definition.input.evidence)
        evidence.extend(EvidenceReference(source_id=item.source_id, excerpt=item.content)
                        for item in runtime.definition.input.source_excerpts)
        for item in self.context.results(runtime):
            if item.trusted and item.output_reference:
                evidence.append(EvidenceReference(source_id=item.output_reference, excerpt=item.summary))
        return evidence

    def review(self, state: GraphState) -> GraphState:
        runtime=state["runtime"]
        if not self._tick(runtime): return self._state(runtime)
        transition_mission(runtime, MissionStatus.REVIEWING)
        runtime.event(MissionEventType.REVIEW_STARTED, "Critic review started.")
        try:
            runtime.checked_analysis = verify_numbers(runtime, self.tool_executor)
            verified = verify_operations(runtime, self.tool_executor, self.context.validated_research(runtime))
            if verified and verified["kind"] == "csv":
                runtime.checked_analysis = verified
        except (ValueError, KeyError, TypeError, IndexError, ArithmeticError, OSError, WorkspaceError):
            runtime.fail("evidence_mismatch", "Source data and numerical evidence could not be reconciled.")
            return self._state(runtime)
        candidate = {"tasks": runtime.outputs, "limitations": runtime.limitations}
        summaries = self.context.validated_research(runtime)
        candidate_text = str(candidate)
        if any(output.get("numeric_findings") for output in runtime.outputs.values()):
            candidate_text = "\n".join(o["interpretation"] for o in runtime.outputs.values())
        if summaries and len(summaries) == len(runtime.tasks):
            # Typed findings already travel in validated_research. Review the
            # rendered deliverable without embedding a Python repr inside JSON.
            candidate_text = " ".join(s.rendered_summary for s in summaries)
        requested = runtime.definition.input.requested_deliverables + [s.requirement for s in summaries]
        if any(o.get("numeric_findings") for o in runtime.outputs.values()):
            requested.append(review_objective(runtime))
        supplied_evidence = self._review_evidence(runtime)
        result=self._invoke(runtime, AgentRole.CRITIC, CriticInput(checked_analysis=runtime.checked_analysis, validated_research=summaries, mission_objective=review_objective(runtime), task_requirements=requested, expected_deliverables=requested, candidate_output=candidate_text, evidence=supplied_evidence, tool_results=self.context.results(runtime), quality_criteria=["Do not claim unexecuted tools or unsupported evidence."]))
        if result and result.output: runtime.critic=result.output.model_dump(mode="json"); runtime.event(MissionEventType.REVIEW_COMPLETED, "Critic review completed.")
        elif runtime.failure is None and not runtime.cancellation.requested: runtime.fail("review_failed", "Critic review failed.")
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
        supplied_evidence = self._review_evidence(runtime)
        candidate_deliverables = [task.definition.expected_output for task in runtime.tasks.values()
                                  if task.status == RuntimeTaskStatus.COMPLETED and not (task.output or {}).get("numeric_findings")]
        numeric = [t.output["interpretation"] for t in runtime.tasks.values()
                   if (t.output or {}).get("numeric_findings")]
        candidate_deliverables.extend(numeric)
        candidate_deliverables.extend(s.rendered_summary for s in self.context.validated_research(runtime))
        research_summaries = [str(output.get("research_summary", "")) for output in runtime.outputs.values() if output.get("research_summary")]
        result=self._invoke(runtime, AgentRole.VERIFIER, VerificationInput(checked_analysis=runtime.checked_analysis, validated_research=self.context.validated_research(runtime), mission_objective=review_objective(runtime), success_criteria=runtime.definition.input.success_criteria.required_deliverables, candidate_findings=runtime.research_findings + research_summaries + numeric, candidate_deliverables=candidate_deliverables, evidence=supplied_evidence, tool_results=self.context.results(runtime), deterministic_checks=checks, critic_feedback=runtime.critic))
        if result and result.output: runtime.verification=result.output.model_dump(mode="json"); runtime.event(MissionEventType.VERIFICATION_COMPLETED, "Verification completed.")
        elif runtime.failure is None and not runtime.cancellation.requested: runtime.fail("verification_failed", "Verification failed.")
        return self._state(runtime)

    def report(self, state: GraphState) -> GraphState:
        runtime=state["runtime"]
        if not self._tick(runtime): return self._state(runtime)
        transition_mission(runtime, MissionStatus.REPORTING)
        runtime.event(MissionEventType.REPORTING_STARTED, "Reporting started.")
        verification=VerificationOutput.model_validate(runtime.verification) if runtime.verification else None
        if verification is None: runtime.fail("verification_missing", "No verification output is available."); return self._state(runtime)
        result=self._invoke(runtime, AgentRole.REPORTER, ReportingInput(checked_analysis=runtime.checked_analysis, validated_research=self.context.validated_research(runtime), mission_objective=review_objective(runtime), research_findings=runtime.research_findings, execution_results=self.context.results(runtime), critic_feedback=runtime.critic, verification_results=verification, artifact_references=[a["artifact_id"] for r in runtime.tool_results for a in r["artifacts"]], source_references=runtime.input_file_ids+[r.output_reference for r in self.context.results(runtime) if r.trusted and r.output_reference]+[item.source_id for item in runtime.definition.input.source_excerpts]+[item.source_id for item in runtime.definition.input.evidence], constraints=runtime.definition.input.constraints))
        if result and result.output:
            runtime.report = result.output.model_dump(mode="json")
            for task in runtime.tasks.values():
                numeric = (task.output or {}).get("numeric_findings")
                if numeric:
                    runtime.report.update(report_title="Grouped analysis", executive_summary=numeric[0],
                                          evidence_references=runtime.input_file_ids + task.evidence_references,
                                          key_findings=numeric[1:], verified_conclusions=[], sections=[])
            if runtime.document_sources and all(t.status == "completed" for t in runtime.tasks.values()):
                runtime.report["comparison"] = runtime.tasks["compare_documents"].output["comparison"]
            if csv_steps(runtime) and all(t.status == "completed" for t in runtime.tasks.values()):
                refs = [ref for task in runtime.tasks.values() for ref in task.evidence_references]
                records = [self.tool_executor.results[ref] for ref in refs]
                lines = recap(records)
                runtime.report.update(report_title="Dataset results", executive_summary=lines[0],
                    key_findings=lines, sections=[], verified_conclusions=[], recommendations=[],
                    evidence_references=runtime.input_file_ids + refs, artifact_references=[
                        a.artifact_id for r in records if r.metadata.tool_id == "export_csv" for a in r.artifacts])
            summaries = self.context.validated_research(runtime)
            if summaries:
                runtime.report["validated_research"] = [s.model_dump(mode="json") for s in summaries]
            runtime.event(MissionEventType.REPORTING_COMPLETED, "Reporting completed.")
        elif runtime.failure is None and not runtime.cancellation.requested:
            summaries = self.context.validated_research(runtime)
            if not (summaries and result and result.error and result.error.code == "invalid_report"):
                runtime.fail("reporting_failed", "Reporting failed. Review the execution log and retry.")
                return self._state(runtime)
            findings = [f for summary in summaries for f in summary.findings]
            if not findings:
                runtime.fail("reporting_failed", "No validated findings available for an evidence report.")
                return self._state(runtime)
            records = self.tool_executor.results
            for f in findings:
                record = records.get(f.result_id)
                if (not record or record.metadata.mission_id != runtime.definition.mission_id
                        or record.metadata.status != "succeeded" or record.metadata.tool_id not in READERS.values()
                        or f.source_id not in runtime.inputs or record.data.get("source_id") != f.source_id
                        or not any(p["page"] == f.page and " ".join(f.finding.split()) in " ".join(p["text"].split())
                                   for p in documents.pages(record.data))):
                    runtime.fail("evidence_mismatch", "A PDF citation could not be confirmed.")
                    return self._state(runtime)
            reason = "Reporter output failed validation. Only source excerpts are available. Review the citations before use."
            runtime.report = dict(report_title="Evidence report · Review pending", executive_summary=reason,
                methodology="Page excerpts checked against extraction records.", completion_status="partial",
                sections=[], verified_conclusions=[], recommendations=[], artifact_references=[],
                key_findings=[f.finding for f in findings], limitations=[], unverified_findings=[reason],
                evidence_references=list(dict.fromkeys(ref for f in findings for ref in (f.source_id, f.result_id))),
                validated_research=[s.model_dump(mode="json") for s in summaries], evidence_only=True)
        return self._state(runtime)

    def finalize(self, state: GraphState) -> GraphState:
        runtime=state["runtime"]
        if runtime.status in {MissionStatus.FAILED, MissionStatus.CANCELLED}: return self._state(runtime)
        if runtime.cancellation.requested: self._cancel(runtime); return self._state(runtime)
        statuses={task.status for task in runtime.tasks.values()}
        verdict=(runtime.verification or {}).get("verdict")
        mandatory_not_passed = any(check.get("mandatory", True) and check.get("status") != CheckStatus.PASSED.value for check in (runtime.verification or {}).get("checks", []))
        critical_review_issue = any(issue.get("severity") == "critical" for issue in (runtime.critic or {}).get("issues", []))
        review = runtime.critic or {}
        report = runtime.report or {}
        revision = review.get("verdict") == "revision_required" or bool(review.get("missing_requirements"))
        incomplete = report.get("completion_status","").lower() in {
            "revision_required", "partial", "in_progress", "incomplete", "failed", "blocked", "partially_completed"}
        issues = review.get("issues", [])
        if (revision and issues and all(i["severity"]=="low" and i["category"].lower() in
                {"formatting","presentation","typography"} for i in issues)
                and not review.get("missing_requirements") and verdict=="passed"
                and not mandatory_not_passed and not (runtime.verification or {}).get("unverified_claims")):
            runtime.limitations.extend(i["description"] for i in issues)
            revision = False
        conditions = dict(task_states=sorted(s.value for s in statuses), verification=verdict,
                          mandatory_check_unresolved=mandatory_not_passed, critical_issue=critical_review_issue,
                          revision_required=revision, report_incomplete=incomplete,
                          unsupported=(runtime.plan or {}).get("unsupported_requirements", []))
        # Pollers stop at a terminal status. Keep reporting until delivery has
        # published and verified every requested file, even for partial reviews.
        complete_tasks = statuses == {RuntimeTaskStatus.COMPLETED}
        partial = bool(revision or incomplete or not complete_tasks or conditions["unsupported"]
                       or mandatory_not_passed or critical_review_issue
                       or verdict != VerificationVerdict.PASSED.value)
        request = runtime.definition.input
        # Delivery may use any completed task's trusted evidence, not only a
        # grouped CSV result.  The dispatcher and delivery validator remain the
        # authority for file publication.
        has_evidence = report.get("validated_research") or any(
            r["metadata"]["status"] == "succeeded" and r["result_id"] in {
                ref for task in runtime.tasks.values() for ref in task.evidence_references
            } for r in runtime.tool_results)
        resolved = False
        if complete_tasks and runtime.report is not None:
            try:
                numerical = verify_numbers(runtime, self.tool_executor)
                verified = verify_operations(runtime, self.tool_executor, self.context.validated_research(runtime))
            except (ValueError, KeyError, TypeError, IndexError, ArithmeticError, OSError, WorkspaceError):
                runtime.fail("evidence_mismatch", "The analysis could not be confirmed against its input.")
                return self._state(runtime)
            structured = numerical and assessment(runtime, numerical)
            if verified:
                research = verified["kind"] == "research"
                subjects = {"references", "citations"} if research else {"references", *verified["subjects"]}
                report["application_checks"] = verified["checks"]
                structured = assess_requirements(runtime, subjects, verified["missing"])
                if structured and research:
                    # Only publish the application-rendered, page-bound candidate.
                    summaries = self.context.validated_research(runtime)
                    if verified.get("comparison") and not report.get("evidence_only"):
                        rows = verified["comparison"]
                        report.update(report_title="Document comparison", comparison=rows,
                                      executive_summary=documents.overview(rows),
                                      key_findings=documents.render(runtime, rows), verified_conclusions=[],
                                      sections=[], recommendations=[])
                    elif not report.get("evidence_only"):
                        report.update(report_title="Document Research Report",
                                      executive_summary="Findings from the supplied documents",
                                      key_findings=[s.rendered_summary for s in summaries],
                                      verified_conclusions=[], sections=[], recommendations=[])
                    if not report.get("evidence_only") and (incomplete or report.get("unverified_findings")):
                        report["unresolved"].append("Report verification remains incomplete.")
            if not numerical and not verified and runtime.tool_results:
                # Other tool-backed tasks have no independent semantic validator.
                # Trust task coverage only; any substantive objection stays blocking.
                structured = assess_requirements(runtime, set())
                if structured and (incomplete or report.get("unverified_findings")):
                    report["unresolved"].append("Report verification remains incomplete.")
            if structured:
                # The verifier's application checks and scoped qualitative issues
                # are separate. A numerical opinion cannot change either result.
                partial = bool(conditions["unsupported"] or mandatory_not_passed or critical_review_issue
                               or report["unresolved"] or review.get("missing_requirements"))
                resolved = bool(report["review_warnings"])
            else:
                resolved = reconcile(runtime, bool(numerical))
                if resolved and not conditions["unsupported"] and not mandatory_not_passed and not critical_review_issue:
                    partial = False
            if report["unverified_findings"] or report["unresolved"]:
                partial = True
        if complete_tasks and (not partial or has_evidence):
            if request.pdf_report or request.comparison_chart:
                from app.orchestration.delivery import deliver
                try:
                    deliver(runtime, self.tool_executor, partial=partial)
                    if report.get("application_checks"):
                        report["application_checks"].append("Requested files and integrity")
                except Exception:
                    if runtime.cancellation.requested:
                        self._cancel(runtime)
                    else:
                        runtime.fail("delivery_failed","Requested report or chart could not be validated.")
                    return self._state(runtime)
            if runtime.cancellation.requested:
                self._cancel(runtime)
                return self._state(runtime)
        if RuntimeTaskStatus.AWAITING_TOOL in statuses:
            runtime.status = MissionStatus.AWAITING_TOOLS
        elif partial:
            runtime.status = MissionStatus.PARTIALLY_COMPLETED
        else:
            runtime.status = MissionStatus.COMPLETED
        conditions["review_reconciled"] = resolved and not partial
        if runtime.report is not None:
            runtime.report["completion_status"] = runtime.status.value
        event=MissionEventType.MISSION_COMPLETED if runtime.status==MissionStatus.COMPLETED else MissionEventType.MISSION_FINALIZED
        runtime.event(event, f"Mission finalized as {runtime.status.value}.", metadata=conditions)
        return self._state(runtime)
