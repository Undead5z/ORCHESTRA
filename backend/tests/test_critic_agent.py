import pytest
from pydantic import ValidationError

from app.schemas.verification import CriticOutput


def test_critic_requires_actionable_revision_and_consistent_approval() -> None:
    with pytest.raises(ValidationError):
        CriticOutput(review_summary="x", verdict="revision_required")
    with pytest.raises(ValidationError):
        CriticOutput(review_summary="x", verdict="approved", issues=[{"issue_id": "I1", "severity": "high", "category": "unsupported", "description": "x", "required_correction": "x"}])
    result = CriticOutput(review_summary="missing evidence", verdict="revision_required", issues=[{"issue_id": "I1", "severity": "high", "category": "unsupported_claim", "description": "claim lacks evidence", "required_correction": "provide source"}])
    assert result.issues[0].severity == "high"
