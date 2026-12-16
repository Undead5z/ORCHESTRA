"""Planning and execution-proposal contracts."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.schemas.agents import AgentRole


class TaskPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskDependency(BaseModel):
    task_id: str = Field(min_length=1, max_length=80)


class TaskDefinition(BaseModel):
    task_id: str = Field(min_length=1, max_length=80)
    assigned_agent: AgentRole
    description: str = Field(min_length=1, max_length=2000)
    dependencies: list[str] = Field(default_factory=list)
    required_capabilities: list[str] = Field(default_factory=list)
    priority: TaskPriority = TaskPriority.MEDIUM
    expected_output: str = Field(min_length=1, max_length=2000)


class ManagerInput(BaseModel):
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


class ExecutionProposalStatus(str, Enum):
    AWAITING_TOOL_EXECUTION = "awaiting_tool_execution"
    BLOCKED = "blocked"
    OBSERVED_RESULTS = "observed_results"
    FAILED = "failed"


class ExecutionInput(BaseModel):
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
