"""Regression for a grouped CSV task with application-managed delivery."""
from pathlib import Path
from dataclasses import replace
import json

import fitz
import pytest

from test_phase42_graph import Provider


@pytest.mark.parametrize("review", ["approved", "revision_required"])
def test_grouped_delivery(tmp_path, review, monkeypatch):
    from app.orchestration import delivery
    publish = delivery.deliver

    def check_status(runtime, executor, *, partial):
        assert runtime.status == "reporting"
        publish(runtime, executor, partial=partial)
        assert runtime.status == "reporting"

    monkeypatch.setattr(delivery, "deliver", check_status)
    p = Provider(tmp_path, "aggregate")
    p.goal = ("Analyze the supplied sales dataset, calculate total revenue and revenue by product, "
              "identify the highest-revenue product, and generate a comparison chart and PDF report.")
    p.mid = p.service.create(dict(objective=p.goal, pdf_report=True, comparison_chart=True))
    p.runtime = p.service._missions[p.mid]
    p.file = p.service.import_input(p.mid, Path(__file__).resolve().parents[2]/"demo"/"sales_demo.csv")
    original = p.complete

    def complete(**kwargs):
        response = original(**kwargs)
        data = json.loads(response.content)
        if "review_summary" in data:
            data["verdict"] = review
            if review == "revision_required":
                data["issues"] = [dict(issue_id="i", severity="high", category="accuracy",
                                       description="Review disputed", required_correction="Check totals")]
        if "report_title" in data:
            data.update(executive_summary="Wrong total 999", key_findings=["Wrong leader"])
        return replace(response, content=json.dumps(data))

    def worker(ctx):
        def call(name, **kwargs):
            return dict(tool_id=name, arguments=dict(file_id=p.file, **kwargs),
                        required_permission="calculate", purpose="analysis")
        stats = call("calculate_statistics", column="revenue")
        if not ctx["observations"]:
            calls = [call("inspect_csv"), stats, stats]
        else:
            assert set(ctx["tools"]) == {"group_data"}
            calls = [stats, call("group_data", group_by=["product"], column="revenue", operation="sum")]
        return dict(decision="request_tools", tool_calls=calls)

    p.worker = worker
    p.complete = complete
    out = p.run()
    assert out.status == ("completed" if review == "approved" else "partially_completed")
    assert out.tool_executions == 7
    assert len(out.tasks[0].evidence_references) == 3
    assert len(p.contexts) == 2
    assert "Highest revenue: Laptop (250,000)" in out.tasks[0].output["interpretation"]
    assert "Wrong" not in str(out.report)
    assert [r["metadata"]["tool_id"] for r in p.runtime.tool_results] == [
        "inspect_csv", "calculate_statistics", "group_data", "generate_comparison_chart",
        "validate_artifact", "generate_pdf_report", "validate_artifact"]
    chart, pdf = out.report["artifact_references"]
    assert p.service.workspace.verify_artifact(p.mid, chart).media_type == "image/png"
    with fitz.open(p.service.workspace.resolve(p.mid, pdf)) as doc:
        text = " ".join(page.get_text() for page in doc)
        assert "272,500" in text and "Laptop" in text and "Wrong" not in text
        assert any(page.get_images() for page in doc)


def test_wrong_group_operation_cannot_complete(tmp_path):
    p = Provider(tmp_path, "wrong_group")
    p.runtime.definition.input.comparison_chart = True
    result = p.run()
    assert result.status == "awaiting_tools"
    assert not result.tasks[0].evidence_references
    assert not result.summary.artifact_count
    assert any(e["metadata"].get("code") == "outside_analysis" for e in result.events)
