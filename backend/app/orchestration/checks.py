"""Application-owned requirements. Review text is retained for inspection only."""
from math import fsum

import pandas as pd

from app.orchestration.csv_steps import csv_steps, recap
from app.orchestration.numeric import close, require


def verify_operations(runtime, executor, summaries):
    steps = csv_steps(runtime)
    if not steps and not summaries and not runtime.document_sources:
        return None
    if any(task.status != "completed" for task in runtime.tasks.values()):
        return None
    mid = runtime.definition.mission_id
    registered = {r["result_id"]: r for r in runtime.tool_results}

    def trusted(task, ref, name):
        result = executor.results[ref]
        meta = result.metadata
        require(ref in task.evidence_references and result.result_id == ref
                and meta.mission_id == mid and meta.task_id == task.task_id
                and meta.status == "succeeded" and meta.tool_id == name
                and result.model_dump(mode="json") == registered[ref], "Invalid execution reference")
        return result

    if runtime.document_sources:
        from app.orchestration.documents import verify
        return verify(runtime, executor, registered, summaries)

    if summaries:
        sources = set()
        for summary in summaries:
            task = runtime.tasks[summary.task_id]
            require(summary.findings, "Missing source evidence")
            for finding in summary.findings:
                result = trusted(task, finding.result_id, "read_pdf")
                executor.workspace.resolve(mid, finding.source_id)
                quote = " ".join(finding.finding.split())
                require(quote and finding.source_id in runtime.inputs
                        and result.data["source_id"] == finding.source_id
                        and any(page["page"] == finding.page and quote in " ".join(page["text"].split())
                                for page in result.data["pages"]), "Unconfirmed citation")
                sources.add(finding.source_id)
        if len(summaries) != len(runtime.tasks):
            return None
        return dict(kind="research", checks=["Page excerpts and source references"],
                    missing=sorted(set(runtime.inputs) - sources))

    task, = runtime.tasks.values()
    refs = task.evidence_references
    require(len(set(refs)) == len(refs) == len(steps) and task.output["results"] == refs,
            "Missing CSV evidence")
    file_id, = runtime.inputs
    frame = pd.read_csv(executor.workspace.resolve(mid, file_id))
    records = []
    checks = []
    for ref, (name, args) in zip(refs, steps):
        result = trusted(task, ref, name)
        actual = result.metadata.validated_arguments
        if args:
            expected = executor.registry.get(name).input_model.model_validate(args).model_dump(mode="json")
            require(actual == expected, "Operation changed")
        data = result.data
        if name == "inspect_csv":
            require(data["rows"] == len(frame) and data["columns"] == list(frame), "Shape mismatch")
            checks.append("Source schema and row count")
        elif name == "group_data":
            key, = args["group_by"]
            column = args["column"]
            buckets = {}
            for label, value in zip(frame[key], frame[column]):
                require(not pd.isna(label) and not pd.isna(value), "Incomplete group")
                buckets.setdefault(label, []).append(value)
            means = {label: fsum(v)/len(v) for label, v in buckets.items()}
            rows = data["rows"]
            require(means and len(rows) == len(means) and {r[key] for r in rows} == set(means)
                    and data["operation"] == "mean"
                    and all(close(r[column], means[r[key]]) for r in rows), "Mean mismatch")
            checks.append(f"Means and ranking by {key}")
        elif name == "check_missing_values":
            require(all(data["missing"][k]["count"] == frame[k].isna().sum() for k in frame),
                    "Missing value count mismatch")
            checks.append("Missing value counts")
        elif name == "clean_dataset":
            require(data["original_rows"] == len(frame), "Wrong input size")
            frame = frame.drop_duplicates().copy()
            for op in args["operations"][1:3]:
                key = op["column"]
                frame[key] = frame[key].str.strip()
            frame = frame.dropna(subset=[args["operations"][-1]["column"]]).reset_index(drop=True)
            require(data["result_rows"] == len(frame), "Wrong cleaned size")
        elif name == "export_csv":
            require(actual["file_id"] == records[-1].artifacts[0].artifact_id, "Export source changed")
            artifact = result.artifacts[0].artifact_id
            executor.workspace.verify_artifact(mid, artifact)
            require(frame.equals(pd.read_csv(executor.workspace.resolve(mid, artifact))), "Bad export")
            if runtime.report is not None:
                require(runtime.report["artifact_references"] == [artifact], "Missing export")
            checks.append("Cleaned rows and exported CSV")
        records.append(result)
    lines = recap(records)
    require(task.output["interpretation"] == "\n".join(lines), "Task result changed")
    if runtime.report is not None:
        require(runtime.report["evidence_references"] == [file_id, *refs]
                and runtime.report["key_findings"] == lines, "Report mismatch")
    subjects = ["cleaning"] if steps[-1][0] == "export_csv" else ["groups", "ranking"]
    return dict(kind="csv", subjects=subjects, checks=checks, findings=lines, missing=[])
