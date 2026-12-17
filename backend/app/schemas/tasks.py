"""Planning and execution-proposal contracts."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.agents import AgentRole


class TaskPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskDependency(BaseModel):
    task_id: str = Field(min_length=1, max_length=80)


class OperationRequirement(BaseModel):
    tool_id: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class TaskDefinition(BaseModel):
    operations: list[OperationRequirement] = Field(default_factory=list, max_length=16)
    task_id: str = Field(min_length=1, max_length=80)
    assigned_agent: AgentRole
    description: str = Field(min_length=1, max_length=2000)
    dependencies: list[str] = Field(default_factory=list)
    required_capabilities: list[str] = Field(default_factory=list)
    priority: TaskPriority = TaskPriority.MEDIUM
    expected_output: str = Field(min_length=1, max_length=2000)


class ManagerInput(BaseModel):
    task_limit: int = 15
    files: list[dict] = Field(default_factory=list)
    worker_tools: dict[str, list[str]] = Field(default_factory=dict)
    user_objective: str = Field(min_length=1, max_length=6000)
    available_input_files: list[str] = Field(default_factory=list)
    available_agent_roles: list[AgentRole] = Field(default_factory=lambda: list(AgentRole))
    available_capabilities: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    requested_output_formats: list[str] = Field(default_factory=list)
    prior_feedback: str | None = None


class ManagerOutput(BaseModel):
    interpreted_objective: str = Field(min_length=1)
    objective_summary: str = Field(min_length=1)
    assumptions: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    planned_tasks: list[TaskDefinition] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    clarification_required: bool = False
    clarification_questions: list[str] = Field(default_factory=list)
    unsupported_requirements: list[str] = Field(default_factory=list)


class ToolDefinition(BaseModel):
    tool_id: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1)
    allowed_capabilities: list[str] = Field(default_factory=list)
    arguments_schema: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = True


class ProposedToolCall(BaseModel):
    tool_id: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    purpose: str = Field(min_length=1)
    required_permission: str = Field(min_length=1)
    requires_approval: bool = True


class ToolExecutionResult(BaseModel):
    tool_id: str
    status: str
    output_reference: str | None = None
    trusted: bool = False
    summary: str = ""


class WorkerDecisionType(str, Enum): REQUEST_TOOLS="request_tools"; COMPLETE_TASK="complete_task"; RECOVERABLE_PROBLEM="recoverable_problem"; BLOCKED="blocked"
class TrustedToolObservation(BaseModel):
    arguments: dict = Field(default_factory=dict)
    error_code: str | None = None
    invocation_id: str; result_id: str; tool_id: str; status: str; data: dict[str,Any]=Field(default_factory=dict); input_references: list[str]=Field(default_factory=list); artifact_references: list[str]=Field(default_factory=list); error: str|None=None
class PageCitation(BaseModel):
    model_config = {"extra":"forbid"}
    source_id: str
    result_id: str
    page: int = Field(ge=1, strict=True)
    finding: str = Field(min_length=1)


class WorkerDecision(BaseModel):
    citations: list[PageCitation] = Field(default_factory=list, max_length=100)
    model_config={"extra":"forbid"}
    decision: WorkerDecisionType
    tool_calls: list[ProposedToolCall]=Field(default_factory=list,max_length=8)
    outcome: str|None=None
    evidence_references: list[str]=Field(default_factory=list,max_length=50)
    artifact_references: list[str]=Field(default_factory=list,max_length=50)
    problem: str|None=None
    correction_possible: bool|None=None
    blocking_reason: str|None=None
    @model_validator(mode="after")
    def validate_decision(self):
        if self.decision==WorkerDecisionType.REQUEST_TOOLS and not self.tool_calls: raise ValueError("Tool request requires proposals.")
        if self.decision!=WorkerDecisionType.REQUEST_TOOLS and self.tool_calls: raise ValueError("Only tool requests may include proposals.")
        if self.decision==WorkerDecisionType.COMPLETE_TASK and not self.outcome: raise ValueError("Completion requires outcome.")
        if self.decision==WorkerDecisionType.RECOVERABLE_PROBLEM and not self.problem: raise ValueError("Problem requires description.")
        if self.decision==WorkerDecisionType.BLOCKED and not self.blocking_reason: raise ValueError("Blocked decision requires reason.")
        return self

class ExecutionProposalStatus(str, Enum):
    AWAITING_TOOL_EXECUTION = "awaiting_tool_execution"
    BLOCKED = "blocked"
    OBSERVED_RESULTS = "observed_results"
    FAILED = "failed"


class ExecutionInput(BaseModel):
    outstanding_tools: list[str] = Field(default_factory=list)
    operations_covered: bool = False
    assigned_task: TaskDefinition
    mission_objective: str = Field(min_length=1)
    available_tools: list[ToolDefinition] = Field(default_factory=list)
    input_references: list[str] = Field(default_factory=list)
    prior_research_findings: list[str] = Field(default_factory=list)
    existing_tool_results: list[ToolExecutionResult] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    corrective_feedback: str | None = None


class ExecutionOutput(BaseModel):
    execution_summary: str = Field(min_length=1)
    proposed_tool_calls: list[ProposedToolCall] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    expected_outputs: list[str] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    observed_tool_results: list[str] = Field(default_factory=list)
    next_action: str = Field(min_length=1)
    status: ExecutionProposalStatus
