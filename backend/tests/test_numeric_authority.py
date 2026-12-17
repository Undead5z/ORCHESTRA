"""The application verifies data independently of either model's verdict."""
import json
from dataclasses import replace

import pytest

from test_delivery_review import scenario


def reviewed(tmp_path, subject="groups", metric="revenue", key="product", mutate=None):
    p = scenario(tmp_path, metric, key)
    complete = p.complete

    def respond(**kwargs):
        response = complete(**kwargs)
        data = json.loads(response.content)
        if "review_summary" in data or "verification_summary" in data:
            data = dict(summary="Review", observations=[dict(
                subject=subject, observation="An entirely unfamiliar disagreement about the supplied values.")])
        if "report_title" in data:
            data.update(executive_summary="bad figure 987654", key_findings=["bad ranking"],
                        unverified_findings=["bad figure 987654"], limitations=["bad ranking"])
            if mutate:
                mutate(p.runtime.tasks["A"])
        return replace(response, content=json.dumps(data))

    p.complete = respond
    return p


@pytest.mark.parametrize("metric,key", [("revenue","product"), ("cost","region")])
def test_verified_despite_arbitrary_model_disagreement(tmp_path,metric,key):
    p = reviewed(tmp_path, metric=metric, key=key)
    out = p.run()
    assert out.status == "completed", out.failure
    assert out.review_verdict == "revision_required"
    assert out.verification_verdict == "inconclusive"
    assert not out.report["unresolved"] and len(out.report["review_warnings"]) == 1
    assert "987654" not in str(out.report)
    facts = out.report["numerical_evidence"]
    assert facts["ranking"] == ["A","B"] and facts["lowest"] == ["B"]
    assert facts["statistics"]["sum"] == 33
    chart, pdf = [p.service.workspace.verify_artifact(p.mid, key) for key in out.report["artifact_references"]]
    assert facts["references"]["group_data"] in chart.source_refs
    assert chart.artifact_id in pdf.source_refs


@pytest.mark.parametrize("subject", ["other","unsupported_claim","unverified_requirement","novel qualitative concern"])
def test_unknown_concerns_block(tmp_path, subject):
    out = reviewed(tmp_path, subject).run()
    assert out.status == "partially_completed" and out.report["unresolved"]


@pytest.mark.parametrize("case", ["pair","reference","ranking","highest","lowest","count","mean","identity"])
def test_reject_mismatch(tmp_path, case):
    def corrupt(task):
        facts = task.output["numerical_evidence"]
        if case == "pair":
            a,b = facts["groups"]
            a["revenue"], b["revenue"] = b["revenue"], a["revenue"]
        elif case == "reference":
            task.evidence_references.pop()
        elif case == "ranking":
            facts["ranking"].reverse()
        elif case in ("highest","lowest"):
            facts[case] = ["unknown"]
        elif case == "count":
            facts["rows"] += 1
        elif case == "identity":
            facts["file_id"] = "unregistered"
        else:
            facts["statistics"]["mean"] += 1
    out = reviewed(tmp_path, mutate=corrupt).run()
    assert out.status == "failed" and out.failure.code == "evidence_mismatch"
    assert not out.summary.artifact_count


def test_order_is_not_identity(tmp_path):
    out = reviewed(tmp_path, mutate=lambda t: t.output["numerical_evidence"]["groups"].reverse()).run()
    assert out.status == "completed"


def test_decimal_ties_in_reordered_csv(tmp_path):
    p = reviewed(tmp_path, metric="cost", key="region")
    path = tmp_path / "regions.csv"
    path.write_text("cost,region\n0.1,North\n0.3,South\n0.2,North\n-1,West\n")
    p.mid = p.service.create(dict(objective=p.goal, comparison_chart=True, pdf_report=True))
    p.runtime = p.service._missions[p.mid]
    p.file = p.service.import_input(p.mid, path)
    out = p.run()
    assert out.status == "completed", out.failure
    facts = out.report["numerical_evidence"]
    assert set(facts["highest"]) == {"North", "South"}
    assert facts["lowest"] == ["West"]
    assert facts["statistics"]["sum"] == pytest.approx(-0.4)


@pytest.mark.parametrize("name", ["generate_pdf_report", "generate_comparison_chart"])
def test_absent_required_file(tmp_path, name):
    p = reviewed(tmp_path, "delivery")
    registry = p.service.tool_registry
    registry._tools[name] = replace(registry.get(name), handler=lambda *args: ({}, []))
    out = p.run()
    assert out.status == "failed" and out.failure.code == "delivery_failed"
    assert not out.report["artifact_references"]
