import json
from dataclasses import replace
import fitz
import pytest
from test_phase42_graph import Provider


@pytest.mark.parametrize("mode", ["valid", "unknown", "corrected", "schema", "verification", "omission", "transport"])
def test_research_report(tmp_path, mode):
    p = Provider(tmp_path, "pdf")
    p.mid = p.service.create(dict(objective="Read PDF with page citations", pdf_report=True))
    p.runtime = p.service._missions[p.mid]
    p.file = p.service.import_input(p.mid, tmp_path/"facts.pdf")

    def worker(ctx):
        if not ctx["observations"]:
            return dict(decision="request_tools", tool_calls=[dict(tool_id="read_pdf",
                        arguments={"file_id": p.file}, purpose="read", required_permission="read_input")])
        obs = ctx["observations"][0]
        return dict(decision="complete_task", outcome="Extracted findings",
                    evidence_references=[obs["result_id"]],
                    citations=[dict(source_id=p.file, result_id=obs["result_id"], page=x["page"],
                                    finding=x["text"].strip()) for x in obs["data"]["pages"]])

    p.worker = worker
    original = p.complete
    attempts = []

    def complete(**kw):
        if attempts:
            attempts.append(1)
            return attempts[0] if mode != "corrected" else valid[0]
        response = original(**kw)
        data = json.loads(response.content)
        if "verification_summary" in data and mode in ("verification","omission"):
            data.update(verdict="failed", unverified_claims=["Unresolved scope"])
            return replace(response, content=json.dumps(data))
        if "report_title" in data:
            if mode == "omission":
                data.update(limitations=[], unverified_findings=[], completion_status="completed")
            valid.append(response)
            if mode == "transport":
                raise RuntimeError("private")
            if mode == "schema":
                data.pop("methodology")
            if mode in ("unknown", "corrected"):
                data["evidence_references"] = ["unknown"]
            response = replace(response, content=json.dumps(data))
            attempts.append(response)
        return response

    valid = []
    p.complete = complete
    out = p.run()
    assert len(out.evidence["findings"]) == 2
    if mode == "transport":
        assert out.status == "failed" and not out.report
        return
    assert len(attempts) == (2 if mode in ("unknown", "schema", "corrected") else 1)
    assert out.status == ("completed" if mode in ("valid", "corrected") else "partially_completed"), out.failure
    if mode in ("unknown", "schema"):
        assert out.report["evidence_only"]
        assert any(e["metadata"].get("diagnostic") for e in out.events)
    if mode == "omission":
        assert "Unresolved scope" in out.report["unverified_findings"]
        assert not out.report.get("evidence_only")
        assert not out.report["verified_conclusions"]
    with fitz.open(p.service.workspace.resolve(p.mid, out.report["artifact_references"][0])) as doc:
        text = " ".join(page.get_text() for page in doc)
        assert "Orchid 76" in text and "Page 2" in text
