"""Regression for review of an analysis before requested file publication."""
import json
from dataclasses import replace

import fitz
import pytest

from test_phase42_graph import Provider


def scenario(tmp_path, metric="revenue", key="product", objection=None):
    p = Provider(tmp_path, "aggregate")
    p.goal = f"Calculate total {metric} and {metric} by {key}, and generate a comparison chart and detailed PDF report."
    path = tmp_path / "data.csv"
    path.write_text(f"{key},extra,{metric}\nA,x,12\nB,y,15\nA,z,6\n")
    p.mid = p.service.create(dict(objective=p.goal, comparison_chart=True, pdf_report=True))
    p.runtime = p.service._missions[p.mid]
    p.file = p.service.import_input(p.mid, path)
    original = p.complete

    def worker(ctx):
        def call(name, **args):
            return dict(tool_id=name, arguments=dict(file_id=p.file, **args),
                        required_permission="calculate", purpose="analysis")
        if not ctx["observations"]:
            calls = [call("inspect_csv"), call("calculate_statistics", column=metric),
                     call("group_data", column=metric, group_by=key)]
        else:
            calls = [call("group_data", column=metric, group_by=[key], operation="sum")]
        return dict(decision="request_tools", tool_calls=calls)

    def complete(**kwargs):
        response = original(**kwargs)
        data = json.loads(response.content)
        missing = "The requested comparison chart and detailed PDF report were not generated."
        if "review_summary" in data:
            data.update(verdict="revision_required", missing_requirements=[missing],
                        issues=[dict(issue_id="1", severity="high", category="execution",
                                     description=objection or "The group_data tool was executed twice, with only one successful execution.",
                                     required_correction="Check evidence")])
        if "verification_summary" in data:
            data.update(verdict="failed", unverified_claims=["The comparison chart was not generated."])
        if "report_title" in data:
            data.update(completion_status="partial", limitations=[missing, missing],
                        unverified_findings=["The detailed PDF report was not generated."])
        return replace(response, content=json.dumps(data))

    p.complete, p.worker = complete, worker
    return p


@pytest.mark.parametrize("metric,key", [("revenue","product"),("cost","region")])
def test_recovered_delivery(tmp_path, metric, key):
    p = scenario(tmp_path, metric, key)
    out = p.run()
    assert out.status == "completed", out.failure
    assert out.review_verdict == "revision_required" and out.verification_verdict == "failed"
    assert out.operations["A/group_data"] == "recovered"
    assert out.tool_executions == 7
    assert any(e["metadata"].get("code") == "invalid_arguments" for e in out.events)
    assert "rejected" not in p.prompts[-3]
    for prompt in p.prompts[-3:-1]:
        payload = json.loads(prompt.split("\n", 1)[1].split("\n\nReturn exactly")[0])
        assert {e["source_id"] for e in payload["evidence"]} == set(out.tasks[0].evidence_references)
    assert "generate a comparison chart" not in p.prompts[-3]
    assert len(out.report["review_warnings"]) == 2
    chart, pdf = out.report["artifact_references"]
    assert p.service.workspace.verify_artifact(p.mid, chart).media_type == "image/png"
    with fitz.open(p.service.workspace.resolve(p.mid, pdf)) as doc:
        text = " ".join(page.get_text() for page in doc)
        assert "33.00" in text and "A: 18" in text and "not generated" not in text
        assert any(page.get_images() for page in doc)


@pytest.mark.parametrize("name", ["generate_comparison_chart", "generate_pdf_report"])
def test_delivery_failure(tmp_path, name):
    p = scenario(tmp_path)
    registry = p.service.tool_registry
    def broken(*args):
        raise ValueError("generation failed")
    registry._tools[name] = replace(registry.get(name), handler=broken)
    out = p.run()
    assert out.status == "failed" and out.failure.code == "delivery_failed"
    assert not out.report["artifact_references"]


def test_real_objection(tmp_path):
    out = scenario(tmp_path, objection="Unsupported claim about future demand").run()
    assert out.status == "partially_completed"
    assert len(out.report["artifact_references"]) == 2

def test_source_recheck_resolves_numeric_claim(tmp_path):
    p = scenario(tmp_path, objection="The total revenue was reported inaccurately.")
    out = p.run()
    assert out.status == "completed"
    assert out.report["numbers_checked"]
    assert any("Independent checks" in note for note in out.report["review_warnings"])
    assert out.operations["delivery/generate_pdf_report"] == "satisfied"


def test_unreadable_report_is_not_published(tmp_path):
    p = scenario(tmp_path)
    registry = p.service.tool_registry
    name = "generate_pdf_report"
    def empty(ws, mid, args):
        with fitz.open() as doc:
            doc.new_page()
            artifact = ws.write_output(mid, "report.pdf", doc.tobytes(), "application/pdf")
        return {"artifact_created":True, "title":args["title"]}, [artifact]
    registry._tools[name] = replace(registry.get(name), handler=empty)
    out = p.run()
    assert out.status == "failed" and out.failure.code == "delivery_failed"
    assert not out.report["artifact_references"]

def test_findings_reference_tool_records(tmp_path):
    p = scenario(tmp_path, objection="The candidate's output does not reference the specific tool results "
                                    "or data used to calculate the total revenue and revenue by product.")
    complete = p.complete
    def disputed(**kwargs):
        response = complete(**kwargs)
        data = json.loads(response.content)
        if "verification_summary" in data:
            data.update(failed_checks=["task_A"], unverified_claims=[])
        return replace(response, content=json.dumps(data))
    p.complete = disputed
    out = p.run()
    assert out.status == "completed"
    with fitz.open(p.service.workspace.resolve(p.mid, out.report["artifact_references"][-1])) as doc:
        text = " ".join(page.get_text() for page in doc)
    for ref in out.tasks[0].evidence_references:
        assert ref in out.tasks[0].output["interpretation"] and ref in text

@pytest.mark.parametrize("label,expected", [("B","completed"),("C","partially_completed")])
def test_group_membership_objection(tmp_path, label, expected):
    complaint = f"Revenue by product section is incomplete, missing the revenue for the '{label}' product."
    p = scenario(tmp_path, objection="The " + complaint)
    complete = p.complete
    def disputed(**kwargs):
        response = complete(**kwargs)
        data = json.loads(response.content)
        if "verification_summary" in data:
            data.update(failed_checks=["1"], unverified_claims=[])
        if "report_title" in data:
            data.update(unverified_findings=[complaint])
        return replace(response, content=json.dumps(data))
    p.complete = disputed
    assert p.run().status == expected

@pytest.mark.parametrize("dimension,status", [("extra","completed"),("product","partially_completed")])
def test_optional_breakdown(tmp_path, dimension, status):
    p = scenario(tmp_path, objection=f"The candidate output does not include the total revenue breakdown by {dimension}, which could provide additional context.")
    out = p.run()
    assert out.status == status
    assert "sample" not in p.prompts[-3]

@pytest.mark.parametrize("extra", ["", " The forecast for next year is unsupported."])
def test_group_detail_requires_complete_evidence(tmp_path, extra):
    claim = "The revenue by product detail is incomplete. Only the total revenue and the highest-revenue product are provided, but the revenue for each product is not fully detailed."
    p = scenario(tmp_path, objection=claim + extra)
    complete = p.complete
    def disputed(**kwargs):
        response = complete(**kwargs)
        data = json.loads(response.content)
        if "verification_summary" in data:
            data.update(failed_checks=[], unverified_claims=[])
        if "report_title" in data:
            data.update(unverified_findings=["Revenue by product detail is incomplete."])
        return replace(response, content=json.dumps(data))
    p.complete = disputed
    out = p.run()
    assert out.status == ("partially_completed" if extra else "completed")


def test_changed_source_records_block_completion(tmp_path):
    p = scenario(tmp_path)
    complete = p.complete
    def tamper(**kwargs):
        response = complete(**kwargs)
        if "report_title" in json.loads(response.content):
            group = next(r for r in p.service.tool_executor.results.values()
                         if r.metadata.tool_id == "group_data" and r.metadata.status == "succeeded")
            group.data["rows"].pop()
        return response
    p.complete = tamper
    out = p.run()
    assert out.status == "failed"
    assert out.failure.code == "evidence_mismatch"

def test_disputed_individual_amounts(tmp_path):
    claim = "The total revenue and revenue by product are not fully supported by the evidence."
    detail = "The evidence only provides the sum of revenue by product, but not the individual product revenues."
    p = scenario(tmp_path, objection=claim + " " + detail)
    complete = p.complete
    def disputed(**kwargs):
        response = complete(**kwargs)
        data = json.loads(response.content)
        if "verification_summary" in data:
            data.update(failed_checks=["task_A"], unverified_claims=[claim])
        if "report_title" in data:
            data.update(unverified_findings=[claim], limitations=[detail])
        return replace(response, content=json.dumps(data))
    p.complete = disputed
    out = p.run()
    assert out.status == "completed"
    assert out.report["numbers_checked"] and not out.report["unresolved"]
    assert out.verification_verdict == "failed"
    assert len(out.report["artifact_references"]) == 2
