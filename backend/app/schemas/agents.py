"""Shared contracts for independently callable ORCHESTRA agents."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Generic, TypeVar
from uuid import uuid4

from pydantic import BaseModel, Field


class AgentRole(str, Enum):
    MANAGER = "manager"
    RESEARCHER = "researcher"
    EXECUTOR = "executor"
    CRITIC = "critic"
    VERIFIER = "verifier"
    REPORTER = "reporter"


class AgentCapability(str, Enum):
    PLANNING = "planning"
    SUPPLIED_EVIDENCE_ANALYSIS = "supplied_evidence_analysis"
    TOOL_PROPOSAL = "tool_proposal"
    QUALITY_REVIEW = "quality_review"
    DETERMINISTIC_VERIFICATION = "deterministic_verification"
    STRUCTURED_REPORTING = "structured_reporting"


class ExecutionStatus(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AgentConfiguration(BaseModel):
    model: str
    max_output_tokens: int = Field(ge=128)
    structured_output_retries: int = Field(ge=0, le=3)
    structured_output_mode: str


class AgentExecutionContext(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    mission_id: str | None = None
    task_id: str | None = None


class UsageMetadata(BaseModel):
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class AgentError(BaseModel):
    code: str
    message: str
    retryable: bool = False


class AgentExecutionMetadata(BaseModel):
    agent_id: str
    agent_role: AgentRole
    request_id: str
    mission_id: str | None = None
    task_id: str | None = None
    requested_model: str
    actual_model: str | None = None
    status: ExecutionStatus
    started_at: datetime
    completed_at: datetime
    duration_seconds: float = Field(ge=0)
    usage: UsageMetadata
    transport_retry_count: int = 0
    correction_attempts: int = 0
    failure: AgentError | None = None


OutputT = TypeVar("OutputT", bound=BaseModel)


class AgentExecutionResult(BaseModel, Generic[OutputT]):
    output: OutputT | None = None
    metadata: AgentExecutionMetadata
    error: AgentError | None = None


class PermissionMetadata(BaseModel):
    declared_permissions: list[str] = Field(default_factory=list)
    implemented_permissions: list[str] = Field(default_factory=list)
    prohibited_actions: list[str] = Field(default_factory=list)


class AgentDefinition(BaseModel):
    identifier: str
    display_name: str
    role: AgentRole
    description: str
    capabilities: list[AgentCapability]
    permissions: PermissionMetadata
    prompt_version: str
    configuration: AgentConfiguration
    operational: bool = True
