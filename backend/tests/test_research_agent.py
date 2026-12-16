from app.agents.researcher import ResearchAgent
from app.core.config import Settings
from app.schemas.evidence import DocumentExcerpt, ResearchInput, ResearchOutput


def test_research_rejects_unknown_or_unsupported_evidence() -> None:
    agent = ResearchAgent(settings=Settings(llm_model="test/model"))
    payload = ResearchInput(assigned_task="review", mission_objective="x", document_excerpts=[DocumentExcerpt(source_id="S1", content="Sales increased")])
    output = ResearchOutput(research_summary="x", key_findings=[{"finding": "increase", "evidence_source_ids": ["S2"]}], completion_status="complete")
    try:
        agent.validate_output(output, payload)
        assert False, "unknown source must fail"
    except Exception as exc:
        assert "unknown source" in str(exc)


def test_research_allows_inference_without_false_citation() -> None:
    agent = ResearchAgent(settings=Settings(llm_model="test/model"))
    payload = ResearchInput(assigned_task="review", mission_objective="x")
    output = ResearchOutput(research_summary="insufficient", key_findings=[{"finding": "more data is needed", "inference": True}], completion_status="insufficient_evidence")
    agent.validate_output(output, payload)
