"""Reconcile review claims with task-scoped evidence and publication checks."""
import re
from collections import defaultdict
from math import fsum, isclose
from statistics import median, pstdev

from app.orchestration.requirements import grouped_analysis, grouped_findings, required_tools


def operations(runtime):
    states = {}
    for task in list(runtime.tasks.values()):
        for tool in required_tools(task.definition):
            attempts = [r for r in runtime.tool_results if r["metadata"]["task_id"] == task.task_id
                        and r["metadata"]["tool_id"] == tool]
            state = "pending"
            for record in attempts:
                if record["metadata"]["status"] != "succeeded":
                    state = "failed"
                elif record["result_id"] in task.evidence_references:
                    state = "recovered" if state == "failed" else "satisfied"
            states[f"{task.task_id}/{tool}"] = state
    request = runtime.definition.input
    for enabled, tool in ((request.comparison_chart, "generate_comparison_chart"),
                          (request.pdf_report, "generate_pdf_report")):
        if enabled:
            delivered = (runtime.report or {}).get("artifact_references", [])
            ready = any(a["artifact_id"] in delivered for r in runtime.tool_results
                        if r["metadata"]["tool_id"] == tool and not r["metadata"]["task_id"]
                        for a in r["artifacts"])
            states[f"delivery/{tool}"] = ("satisfied" if ready else
                "failed" if runtime.status in {"failed","awaiting_tools","partially_completed"} else "pending")
    return states


def review_objective(runtime):
    """Exclude only application-managed publication from the content review."""
    request = runtime.definition.input
    text = request.objective
    if request.comparison_chart or request.pdf_report:
        formats = []
        if request.comparison_chart:
            formats.append(r"comparison chart")
        if request.pdf_report:
            formats.append(r"(?:detailed |structured )?pdf report")
        output = r"(?:an? )?(?:" + "|".join(formats) + ")"
        text = re.sub(r"(?:,\s*|\s+)(?:and )?(?:generate|produce|create|prepare) " + output
                      + r"(?: and " + output + r")?\.?$", ".", text, flags=re.I)
    return text


def verify_numbers(runtime, executor):
    """Cross-check task evidence against the integrity-checked source, without another model call."""
    import pandas as pd

    spec = grouped_analysis(runtime)
    if not spec or len(runtime.tasks) != 1:
        return False
    task, = runtime.tasks.values()
    if not (task.output or {}).get("numeric_findings"):
        return False
    records = {r.metadata.tool_id: r for r in
               (executor.results[ref] for ref in task.evidence_references)}
    mid = runtime.definition.mission_id
    for tool, args in spec.items():
        meta = records[tool].metadata
        if (meta.mission_id != mid or meta.task_id != task.task_id or meta.status != "succeeded"
                or any(meta.validated_arguments.get(k) != v for k, v in args.items())):
            raise ValueError("Evidence binding mismatch")
    group = spec["group_data"]
    column, key = group["column"], group["group_by"][0]
    frame = pd.read_csv(executor.workspace.resolve(mid, group["file_id"]))
    buckets = defaultdict(list)
    for label, value in zip(frame[key], frame[column]):
        buckets[label].append(0 if pd.isna(value) else value)
    rows = records["group_data"].data["rows"]
    stats = records["calculate_statistics"].data
    values = frame[column].dropna().tolist()
    if not values:
        raise ValueError("Empty measure")
    expected = dict(count=len(values), mean=fsum(values)/len(values), min=min(values),
                    max=max(values), median=median(values), std=pstdev(values))
    if any(not isclose(stats[k], v, rel_tol=1e-10, abs_tol=1e-9) for k,v in expected.items()):
        raise ValueError("Independent statistics mismatch")
    if (len(rows) != len(buckets) or {row[key] for row in rows} != set(buckets)
            or not all(isclose(row[column], fsum(buckets[row[key]]), rel_tol=1e-12, abs_tol=1e-9) for row in rows)
            or not isclose(stats["sum"], fsum(frame[column].dropna()), rel_tol=1e-12, abs_tol=1e-9)
            or stats["count"] != frame[column].count()
            or grouped_findings(records) != task.output["numeric_findings"]):
        raise ValueError("Independent aggregation mismatch")
    findings = task.output["numeric_findings"]
    if runtime.report["executive_summary"] != findings[0] or runtime.report["key_findings"] != findings[1:]:
        raise ValueError("Report differs from checked values")
    return True


def numerical_objection(text, runtime):
    """Recognize objections confined to checked aggregates.

    Never infer that an unknown group or a different claim is covered.
    This is called only after source, record, ranking and report equality.
    """
    spec = grouped_analysis(runtime)["group_data"]
    metric, dimension = spec["column"], spec["group_by"][0]
    task, = runtime.tasks.values()
    rows = next(r["data"]["rows"] for r in runtime.tool_results
                if r["metadata"]["tool_id"] == "group_data" and r["result_id"] in task.evidence_references)
    labels = {str(row[dimension]).lower(): row[metric] for row in rows}
    if not all(f"{label}: {value:,}" in runtime.report["key_findings"][0].lower()
               for label, value in labels.items()):
        return False
    # Confirm both the submitted evidence and the final report contain every
    # displayed value before classifying a challenge to numerical support.
    if not all(f"{label}: {value:,}" in task.output["interpretation"].lower()
               for label, value in labels.items()):
        return False
    words = set(re.findall(r"[a-z_]+", text))
    if metric not in words or not words.intersection({dimension, "total", "sum", "highest", "ranking"}):
        return False
    # Only a closed vocabulary about totals, ranking and per-group coverage
    # can be reconciled. A mixed criticism or unknown label stays open.
    allowed = set("""
        a an and are as at all be been but by candidate can could data dataset detail
        details detailed does each every explicitly for from fully has have in include
        included including is it its list listed may no not of on one only or output
        per provided provides evidence supported report reported results section show shown specific state stated
        than that the their this to was were which with without
        aggregate analysis average breakdown calculate calculated calculation calculations
        column comparison count entire equal figure figures group grouped grouping groups
        highest individual largest leading maximum mean median minimum numeric number
        numbers overall rank ranked ranking respective rows sorted statistics
        sum sums table tool total totals value values
        absent affect complete completeness discrepancy incorrect incorrectly incomplete
        inaccurate inaccurately inconsistent lacks miscalculated missing omitted omits
        """.split())
    allowed.update({metric, dimension, dimension+"s", metric+"s"})
    for label in labels:
        allowed.update(re.findall(r"[a-z_]+", label))
    return bool(words <= allowed)


def optional_dimension(text, runtime):
    """An additional grouping is optional only if absent from the user's requirements."""
    request = runtime.definition.input
    group = grouped_analysis(runtime)["group_data"]
    task, = runtime.tasks.values()
    columns = next(r["data"]["columns"] for r in runtime.tool_results
                   if r["metadata"]["tool_id"] == "inspect_csv" and r["result_id"] in task.evidence_references)
    requested = " ".join([request.objective, *request.constraints, *request.requested_deliverables,
                          *request.success_criteria.required_deliverables]).lower()
    metric = re.escape(group["column"])
    for column in columns:
        label = str(column).lower()
        if not label or label in requested or label in group["group_by"]:
            continue
        breakdown = rf"(?:the )?(?:total )?{metric} (?:breakdown )?by {re.escape(label)}"
        absence = rf"(?:(?:the )?(?:candidate )?(?:output|analysis|report) (?:does not include|lacks) {breakdown}|{breakdown} is (?:missing|not included)(?: in the analysis)?)"
        if re.fullmatch(absence + r"(?:, which could provide additional context)?", text):
            return label
    return None


def reconcile(runtime, numerical):
    """Only narrow, verifiable objections can be discharged. Publication is still mandatory."""
    report, request = runtime.report, runtime.definition.input
    critic, verifier = runtime.critic or {}, runtime.verification or {}
    recovered = {key.split("/")[-1] for key, state in operations(runtime).items() if state == "recovered"}
    warnings = set()
    unresolved = set()
    formats = []
    if request.comparison_chart:
        formats.append(r"(?:comparison )?chart")
    if request.pdf_report:
        formats.append(r"(?:detailed )?pdf report")
    item = r"(?:the )?(?:requested )?(?:" + "|".join(formats) + ")"
    missing = item + r"(?: and " + item + r")? (?:was|were|is|are) (?:not generated|missing|not provided)"

    def resolved(message):
        text = message.lower().strip(" .").replace("'", "").replace('"', "")
        if formats and re.fullmatch(missing, text):
            warnings.add("The model assessed files before delivery. Final file checks are shown separately.")
            return True
        if any(re.fullmatch(r"(?:the )?" + re.escape(tool) +
                            r"(?: tool)? was executed twice, with only one successful execution", text)
               for tool in recovered):
            warnings.add("The model counted a rejected attempt as an outstanding error.")
            return True
        if numerical:
            spec = grouped_analysis(runtime)["group_data"]
            metric, key = map(re.escape, (spec["column"], spec["group_by"][0]))
            dimension = optional_dimension(text, runtime)
            if dimension:
                warnings.add(f"The suggested breakdown by {dimension} was outside the requested scope.")
                return True
            if numerical_objection(text, runtime):
                warnings.add("Independent checks confirmed the total, each group value and the ranking in the report.")
                return True
            task, = runtime.tasks.values()
            refs = task.evidence_references + runtime.input_file_ids
            if (all(ref in task.output["interpretation"] and ref in report["evidence_references"] for ref in refs)
                    and re.fullmatch(r"(?:the )?(?:candidates? )?(?:output|report|analysis) (?:does not reference|lacks) "
                                     r"(?:the )?(?:specific )?tool results(?: or data)?(?: used to calculate "
                                     rf"(?:the )?total {metric} and {metric} by {key})?", text)):
                warnings.add("Source and calculation references were verified against the accepted task records.")
                return True
        return False

    issues = []
    resolved_ids = set()
    for issue in critic.get("issues", []):
        if issue["severity"] == "low" and issue["category"].lower() in {"formatting", "presentation", "typography"}:
            warnings.add(issue["description"])
        elif resolved(issue["description"]):
            resolved_ids.add(issue["issue_id"])
        else:
            issues.append(issue["description"])
    issues += critic.get("missing_requirements", [])
    checks = [c for c in verifier.get("checks", []) if c["mandatory"] and c["status"] != "passed"]
    objections = list(verifier.get("unverified_claims", []))
    # failed_checks may contradict a passed check with the same ID. Only
    # application-owned task completion checks can be independently resolved.
    confirmed = {f"task_{task.task_id}" for task in runtime.tasks.values()
                 if task.status == "completed" and task.evidence_references and numerical}
    for ref in verifier.get("failed_checks", []):
        if ref in resolved_ids:
            continue
        if ref in confirmed and any(c["check_id"] == ref and c["status"] == "passed"
                                    for c in verifier.get("checks", [])):
            warnings.add("A disputed completion check passed against the task and its evidence.")
        else:
            objections.append("A required verification check failed." if re.fullmatch(r"[\w-]+", ref) else ref)
    # A failed mandatory check or an unexplained negative verdict stays blocking.
    for reason in issues + objections:
        if not resolved(reason):
            unresolved.add(reason)
    verified_tasks = confirmed and all(any(c["check_id"] == ref and c["status"] == "passed"
                                          for c in verifier.get("checks", [])) for ref in confirmed)
    explained_uncertainty = (verified_tasks
                             and resolved_ids and not unresolved and not verifier.get("required_additional_verification"))
    if (critic.get("verdict") == "revision_required" and not issues and not critic.get("issues")
            or verifier.get("verdict") != "passed" and not objections and not verifier.get("failed_checks")
            and not explained_uncertainty or checks):
        unresolved.add("Mandatory verification remains unresolved.")
    for field in ("limitations", "unverified_findings"):
        report[field] = list(dict.fromkeys(v for v in report.get(field, []) if not resolved(v)))
    unresolved.update(report["unverified_findings"])
    report["review_warnings"] = sorted(warnings)
    report["unresolved"] = sorted(unresolved)
    report["numbers_checked"] = numerical
    return bool(warnings) and not unresolved and bool(issues or resolved_ids or objections or verifier.get("failed_checks"))
