"""Synchronous in-memory MissionService backed by a compiled LangGraph."""
from __future__ import annotations
from datetime import datetime, timezone
from app.agents.registry import AgentRegistry, create_builtin_registry
from app.core.config import Settings, get_settings
from app.core.llm import LLMClient, request_meter
from app.orchestration.meter import MissionMeter
import time
from app.orchestration.graph import build_mission_graph
from app.services.workspace_service import WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor
from app.orchestration.nodes import OrchestrationNodes
from app.orchestration.state import MissionRuntime
from app.schemas.events import MissionEventType
from app.schemas.missions import MissionBudget, MissionConfiguration, MissionDefinition, MissionInput, MissionResult, MissionStatus, MissionSummary

class MissionService:
    def __init__(self, *, settings: Settings | None = None, registry: AgentRegistry | None = None) -> None:
        self.settings = settings or get_settings()
        # A context-local meter charges every transport attempt to its graph run.
        self.registry = registry or create_builtin_registry(self.settings, llm=LLMClient(self.settings))
        self.workspace = WorkspaceService(self.settings)
        self.tool_registry = create_tool_registry()
        self.tool_executor = ToolExecutor(self.tool_registry, self.workspace)
        self.nodes = OrchestrationNodes(self.registry, self.tool_executor)
        self.graph = build_mission_graph(self.nodes)
        self._missions: dict[str, MissionRuntime] = {}

    def create(self, payload: MissionInput | dict) -> str:
        mission_input = MissionInput.model_validate(payload)
        config = mission_input.configuration or MissionConfiguration(budget=MissionBudget(max_tasks=self.settings.max_mission_tasks, max_steps=self.settings.max_mission_steps, max_agent_calls=self.settings.max_mission_agent_calls, max_generation_requests=self.settings.max_mission_generation_requests, max_total_tokens=self.settings.max_mission_total_tokens, timeout_seconds=self.settings.mission_timeout_seconds))
        definition = MissionDefinition(input=mission_input, configuration=config, created_at=datetime.now(timezone.utc))
        runtime = MissionRuntime(definition)
        self.workspace.create(definition.mission_id)
        runtime.event(MissionEventType.MISSION_CREATED, "Mission created.")
        self._missions[definition.mission_id] = runtime
        return definition.mission_id

    def import_input(self, mission_id: str, source_path) -> str:
        runtime = self._get(mission_id)
        if runtime.status != MissionStatus.CREATED:
            raise ValueError('Inputs are frozen after launch.')
        from pathlib import Path
        if Path(source_path).suffix.lower() not in {".pdf",".csv",".md",".txt"}:
            raise ValueError("Unsupported mission input.")
        file_id = self.workspace.import_input(mission_id, source_path)
        runtime.inputs[file_id] = self.workspace.inputs[file_id].model_dump(mode="json", exclude={"mission_id","imported_at"})
        runtime.input_file_ids.append(file_id)
        return file_id

    def execute(self, mission_id: str) -> MissionResult:
        runtime = self._get(mission_id)
        if runtime.status != MissionStatus.CREATED:
            raise ValueError("A mission may only be executed once in Phase 3.")
        budget = runtime.definition.configuration.budget
        self.workspace.set_mission_control(mission_id, cancelled=runtime.cancellation.requested,
                                           deadline_monotonic=time.monotonic()+budget.timeout_seconds)
        meter = MissionMeter(runtime, self.settings.max_mission_generation_requests)
        token = request_meter.set(meter)
        try:
            final = self.graph.invoke({"runtime": runtime}, config={"recursion_limit": budget.max_steps+8})["runtime"]
        finally:
            meter.finish()
            request_meter.reset(token)
        return self.result(final.definition.mission_id)

    def cancel(self, mission_id: str, reason: str | None = None) -> None:
        with self.workspace.lock:
            self._get(mission_id).cancel(reason)
            self.workspace.controls.setdefault(mission_id, {})["cancelled"] = True

    def result(self, mission_id: str) -> MissionResult:
        runtime = self._get(mission_id)
        counts: dict[str, int] = {}
        for task in runtime.tasks.values(): counts[task.status.value] = counts.get(task.status.value, 0)+1
        title = runtime.definition.input.title or runtime.definition.input.objective[:80]
        numbers = [dict(result_id=item["result_id"], tool=item["metadata"]["tool_id"], data=item["data"])
                   for item in runtime.tool_results if item["metadata"]["status"] == "succeeded"
                   and item["metadata"]["tool_id"] in {"calculate","calculate_statistics","group_data"}]
        from app.orchestration.governance import operations
        from app.orchestration.context import MissionContextBuilder
        tools = []
        for item in runtime.tool_results:
            meta = item["metadata"]
            tools.append(dict(id=item["result_id"], tool=meta["tool_id"], agent=meta["agent_role"],
                duration=meta["duration_seconds"], status=meta["status"], task=meta["task_id"],
                arguments={k:v for k,v in meta["validated_arguments"].items()
                           if k in {"file_id","column","group_by","operation","start_page","end_page","artifact_id","operations","x","y"}},
                output=item["data"], error=(item.get("error") or {}).get("code")))
        evidence = dict(tools=tools,
            reviews=[dict(role=role, summary=review[key], observations=review.get("observations") or [])
                     for role, review, key in (("Critic",runtime.critic,"review_summary"),
                                               ("Verifier",runtime.verification,"verification_summary"))
                     if review and key in review], sources={k:v["filename"] for k,v in runtime.inputs.items()},
            findings=[f.model_dump(mode="json") for s in MissionContextBuilder.validated_research(runtime) for f in s.findings],
            checks=(runtime.verification or {}).get("checks", []),
            requested=runtime.definition.input.pdf_report or runtime.definition.input.comparison_chart)
        return MissionResult(evidence=evidence, operations=operations(runtime), tool_executions=self.workspace.budgets.get(mission_id,{}).get("executions",0),
            numerical_results=numbers,verification_verdict=(runtime.verification or {}).get("verdict"),
            review_verdict=(runtime.critic or {}).get("verdict"),
            mission_id=mission_id, status=runtime.status, summary=MissionSummary(created_at=runtime.definition.created_at,
            artifact_count=len((runtime.report or {}).get("artifact_references",[])),mission_id=mission_id, status=runtime.status, title=title, objective=runtime.definition.input.objective, task_counts=counts, limitations=runtime.limitations), report=runtime.report, tasks=list(runtime.tasks.values()), failure=runtime.failure, metrics=runtime.metrics, events=[event.model_dump(mode="json") for event in runtime.events])

    def _get(self, mission_id: str) -> MissionRuntime:
        try: return self._missions[mission_id]
        except KeyError as exc: raise KeyError("Unknown mission.") from exc
