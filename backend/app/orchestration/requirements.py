"""Bind accepted operation proposals to dispatcher records, never worker claims."""
import re
from app.services.workspace_service import WorkspaceError


def required_tools(task):
    return {x.removeprefix("tool:") for x in task.required_capabilities
            if x not in {"supplied_evidence_analysis", "tool_proposal"}} | {op.tool_id for op in task.operations}


def requirements(runtime, task):
    tools = required_tools(task)
    text = (task.description+". "+task.expected_output).lower()
    if len(runtime.tasks)==1:
        text += ". "+runtime.definition.input.objective.lower()
    formats = {f["media_type"] for f in runtime.inputs.values()}
    if ".pdf" in formats and ("pdf" in text or not tools) and (tools != {"inspect_file"} or re.search(r"\b(read|analyze|analyse|summari\w*|findings)\b", text)):
        tools.add("read_pdf")
    if formats.intersection({".txt",".md"}) and (not tools or re.search(r"\b(read|analyze|summari\w*|findings)\b", text)):
        tools.add("read_text")
    if ".csv" in formats:
        if re.search(r"\b(total|statistics|average|sum)\b", text):
            tools.add("calculate_statistics")
        if re.search(r"\b(group(?:ed)? by|revenue by|per product)\b", text):
            tools.add("group_data")
        if not tools:
            tools.add("inspect_csv")
    if len(runtime.tasks) == 1 and grouped_analysis(runtime) and not task.operations:
        text = runtime.definition.input.objective.lower()
    return tools, text


def accepts(runtime, task, decision, executor):
    if decision.citations:
        for citation in decision.citations:
            record = executor.results.get(citation.result_id)
            if (citation.result_id not in decision.evidence_references or not record
                    or record.metadata.tool_id != "read_pdf"
                    or record.data.get("source_id") != citation.source_id):
                return False
            quote = " ".join(citation.finding.split())
            if not quote or not any(page["page"] == citation.page and quote in " ".join(page["text"].split())
                                    for page in record.data["pages"]):
                return False
        rendered = "\n".join(f"{c.source_id} Page {c.page}: {c.finding}" for c in decision.citations)
        return covers(runtime, task, executor, set(decision.evidence_references),
                      decision.artifact_references, rendered)
    return covers(runtime, task, executor, set(decision.evidence_references),
                  decision.artifact_references, decision.outcome)


def covers(runtime, task, executor, refs, artifact_refs=(), outcome=None):
    """Check operation coverage separately from a worker's proposed conclusion."""
    definition = task.definition
    tools, text = requirements(runtime, definition)
    if not tools or not refs:
        return False
    records = []
    artifacts = set()
    mid = runtime.definition.mission_id
    permitted = {result["result_id"] for result in runtime.tool_results
                 if result["metadata"]["task_id"] == task.task_id}
    if not refs <= permitted:
        return False
    for ref in refs:
        result = executor.results.get(ref)
        if not result or result.metadata.status.value != "succeeded":
            return False
        meta = result.metadata
        if meta.mission_id != mid or meta.task_id != task.task_id:
            return False
        records.append(result)
        artifacts.update(a.artifact_id for a in result.artifacts)
    if not set(artifact_refs) <= artifacts:
        return False
    try:
        for artifact in artifacts:
            executor.workspace.verify_artifact(mid, artifact)
    except (WorkspaceError, OSError):
        return False
    if "inspect" in text and "calculate_statistics" in tools and "inspect_csv" not in tools:
        sources = {r.metadata.validated_arguments.get("file_id") for r in records
                   if r.metadata.tool_id == "calculate_statistics"}
        if not any(r["metadata"]["task_id"] == task.task_id and r["metadata"]["tool_id"] == "inspect_csv"
                   and r["metadata"]["status"] == "succeeded"
                   and r["metadata"]["validated_arguments"].get("file_id") in sources for r in runtime.tool_results):
            return False
    for tool in tools:
        specs = [op.arguments for op in definition.operations if op.tool_id == tool] or [{}]
        for spec in specs:
            expected = dict(spec)
            if tool in {"calculate_statistics", "group_data"}:
                # Prefer explicit column bindings. Legacy plans can name a metric
                # immediately before/after an aggregate, or before "by".
                columns = re.findall(r"\b(?:total|average|sum of|statistics for) (?:the )?(\w+)", text)
                columns += re.findall(r"\b(\w+) (?:total|statistics|by)\b", text)
                if len(runtime.tasks)==1:
                    requested = re.findall(r"\b(?:total|average|sum of|statistics for) (?:the )?(\w+)", runtime.definition.input.objective.lower())
                    if len(set(requested))==1:
                        columns = requested
                columns = [c for c in columns if c not in {"and","the","calculate","then","group","for","a","of","dataset","sales"}]
                if len(set(columns)) == 1:
                    if str(expected.get("column", columns[0])).lower() != columns[0]:
                        return False
                    expected.setdefault("column", columns[0])
                if not expected.get("column"):
                    return False
                if tool == "group_data":
                    group = re.search(r"\b(?:by|per) (\w+)", text)
                    if group:
                        if expected.get("group_by", [group[1]]) != [group[1]]:
                            return False
                        expected.setdefault("group_by", [group[1]])
                    if not expected.get("group_by"):
                        return False
                    if "total" in text and expected.get("operation","sum") != "sum":
                        return False
                    expected.setdefault("operation", "sum")
            if "file_id" in executor.registry.get(tool).input_model.model_fields:
                sources = [key for key, info in runtime.inputs.items()
                           if key in text or info["filename"].lower() in text]
                if not sources:
                    sources = list(runtime.inputs)
                if len(sources)==1:
                    expected.setdefault("file_id", sources[0])
                    if expected["file_id"] != sources[0]:
                        return False
                elif expected.get("file_id") not in sources:
                    return False
            def matches_arguments(record):
                actual = record.metadata.validated_arguments
                for key, value in expected.items():
                    if actual.get(key) == value:
                        continue
                    if key == "file_id" and tool == "inspect_csv" and "file_id" not in spec:
                        derived = actual.get(key)
                        if derived in artifacts and value in executor.workspace.artifacts[derived].source_refs:
                            continue
                    return False
                return True

            matches = [r for r in records if r.metadata.tool_id == tool and matches_arguments(r)]
            if not matches:
                return False
            if tool in {"generate_chart","generate_comparison_chart","export_csv","clean_dataset","filter_data"} and not any(r.artifacts for r in matches):
                return False
            if tool in {"read_pdf","read_text"}:
                if not outcome or expected["file_id"] not in outcome:
                    return False
                if tool == "read_pdf":
                    pages = {p["page"] for r in matches for p in r.data["pages"] if p["text"].strip()}
                    cited = set(map(int, re.findall(r"\b(?:page|p)\.?\s*(\d{1,3})\b", outcome, re.I)))
                    requested = set(map(int, re.findall(r"\bpage\s+(\d{1,3})\b", text)))
                    if not cited or not cited <= pages or not requested <= cited:
                        return False
                elif not any(r.data["content"].strip() for r in matches):
                    return False
    return True


def grouped_analysis(runtime):
    """Resolve only a single unfiltered total and its single-key breakdown."""
    request = runtime.definition.input
    if not (request.pdf_report or request.comparison_chart) or len(runtime.inputs) != 1:
        return None
    file_id, info = next(iter(runtime.inputs.items()))
    text = request.objective.lower()
    if info["media_type"] != ".csv" or re.search(
        r"\b(filter\w*|subset|where|only|above|below|exclude|greater|less|threshold|"
        r"export\w*|clean\w*|missing|median|average|mean|metadata|distinct|duplicates)\b", text
    ):
        return None
    totals = set(re.findall(r"\b(?:total|sum of) (\w+)", text))
    groups = set(re.findall(r"\b(\w+) (?:by|per) (\w+)", text))
    if len(totals) != 1 or len(groups) != 1:
        return None
    column, key = groups.pop()
    if column not in totals or column == key:
        return None
    return {
        "inspect_csv": dict(file_id=file_id),
        "calculate_statistics": dict(file_id=file_id, column=column),
        "group_data": dict(file_id=file_id, column=column, group_by=[key], operation="sum"),
    }


def grouped_findings(records):
    """Use only the dispatcher records that passed task coverage."""
    from math import fsum, isclose
    stats = records["calculate_statistics"].data
    rows = records["group_data"].data["rows"]
    column = stats["column"]
    key, = records["group_data"].metadata.validated_arguments["group_by"]
    if not rows or not stats["count"] or not isclose(
        fsum(row[column] for row in rows), stats["sum"], rel_tol=1e-12, abs_tol=1e-9
    ):
        return None
    ranked = sorted(rows, key=lambda row: row[column], reverse=True)
    leaders = ", ".join(str(r[key]) for r in ranked if r[column] == ranked[0][column])
    values = "; ".join(f"{r[key]}: {r[column]:,}" for r in ranked)
    return [f"Total {column}: {stats['sum']:,}",
            f"{column.capitalize()} by {key}: {values}",
            f"Highest {column}: {leaders} ({ranked[0][column]:,})"]
