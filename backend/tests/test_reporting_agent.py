import pytest

from app.agents.reporter import ReportingAgent
from app.core.config import Settings
from app.schemas.verification import ReportingInput, ReportingOutput, VerificationOutput


def verification() -> VerificationOutput:
    return VerificationOutput(verification_summary="not verified", verdict="inconclusive", unverified_claims=["revenue"], recommended_next_action="validate")


def test_reporting_preserves_verification_limitations() -> None:
    agent = ReportingAgent(settings=Settings(llm_model="test/model"))
    payload = ReportingInput(mission_objective="x", verification_results=verification(), source_references=["S1"])
    valid = ReportingOutput(report_title="r", executive_summary="x", methodology="supplied evidence", limitations=["revenue unverified"], completion_status="partial")
    agent.validate_output(valid, payload)
    invalid = valid.model_copy(update={"limitations": [], "unverified_findings": []})
    with pytest.raises(Exception, match="limitations"):
        agent.validate_output(invalid, payload)


def test_reporting_rejects_unknown_sources_and_artifacts() -> None:
    agent = ReportingAgent(settings=Settings(llm_model="test/model"))
    payload = ReportingInput(mission_objective="x", verification_results=verification(), source_references=["S1"])
    invalid = ReportingOutput(report_title="r", executive_summary="x", methodology="x", limitations=["x"], evidence_references=["made-up"], completion_status="partial")
    with pytest.raises(Exception, match="unknown source"):
        agent.validate_output(invalid, payload)
