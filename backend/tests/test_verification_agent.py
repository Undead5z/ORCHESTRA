import pytest
from pydantic import ValidationError

from app.agents.verifier import VerificationAgent
from app.core.config import Settings
from app.schemas.verification import VerificationInput, VerificationOutput


def failed_check() -> dict:
    return {"check_id": "C1", "description": "file", "expected_condition": "exists", "observed_result": "missing", "verification_method": "supplied result", "status": "failed", "mandatory": True}


def test_verification_schema_cannot_pass_failed_mandatory_check() -> None:
    with pytest.raises(ValidationError):
        VerificationOutput(verification_summary="x", verdict="passed", checks=[failed_check()], recommended_next_action="x")


def test_verifier_preserves_trusted_deterministic_failure() -> None:
    agent = VerificationAgent(settings=Settings(llm_model="test/model"))
    payload = VerificationInput(mission_objective="x", deterministic_checks=[failed_check()])
    output = VerificationOutput(verification_summary="failed", verdict="failed", checks=[failed_check()], failed_checks=["C1"], recommended_next_action="supply file")
    agent.validate_output(output, payload)
    altered = output.model_copy(update={"checks": []})
    with pytest.raises(Exception, match="preserved"):
        agent.validate_output(altered, payload)
