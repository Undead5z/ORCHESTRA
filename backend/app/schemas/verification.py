"""Review, verification, and reporting contracts."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.evidence import EvidenceReference
from app.schemas.tasks import ToolExecutionResult, PageCitation


class ReviewSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ReviewVerdict(str, Enum):
    APPROVED = "approved"
    REVISION_REQUIRED = "revision_required"


class ReviewIssue(BaseModel):
    issue_id: str = Field(min_length=1)
    severity: ReviewSeverity
    category: str = Field(min_length=1)
    description: str = Field(min_length=1)
    required_correction: str = Field(min_length=1)
    supporting_references: list[str] = Field(default_factory=list)


class ResearchSummary(BaseModel):
    task_id: str
    requirement: str
    status: str
    findings: list[PageCitation]
    rendered_summary: str
    limitations: list[str]


class GovernanceInput(BaseModel):
    checked_analysis: dict | None = None
    validated_research: list[ResearchSummary] = Field(default_factory=list)


class CriticInput(GovernanceInput):
    mission_objective: str
    task_requirements: list[str] = Field(default_factory=list)
    expected_deliverables: list[str] = Field(default_factory=list)
    candidate_output: str = Field(min_length=1)
    evidence: list[EvidenceReference] = Field(default_factory=list)
    tool_results: list[ToolExecutionResult] = Field(default_factory=list)
    quality_criteria: list[str] = Field(default_factory=list)
    previous_feedback: str | None = None


class CriticOutput(BaseModel):
    review_summary: str = Field(min_length=1)
    verdict: ReviewVerdict
    issues: list[ReviewIssue] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    suggested_improvements: list[str] = Field(default_factory=list)
    another_review_required: bool = False

    @model_validator(mode="after")
    def approve_only_without_defects(self) -> "CriticOutput":
        if self.verdict == ReviewVerdict.APPROVED and (self.issues or self.missing_requirements):
            raise ValueError("approved reviews cannot contain issues or missing requirements")
        if self.verdict == ReviewVerdict.REVISION_REQUIRED and not (self.issues or self.missing_requirements):
            raise ValueError("revision_required reviews need an actionable defect")
        return self


class CheckStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    UNVERIFIED = "unverified"
    NOT_APPLICABLE = "not_applicable"


class VerificationVerdict(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    INCONCLUSIVE = "inconclusive"


class VerificationCheck(BaseModel):
    check_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    expected_condition: str = Field(min_length=1)
    observed_result: str = Field(min_length=1)
    evidence_references: list[str] = Field(default_factory=list)
    verification_method: str = Field(min_length=1)
    status: CheckStatus
    mandatory: bool = True


class VerificationInput(GovernanceInput):
    mission_objective: str
    success_criteria: list[str] = Field(default_factory=list)
    candidate_findings: list[str] = Field(default_factory=list)
    candidate_deliverables: list[str] = Field(default_factory=list)
    evidence: list[EvidenceReference] = Field(default_factory=list)
    tool_results: list[ToolExecutionResult] = Field(default_factory=list)
    deterministic_checks: list[VerificationCheck] = Field(default_factory=list)
    critic_feedback: CriticOutput | None = None


class VerificationOutput(BaseModel):
    verification_summary: str = Field(min_length=1)
    verdict: VerificationVerdict
    checks: list[VerificationCheck] = Field(default_factory=list)
    unverified_claims: list[str] = Field(default_factory=list)
    failed_checks: list[str] = Field(default_factory=list)
    required_additional_verification: list[str] = Field(default_factory=list)
    recommended_next_action: str = Field(min_length=1)

    @model_validator(mode="after")
    def passed_requires_all_mandatory_checks(self) -> "VerificationOutput":
        blocked = [check for check in self.checks if check.mandatory and check.status in {CheckStatus.FAILED, CheckStatus.UNVERIFIED}]
        if self.verdict == VerificationVerdict.PASSED and (blocked or self.unverified_claims or self.failed_checks):
            raise ValueError("passed verification cannot have failed or unverified mandatory checks")
        return self


class ReportSection(BaseModel):
    heading: str = Field(min_length=1)
    content: str = Field(min_length=1)
    evidence_references: list[str] = Field(default_factory=list)


class ReportingInput(GovernanceInput):
    mission_objective: str
    requested_report_format: str = "structured_report"
    research_findings: list[str] = Field(default_factory=list)
    execution_results: list[ToolExecutionResult] = Field(default_factory=list)
    critic_feedback: CriticOutput | None = None
    verification_results: VerificationOutput
    source_references: list[str] = Field(default_factory=list)
    artifact_references: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)


class ReportingOutput(BaseModel):
    report_title: str = Field(min_length=1)
    executive_summary: str = Field(min_length=1)
    sections: list[ReportSection] = Field(default_factory=list)
    key_findings: list[str] = Field(default_factory=list)
    methodology: str = Field(min_length=1)
    evidence_references: list[str] = Field(default_factory=list)
    verified_conclusions: list[str] = Field(default_factory=list)
    unverified_findings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    artifact_references: list[str] = Field(default_factory=list)
    proposed_output_formats: list[str] = Field(default_factory=list)
    completion_status: str = Field(min_length=1)


class Assessment(BaseModel):
    """The subject identifies which authority owns the check."""
    subject: str
    observation: str = Field(min_length=1)
    # Archived topic-only objections remain conservative. New generation requires an outcome.
    outcome: Literal["passed", "advisory", "failed", "unverified"] = "unverified"

    @property
    def disputed(self):
        return self.outcome in {"failed", "unverified"}


class AnalysisReview(BaseModel):
    summary: str = Field(min_length=1)
    observations: list[Assessment]


def scoped_review(payload: CriticInput | VerificationInput) -> bool:
    return bool(payload.checked_analysis or payload.validated_research
                or any(tool.trusted and tool.output_reference for tool in payload.tool_results))


def review_contract(output, payload):
    """Only offer checks that apply to this candidate, never an entire tool catalogue."""
    analysis = payload.checked_analysis or {}
    subjects = ["coverage", "references", "unsupported_claim", "unverified_requirement", "presentation"]
    if payload.validated_research:
        subjects.append("citations")
    if analysis.get("statistics"):
        subjects.extend(["statistics", "groups", "ranking"])
    if analysis.get("kind") == "csv":
        subjects.extend(analysis["subjects"])

    class ScopedReview(output):
        @classmethod
        def model_json_schema(cls, **kwargs):
            schema = AnalysisReview.model_json_schema(**kwargs)
            item = schema["$defs"]["Assessment"]
            item["required"].append("outcome")
            item["properties"]["outcome"].pop("default", None)
            item["properties"]["subject"]["enum"] = subjects
            return schema

    return ScopedReview


REVIEW_INSTRUCTIONS = (
    "Review only the requested work. Do not require optional operations or future file publication. "
    "Give a short summary and concise observations. Use passed for supported findings, advisory "
    "for suggestions, failed for a demonstrable defect and unverified for a specific unmet "
    "requirement. State the exact claim or missing requirement for each objection. "
    "Use coverage to assess completeness of the supplied candidate. Application checks "
    "are carried forward automatically. Omit irrelevant subjects."
)


class AnalysisCriticOutput(CriticOutput):
    observations: list[Assessment] | None = None

    @model_validator(mode="before")
    @classmethod
    def from_review(cls, value):
        if "observations" not in value:
            return value
        review = AnalysisReview.model_validate(value)
        return dict(review_summary=review.summary, observations=review.observations,
                    verdict="revision_required" if any(i.disputed for i in review.observations) else "approved",
                    issues=[dict(issue_id=f"review_{i}", category=item.subject, severity="medium",
                                 description=item.observation, required_correction="Check referenced requirement")
                            for i, item in enumerate(review.observations) if item.disputed])


class AnalysisVerificationOutput(VerificationOutput):
    observations: list[Assessment] | None = None

    @model_validator(mode="before")
    @classmethod
    def from_review(cls, value):
        if "observations" not in value:
            return value
        review = AnalysisReview.model_validate(value)
        return dict(verification_summary=review.summary, observations=review.observations,
                    verdict="inconclusive" if any(i.disputed for i in review.observations) else "passed",
                    unverified_claims=[item.observation for item in review.observations if item.disputed],
                    recommended_next_action="Apply the independent checks")
