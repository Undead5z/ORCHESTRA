"""Typed, in-memory mission contracts owned by the Phase 3 orchestrator."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.agents import AgentError, AgentRole, UsageMetadata
from app.schemas.evidence import DatasetMetadata, DocumentExcerpt, EvidenceReference
from app.schemas.tasks import TaskDefinition, ToolExecutionResult


class MissionStatus(str, Enum):
    CREATED = "created"
    PLANNING = "planning"
    EXECUTING = "executing"
    REVIEWING = "reviewing"
    VERIFYING = "verifying"
    REPORTING = "reporting"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    NEEDS_CLARIFICATION = "needs_clarification"
    AWAITING_TOOLS = "awaiting_tools"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RuntimeTaskStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    AWAITING_TOOL = "awaiting_tool"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class MissionBudget(BaseModel):
    max_tasks: int = Field(default=15, ge=1)
    max_steps: int = Field(default=60, ge=1)
    max_agent_calls: int = Field(default=20, ge=1)
    max_generation_requests: int = Field(default=30, ge=1)
    max_total_tokens: int = Field(default=50_000, ge=1)
    timeout_seconds: int = Field(default=900, ge=1)


class MissionConfiguration(BaseModel):
    budget: MissionBudget
    available_capabilities: list[str] = Field(default_factory=lambda: ["supplied_evidence_analysis", "tool_proposal"])
    unavailable_capabilities: list[str] = Field(default_factory=lambda: ["dataset_calculation", "chart_generation", "pdf_generation"])


class MissionSuccessCriteria(BaseModel):
    required_deliverables: list[str] = Field(default_factory=list)
    require_verified_findings: bool = True
    require_all_tasks_completed: bool = True


class MissionInput(BaseModel):
    pdf_report: bool = False
    comparison_chart: bool = False
    objective: str = Field(min_length=1, max_length=6000)
    title: str | None = Field(default=None, max_length=200)
    source_excerpts: list[DocumentExcerpt] = Field(default_factory=list)
    dataset_metadata: list[DatasetMetadata] = Field(default_factory=list)
    evidence: list[EvidenceReference] = Field(default_factory=list)
    trusted_tool_results: list[ToolExecutionResult] = Field(default_factory=list)
    requested_deliverables: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    success_criteria: MissionSuccessCriteria = Field(default_factory=MissionSuccessCriteria)
    configuration: MissionConfiguration | None = None


class MissionDefinition(BaseModel):
    mission_id: str = Field(default_factory=lambda: f"mission_{uuid4().hex}")
    input: MissionInput
    configuration: MissionConfiguration
    created_at: datetime


class RuntimeTask(BaseModel):
    definition: TaskDefinition
    status: RuntimeTaskStatus = RuntimeTaskStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_seconds: float | None = None
    attempt_count: int = 0
    output: dict[str, Any] | None = None
    failure: AgentError | None = None
    evidence_references: list[str] = Field(default_factory=list)

    @property
    def task_id(self) -> str:
        return self.definition.task_id


class MissionFailure(BaseModel):
    code: str
    message: str
    task_id: str | None = None
    retryable: bool = False


class MissionExecutionMetrics(BaseModel):
    correction_attempts: int = 0
    graph_steps: int = 0
    agent_calls: int = 0
    generation_requests: int = 0
    usage: UsageMetadata = Field(default_factory=UsageMetadata)
    usage_complete: bool = True


class MissionCancellation(BaseModel):
    requested: bool = False
    reason: str | None = None
    requested_at: datetime | None = None


class MissionSummary(BaseModel):
    created_at: datetime | None = None
    artifact_count: int = 0
    mission_id: str
    status: MissionStatus
    title: str
    objective: str
    task_counts: dict[str, int]
    limitations: list[str] = Field(default_factory=list)


class MissionResult(BaseModel):
    operations: dict[str, str] = Field(default_factory=dict)
    tool_executions: int = 0
    evidence: dict[str, Any] = Field(default_factory=dict)
    numerical_results: list[dict[str, Any]] = Field(default_factory=list)
    verification_verdict: str | None = None
    review_verdict: str | None = None
    mission_id: str
    status: MissionStatus
    summary: MissionSummary
    report: dict[str, Any] | None = None
    tasks: list[RuntimeTask]
    failure: MissionFailure | None = None
    metrics: MissionExecutionMetrics
    events: list[dict[str, Any]] = Field(default_factory=list)
