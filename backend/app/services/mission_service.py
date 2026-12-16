"""Synchronous in-memory MissionService backed by a compiled LangGraph."""
from __future__ import annotations
from datetime import datetime, timezone
from app.agents.registry import AgentRegistry, create_builtin_registry
from app.core.config import Settings, get_settings
from app.core.llm import LLMClient
from app.orchestration.graph import build_mission_graph
from app.orchestration.nodes import OrchestrationNodes
from app.orchestration.state import MissionRuntime
from app.schemas.events import MissionEventType
from app.schemas.missions import MissionBudget, MissionConfiguration, MissionDefinition, MissionInput, MissionResult, MissionStatus, MissionSummary

class MissionService:
    def __init__(self, *, settings: Settings | None = None, registry: AgentRegistry | None = None) -> None:
        self.settings = settings or get_settings()
        # One shared client makes transport retries and structured corrections consume
        # one provider-side request budget across all agent calls in this service.
        self.registry = registry or create_builtin_registry(self.settings, llm=LLMClient(self.settings, request_budget=self.settings.max_mission_generation_requests))
        self.nodes = OrchestrationNodes(self.registry)
        self.graph = build_mission_graph(self.nodes)
        self._missions: dict[str, MissionRuntime] = {}

    def create(self, payload: MissionInput | dict) -> str:
        mission_input = MissionInput.model_validate(payload)
        config = mission_input.configuration or MissionConfiguration(budget=MissionBudget(max_tasks=self.settings.max_mission_tasks, max_steps=self.settings.max_mission_steps, max_agent_calls=self.settings.max_mission_agent_calls, max_generation_requests=self.settings.max_mission_generation_requests, max_total_tokens=self.settings.max_mission_total_tokens, timeout_seconds=self.settings.mission_timeout_seconds))
        definition = MissionDefinition(input=mission_input, configuration=config, created_at=datetime.now(timezone.utc))
        runtime = MissionRuntime(definition)
        runtime.event(MissionEventType.MISSION_CREATED, "Mission created.")
        self._missions[definition.mission_id] = runtime
        return definition.mission_id

    def execute(self, mission_id: str) -> MissionResult:
        runtime = self._get(mission_id)
        if runtime.status != MissionStatus.CREATED:
            raise ValueError("A mission may only be executed once in Phase 3.")
        final = self.graph.invoke({"runtime": runtime})["runtime"]
        return self.result(final.definition.mission_id)

    def cancel(self, mission_id: str, reason: str | None = None) -> None:
        self._get(mission_id).cancel(reason)

    def result(self, mission_id: str) -> MissionResult:
        runtime = self._get(mission_id)
        counts: dict[str, int] = {}
        for task in runtime.tasks.values(): counts[task.status.value] = counts.get(task.status.value, 0)+1
        title = runtime.definition.input.title or runtime.definition.input.objective[:80]
        return MissionResult(mission_id=mission_id, status=runtime.status, summary=MissionSummary(mission_id=mission_id, status=runtime.status, title=title, objective=runtime.definition.input.objective, task_counts=counts, limitations=runtime.limitations), report=runtime.report, tasks=list(runtime.tasks.values()), failure=runtime.failure, metrics=runtime.metrics, events=[event.model_dump(mode="json") for event in runtime.events])

    def _get(self, mission_id: str) -> MissionRuntime:
        try: return self._missions[mission_id]
        except KeyError as exc: raise KeyError("Unknown mission.") from exc
