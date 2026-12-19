"""Private mutable mission runtime stored as the single LangGraph state value."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, TypedDict
from app.schemas.events import MissionEvent, MissionEventType
from app.schemas.missions import MissionCancellation, MissionDefinition, MissionExecutionMetrics, MissionFailure, MissionStatus, RuntimeTask

class GraphState(TypedDict):
    runtime: "MissionRuntime"

class MissionRuntime:
    def __init__(self, definition: MissionDefinition) -> None:
        self.definition = definition
        self.status = MissionStatus.CREATED
        self.tasks: dict[str, RuntimeTask] = {}
        self.document_sources: dict[str, str] = {}
        self.plan: dict[str, Any] | None = None
        self.outputs: dict[str, dict[str, Any]] = {}
        self.research_findings: list[str] = []
        self.proposed_tool_calls: list[dict[str, Any]] = []
        self.checked_analysis = None
        self.critic: dict[str, Any] | None = None
        self.verification: dict[str, Any] | None = None
        self.report: dict[str, Any] | None = None
        self.events: list[MissionEvent] = []
        self.metrics = MissionExecutionMetrics()
        self.failure: MissionFailure | None = None
        self.cancellation = MissionCancellation()
        self.started_at: datetime | None = None
        self.current_task_id: str | None = None
        self.limitations: list[str] = []
        self.inputs = {}
        self.decisions = []
        self.input_file_ids: list[str] = []
        self.tool_results: list[dict[str, Any]] = []
        # Mission-owned, task-scoped trusted observation references.  This is
        # derived only from dispatcher results and survives worker-loop re-entry.
        self.task_observations: dict[str, list[str]] = {}

    def event(self, event_type: MissionEventType, summary: str, **kwargs: Any) -> None:
        self.events.append(MissionEvent(mission_id=self.definition.mission_id, sequence=len(self.events)+1, timestamp=datetime.now(timezone.utc), event_type=event_type, summary=summary, **kwargs))

    def cancel(self, reason: str | None = None) -> None:
        self.cancellation.requested = True
        self.cancellation.reason = reason or "Cancellation requested."
        self.cancellation.requested_at = datetime.now(timezone.utc)

    def fail(self, code: str, message: str, task_id: str | None = None) -> None:
        self.failure = MissionFailure(code=code, message=message, task_id=task_id)
        self.status = MissionStatus.FAILED
        self.event(MissionEventType.MISSION_FAILED, message, task_id=task_id, metadata={"code": code})
