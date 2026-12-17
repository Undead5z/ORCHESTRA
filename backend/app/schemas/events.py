"""Sanitized observable mission events."""
from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4
from pydantic import BaseModel, Field
from app.schemas.agents import AgentRole

class MissionEventType(str, Enum):
    WORKER_REQUESTED="worker_requested"
    TOOL_REJECTED="tool_rejected"
    OBSERVATION_CREATED="observation_created"
    OBSERVATION_SUPPLIED="observation_supplied"
    WORKER_CONTINUED="worker_continued"
    COMPLETION_ACCEPTED="completion_accepted"
    COMPLETION_REJECTED="completion_rejected"
    MISSION_CREATED="mission_created"; MISSION_STARTED="mission_started"; PLANNING_STARTED="planning_started"; PLAN_GENERATED="plan_generated"; PLAN_VALIDATED="plan_validated"; TASK_READY="task_ready"; TASK_STARTED="task_started"; AGENT_STARTED="agent_started"; AGENT_COMPLETED="agent_completed"; AGENT_FAILED="agent_failed"; TASK_COMPLETED="task_completed"; TASK_FAILED="task_failed"; TASK_BLOCKED="task_blocked"; AGENT_HANDOFF="agent_handoff"; TOOL_PROPOSED="tool_proposed"; REVIEW_STARTED="review_started"; REVIEW_COMPLETED="review_completed"; VERIFICATION_STARTED="verification_started"; VERIFICATION_COMPLETED="verification_completed"; REPORTING_STARTED="reporting_started"; REPORTING_COMPLETED="reporting_completed"; TOOL_AUTHORIZED="tool_authorized"; TOOL_STARTED="tool_started"; TOOL_COMPLETED="tool_completed"; TOOL_FAILED="tool_failed"; ARTIFACT_GENERATED="artifact_generated"; ARTIFACT_VALIDATED="artifact_validated"; BUDGET_EXHAUSTED="budget_exhausted"; MISSION_CANCELLED="mission_cancelled"; MISSION_COMPLETED="mission_completed"; MISSION_FAILED="mission_failed"; MISSION_FINALIZED="mission_finalized"

class MissionEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: f"event_{uuid4().hex}")
    mission_id: str
    sequence: int = Field(ge=1)
    timestamp: datetime
    event_type: MissionEventType
    summary: str = Field(min_length=1, max_length=500)
    agent_role: AgentRole | None = None
    task_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
