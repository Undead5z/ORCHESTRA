"""Evidence and research contracts; source IDs always refer to supplied material."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class EvidenceReference(BaseModel):
    source_id: str = Field(min_length=1)
    excerpt: str | None = None
    support_type: str = "supporting"


class ResearchFinding(BaseModel):
    finding: str = Field(min_length=1)
    evidence_source_ids: list[str] = Field(default_factory=list)
    inference: bool = False


class DocumentExcerpt(BaseModel):
    source_id: str = Field(min_length=1)
    content: str = Field(min_length=1, max_length=12000)


class DatasetMetadata(BaseModel):
    source_id: str
    description: str
    columns: list[str] = Field(default_factory=list)


class ResearchCompletionStatus(str, Enum):
    COMPLETE = "complete"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NEEDS_ADDITIONAL_RESEARCH = "needs_additional_research"


class ResearchInput(BaseModel):
    assigned_task: str = Field(min_length=1)
    mission_objective: str = Field(min_length=1)
    document_excerpts: list[DocumentExcerpt] = Field(default_factory=list)
    dataset_metadata: list[DatasetMetadata] = Field(default_factory=list)
    available_source_ids: list[str] = Field(default_factory=list)
    existing_evidence: list[EvidenceReference] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    available_capabilities: list[str] = Field(default_factory=list)


class ResearchOutput(BaseModel):
    research_summary: str = Field(min_length=1)
    key_findings: list[ResearchFinding] = Field(default_factory=list)
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    evidence_limitations: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    information_gaps: list[str] = Field(default_factory=list)
    additional_research_requirements: list[str] = Field(default_factory=list)
    proposed_research_actions: list[str] = Field(default_factory=list)
    completion_status: ResearchCompletionStatus
