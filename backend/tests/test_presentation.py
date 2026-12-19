import csv
import json
from pathlib import Path
from statistics import mean

import fitz
import pytest
from test_phase42_graph import Provider

root = Path(__file__).resolve().parents[2]
examples = json.loads((root/"frontend/src/examples.json").read_text())


@pytest.mark.parametrize("index", range(6))
def test_examples(tmp_path, index):
    case = examples[index]
    files = [root/"demo"/name for name in case["files"]]
    original = [f.read_bytes() for f in files]
    pdf = files[0].suffix == ".pdf"
    p = Provider(tmp_path, "pdf" if pdf else "aggregate")
    p.goal = case["objective"]
    p.mid = p.service.create(dict(objective=p.goal, pdf_report=case["pdf"], comparison_chart=case["chart"]))
    p.runtime = p.service._missions[p.mid]
    ids = [p.service.import_input(p.mid, f) for f in files]
    p.file = ids[0]
    calls = [("inspect_csv", {})]
    if index in (0, 3):
        column, key = ("revenue","product") if index == 0 else ("amount","category")
        calls.extend([("calculate_statistics", dict(column=column)),
                      ("group_data", dict(column=column, group_by=[key], operation="sum"))])
    if index == 2:
        calls.extend(("group_data", dict(column="marks", group_by=[k], operation="mean"))
                     for k in ["subject", "student"])
    if index == 4:
        calls.extend([("check_missing_values", {}), ("clean_dataset", dict(operations=[
            dict(operation="drop_duplicates"), dict(operation="trim",column="name"),
            dict(operation="trim",column="city"), dict(operation="drop_missing",column="email")])),
                      ("export_csv", {})])

    def worker(ctx):
        obs = ctx["observations"]
        if pdf and len(obs) == len(files):
            return dict(decision="complete_task", outcome="Findings", evidence_references=[o["result_id"] for o in obs],
                        citations=[dict(source_id=o["data"]["source_id"], result_id=o["result_id"],
                                        page=x["page"], finding=x["text"].strip()[:200])
                                   for o in obs for x in o["data"]["pages"]])
        name, args = ("read_pdf", {}) if pdf else calls[len(obs)]
        file_id = ids[len(obs)] if pdf else p.file
        if name == "export_csv":
            file_id = obs[-1]["artifact_references"][0]
        return dict(decision="request_tools", tool_calls=[dict(tool_id=name, arguments=dict(file_id=file_id, **args),
                    purpose="analysis", required_permission=p.service.tool_registry.get(name).permission.value)])

    from dataclasses import replace
    provider = p.complete

    def complete(**kwargs):
        response = provider(**kwargs)
        data = json.loads(response.content)
        if "planned_tasks" in data and not pdf:
            data["planned_tasks"][0]["required_capabilities"] = list(dict(calls))
        return replace(response, content=json.dumps(data))

    p.complete = complete
    p.worker = worker
    out = p.run()
    assert out.status == "completed", (out.failure, out.summary.limitations)
    assert [f.read_bytes() for f in files] == original
    paths = [p.service.workspace.resolve(p.mid, ref) for ref in out.report["artifact_references"]]
    if index == 4:
        rows = list(csv.DictReader(paths[0].open()))
        assert [(r["id"], r["name"], r["city"]) for r in rows] == [
            ("1","Ada","Pune"),("2","Bo","Delhi"),("4","Di","Kochi"),("6","Fay","Delhi")]
        assert all(r["email"] for r in rows)
        return
    with fitz.open(paths[-1]) as doc:
        text = " ".join(page.get_text() for page in doc)
        if pdf:
            assert set(ids) == {f["source_id"] for f in out.evidence["findings"]}
            assert all(t in text for t in (["Orchid","Cedar"] if index==1 else ["R1","R2","R3","awaiting","not started"]))
            return
        assert any(page.get_images() for page in doc)
    rows = list(csv.DictReader(files[0].open()))
    for record in out.evidence["tools"]:
        if record["tool"] != "group_data":
            continue
        args = record["arguments"]
        k, = args["group_by"]
        col = args["column"]
        aggregate = mean if index == 2 else sum
        expected = {v: aggregate(int(r[col]) for r in rows if r[k] == v) for v in {r[k] for r in rows}}
        assert {r[k]:r[col] for r in record["output"]["rows"]} == expected
        if index == 2:
            if k == "student":
                assert max(expected,key=expected.get) == "Chitra" and expected["Chitra"] == 94
            else:
                assert expected == {"Math":83,"Science":83,"English":81.5}
        else:
            assert sum(expected.values()) == (272500 if index==0 else 21300)
