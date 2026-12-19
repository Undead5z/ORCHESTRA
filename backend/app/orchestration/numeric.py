"""Source-bound numerical facts. No reviewer prose is parsed here."""
from collections import defaultdict
from math import fsum, isclose, isfinite
from statistics import median, pstdev

import pandas as pd

from app.orchestration.requirements import grouped_analysis


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def close(a, b):
    if type(a) not in (int, float) or type(b) not in (int, float):
        return False
    if isinstance(a, int) and isinstance(b, int):
        return a == b
    return isfinite(a) and isfinite(b) and isclose(a, b, rel_tol=1e-12, abs_tol=1e-9)


def candidate(records):
    group = records["group_data"]
    args = group.metadata.validated_arguments
    key, = args["group_by"]
    column = args["column"]
    rows = group.data["rows"]
    ranked = sorted(rows, key=lambda row: row[column], reverse=True)
    return dict(file_id=args["file_id"], column=column, dimension=key,
                rows=records["inspect_csv"].data["rows"],
                statistics=dict(records["calculate_statistics"].data),
                groups=[dict(row) for row in rows],
                ranking=[row[key] for row in ranked],
                highest=[row[key] for row in ranked if close(row[column], ranked[0][column])],
                lowest=[row[key] for row in ranked if close(row[column], ranked[-1][column])],
                references={name: r.result_id for name, r in records.items()})


def render(facts):
    column, key = facts["column"], facts["dimension"]
    amounts = {row[key]: row[column] for row in facts["groups"]}
    values = "; ".join(f"{label}: {amounts[label]:,}" for label in facts["ranking"])
    lines = [f"Total {column}: {facts['statistics']['sum']:,}",
             f"{column.capitalize()} by {key}: {values}"]
    for extreme in ("highest", "lowest"):
        labels = facts[extreme]
        names = ", ".join(map(str, labels))
        lines.append(f"{extreme.capitalize()} {column}: {names} ({amounts[labels[0]]:,})")
    return lines


def verify_numbers(runtime, executor):
    """Check independent source buckets against dispatch, task and public record copies."""
    spec = grouped_analysis(runtime, require_delivery=False)
    if not spec or len(runtime.tasks) != 1:
        return None
    task, = runtime.tasks.values()
    if task.definition.operations or task.status != "completed":
        return None
    facts = (task.output or {}).get("numerical_evidence")
    require(facts and set(facts["references"]) == set(spec), "Missing structured evidence")
    mid = runtime.definition.mission_id
    file_id = spec["inspect_csv"]["file_id"]
    source = executor.workspace.resolve(mid, file_id)
    require(runtime.inputs[file_id]["sha256"] == executor.workspace.inputs[file_id].sha256,
            "Source registration changed")
    frame = pd.read_csv(source)
    column = spec["group_data"]["column"]
    key, = spec["group_data"]["group_by"]
    require(column in frame and key in frame and pd.api.types.is_numeric_dtype(frame[column]),
            "Invalid columns")
    require((facts["file_id"], facts["column"], facts["dimension"]) == (file_id, column, key),
            "Wrong source or measure")
    refs = task.evidence_references
    require(len(refs) == len(spec) and set(refs) == set(facts["references"].values())
            and refs == task.output["results"], "Missing result reference")
    registered = {r["result_id"]: r for r in runtime.tool_results}
    records = {}
    for tool, args in spec.items():
        ref = facts["references"][tool]
        record = executor.results[ref]
        meta = record.metadata
        require(record.result_id == ref and meta.mission_id == mid and meta.task_id == task.task_id
                and meta.tool_id == tool and meta.status == "succeeded" and file_id in meta.input_references
                and all(meta.validated_arguments.get(k) == v for k, v in args.items())
                and record.model_dump(mode="json") == registered[ref], "Dispatcher evidence changed")
        records[tool] = record.data
    inspection = records["inspect_csv"]
    require(inspection["rows"] == len(frame) == facts["rows"] and inspection["columns"] == list(frame),
            "Dataset shape mismatch")
    values = frame[column].dropna().tolist()
    require(values and all(isfinite(v) for v in values), "Missing or invalid values")
    expected = dict(sum=fsum(values), mean=fsum(values)/len(values), min=min(values),
                    max=max(values), median=median(values), std=pstdev(values))
    for stats in (facts["statistics"], records["calculate_statistics"]):
        require(stats["count"] == len(values) and stats["column"] == column
                and all(close(stats[k], v) for k, v in expected.items()), "Statistics mismatch")
    buckets = defaultdict(list)
    for label, value in zip(frame[key], frame[column]):
        require(not pd.isna(label), "Missing group identity")
        buckets[label].append(0 if pd.isna(value) else value)
    sums = {label: fsum(amounts) for label, amounts in buckets.items()}
    require(records["group_data"]["operation"] == "sum", "Wrong aggregation")
    for rows in (records["group_data"]["rows"], facts["groups"]):
        require(len(rows) == len(sums) and {r[key] for r in rows} == set(sums)
                and all(close(r[column], sums[r[key]]) for r in rows), "Group mismatch")
    ranking = facts["ranking"]
    require(len(ranking) == len(sums) and set(ranking) == set(sums)
            and all(close(sums[k], v) for k, v in zip(ranking, sorted(sums.values(), reverse=True))),
            "Ranking mismatch")
    for name, extreme in (("highest", max), ("lowest", min)):
        target = extreme(sums.values())
        labels = {k for k, v in sums.items() if close(v, target)}
        require(len(facts[name]) == len(labels) and set(facts[name]) == labels, "Extremum mismatch")
    if runtime.report is not None:
        require(runtime.report["evidence_references"] == [file_id, *refs], "Report lost evidence")
    return facts


def assessment(runtime, facts):
    """A checked fact never depends on how a model describes it."""
    report = runtime.report
    verified = ["Source identity and schema", "Row count and statistics",
                "Grouped values", "Ranking, highest and lowest groups", "Evidence references"]
    report["application_checks"] = verified
    report["numbers_checked"] = True
    report["numerical_evidence"] = facts
    lines = render(facts)
    report.update(report_title="Grouped analysis", executive_summary=lines[0], key_findings=lines[1:],
                  verified_conclusions=[], sections=[], recommendations=[],
                  methodology="Independent aggregation of the registered CSV and comparison with tool records.")
    task, = runtime.tasks.values()
    task.output["numeric_findings"] = lines
    return assess_requirements(runtime, {"statistics", "groups", "ranking", "references"})


def assess_requirements(runtime, owned, missing=()):
    """Scope objections to requirements. Never use prose to decide polarity."""
    report = runtime.report
    reviews = runtime.critic, runtime.verification
    if any(review.get("observations") is None for review in reviews):
        return False
    request = runtime.definition.input
    owned = owned | {"presentation"}
    if request.pdf_report or request.comparison_chart:
        owned.add("delivery")  # Publication must still pass before terminal success.
    unresolved = []
    if "uncertain" in missing:
        unresolved.append("Comparison evidence is missing or contradictory.")
    if set(missing) - {"uncertain"}:
        unresolved.append("Some supplied sources have no validated citations.")
    if request.constraints or request.requested_deliverables or request.success_criteria.required_deliverables:
        unresolved.append("Additional requirements need independent review.")
    notes = []
    for review in reviews:
        for item in review["observations"]:
            notes.append(item["observation"])
            if item["outcome"] in {"failed", "unverified"} and item["subject"] not in owned:
                unresolved.append({
                    "unsupported_claim": "A claim needs supporting evidence.",
                    "coverage": "The requested scope needs further verification.",
                    "unverified_requirement": "A requested requirement needs further verification.",
                }.get(item["subject"], "A review concern falls outside the independent checks."))
    if report.get("evidence_only"):
        unresolved.append("The Reporter could not produce a validated summary.")
    report.update(review_warnings=list(dict.fromkeys(notes)),
                  unresolved=list(dict.fromkeys(unresolved)))
    if "groups" in owned or "cleaning" in owned:
        # The application replaces the model's proposed text in full for CSV.
        report.update(limitations=[], unverified_findings=[])
    return True
