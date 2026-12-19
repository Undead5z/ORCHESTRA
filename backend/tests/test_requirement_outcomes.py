"""Review outcomes are independent of model phrasing."""
import json
from dataclasses import replace

import pytest

from test_delivery_review import scenario


@pytest.mark.parametrize("note", [
    "There are no unsupported claims or unverified requirements.",
    "Evidence sufficient.",
    "All questions resolved.",
])
@pytest.mark.parametrize("defect", [False, True])
def test_requirement_outcomes(tmp_path, note, defect):
    p = scenario(tmp_path, "cost", "region")
    complete = p.complete

    def respond(**kwargs):
        response = complete(**kwargs)
        data = json.loads(response.content)
        if "review_summary" in data or "verification_summary" in data:
            observations = [
                dict(subject="unsupported_claim", outcome="passed", observation=note),
                dict(subject="ranking", outcome="failed", observation="Check the ordering again."),
            ]
            if defect:
                observations.append(dict(subject="unsupported_claim", outcome="failed",
                                         observation="The forecast has no underlying evidence."))
            data = dict(summary=note, observations=observations)
        return replace(response, content=json.dumps(data))

    p.complete = respond
    out = p.run()
    assert out.review_verdict == "revision_required"
    assert out.verification_verdict == "inconclusive"
    assert out.status == ("partially_completed" if defect else "completed")
    assert bool(out.report["unresolved"]) == defect
    assert note not in out.report["unresolved"]
    assert len(out.evidence["reviews"]) == 2
    assert all(review["summary"] == note for review in out.evidence["reviews"])
    assert len(out.report["artifact_references"]) == 2


@pytest.mark.parametrize("analysis,subjects", [
    ({"statistics": {"count": 2}}, {"statistics", "ranking", "groups"}),
    ({"kind": "csv", "subjects": ["groups", "ranking"]}, {"groups", "ranking"}),
    ({"kind": "csv", "subjects": ["cleaning"]}, {"cleaning"}),
    (None, {"citations"}),
])
def test_schema_only_offers_applicable_operations(analysis, subjects):
    from types import SimpleNamespace
    from app.schemas.verification import AnalysisCriticOutput, AnalysisVerificationOutput, review_contract

    payload = SimpleNamespace(checked_analysis=analysis, validated_research=analysis is None)
    for model in (AnalysisCriticOutput, AnalysisVerificationOutput):
        schema = review_contract(model, payload).model_json_schema()
        item = schema["$defs"]["Assessment"]
        assert "outcome" in item["required"]
        assert set(item["properties"]["subject"]["enum"]) == subjects | {
            "coverage", "references", "unsupported_claim", "unverified_requirement", "presentation"}


def test_positive_observation_not_a_defect():
    from app.schemas.verification import AnalysisCriticOutput, AnalysisVerificationOutput

    review = dict(summary="Review", observations=[
        dict(subject="unverified_requirement", outcome="passed", observation="All requirements met.")])
    critic = AnalysisCriticOutput.model_validate(review)
    verifier = AnalysisVerificationOutput.model_validate(review)
    assert critic.verdict == "approved" and not critic.issues
    assert verifier.verdict == "passed" and not verifier.unverified_claims


def test_pdf_summary_scope_and_citation_schema(tmp_path):
    from test_phase42_graph import Provider
    from app.schemas.agents import AgentRole
    from app.schemas.verification import ReportingInput

    p = Provider(tmp_path, "pdf")
    mid = p.service.create(dict(objective="Summarize this PDF with page references", pdf_report=True))
    runtime = p.service._missions[mid]
    source = p.service.import_input(mid, tmp_path / "facts.pdf")
    context = p.service.nodes.context.manager_input(runtime)
    assert context.worker_tools == {"researcher": ["read_pdf"]}
    reporter = p.service.registry.get_by_role(AgentRole.REPORTER)
    payload = ReportingInput.model_construct(validated_research=[object()], source_references=[source],
                                             artifact_references=[])
    schema = reporter.response_contract(payload).model_json_schema()
    for target in (schema, schema["$defs"]["ReportSection"]):
        assert target["properties"]["evidence_references"]["items"]["enum"] == [source]
    assert schema["properties"]["artifact_references"]["maxItems"] == 0
