"""Bounded comparison of registered documents using cited source lines."""
from collections import defaultdict
import re

from app.schemas.agents import AgentRole
from app.schemas.tasks import TaskDefinition
from app.tools.compatibility import READERS


def tasks_for(runtime):
    tasks = []
    for i, (source, meta) in enumerate(runtime.inputs.items(), 1):
        task_id = f"extract_{i}"
        runtime.document_sources[task_id] = source
        tasks.append(TaskDefinition(task_id=task_id, assigned_agent=AgentRole.RESEARCHER,
                     description=f"Read {meta['filename']}", required_capabilities=[READERS[meta["media_type"]]],
                     expected_output="Source-bound document text"))
    tasks.append(TaskDefinition(task_id="compare_documents", assigned_agent=AgentRole.RESEARCHER,
                 description="Compare the extracted documents and cite supporting passages.",
                 dependencies=list(runtime.document_sources), expected_output="Cited comparison with uncertainties"))
    return tasks


def pages(data):
    return data["pages"] if "pages" in data else [{"page": 1, "text": data["content"]}]


def catalog(observations):
    lines = []
    for obs in observations:
        for page in pages(obs.data):
            for line in page["text"].splitlines():
                if line.strip():
                    lines.append(dict(source_id=obs.data["source_id"], result_id=obs.result_id,
                                      page=page["page"], finding=line.strip()))
    if not lines or len(lines) > 100 or sum(len(c["finding"]) for c in lines) > 12000:
        raise ValueError("Comparison exceeds the source window")
    return lines


# Match explicit work-item identifiers, not arbitrary numbers in dates or amounts.
KEY = re.compile(r"^\s*(?:[-*#]+\s*)?([a-z]{1,12}[-_]?\d+(?:\.\d+)*)\b", re.I)


def state(text):
    if re.search(r"\b(unclear|unknown|not confirmed|no evidence|unconfirmed|undetermined)\b", text, re.I):
        return "Unclear"
    if re.search(r"\b(not (?:yet )?(?:started|complete[dt]?|done|implemented|delivered|approved|accepted)|pending|awaiting|outstanding|blocked|failed|incomplete|open)\b", text, re.I):
        return "Outstanding"
    if re.search(r"\b(partial\w*|in progress|underway|in development)\b", text, re.I):
        return "Partial"
    if re.search(r"\b(requires?|must|should|shall|plans? to|will|needs? to|not|never)\b", text, re.I):
        return None
    if re.search(r"\b(completed|done|delivered|implemented|approved|accepted|passed|finished|deployed|resolved|verified)\b", text, re.I):
        return "Completed"
    return None


def compare(observations, decision):
    lines = catalog(observations)
    refs = [o.result_id for o in observations]
    if set(refs) != set(decision.evidence_references):
        raise ValueError("Missing evidence reference")
    for citation in decision.citations:
        if not any(citation.source_id == o.data["source_id"] and citation.result_id == o.result_id
                   and any(p["page"] == citation.page and citation.finding.strip() in p["text"]
                           for p in pages(o.data)) for o in observations):
            raise ValueError("Invalid citation")
    keyed = defaultdict(list)
    for i, line in enumerate(lines):
        key = KEY.match(line["finding"])
        if key:
            keyed[key[1].upper()].append(i)
    groups = list(keyed.values())
    # The Researcher can associate differently worded passages. It cannot supply
    # quote text, source metadata, or overwrite a registered identifier match.
    assigned = {i for group in groups for i in group}
    for proposal in decision.links:
        indexes = list(dict.fromkeys(n - 1 for n in proposal))
        if any(i < 0 or i >= len(lines) for i in indexes):
            raise ValueError("Unknown passage")
        if assigned.intersection(indexes):
            continue
        if len({lines[i]["source_id"] for i in indexes}) >= 2:
            groups.append(indexes)
            assigned.update(indexes)
    for i, line in enumerate(lines):
        if i not in assigned and (state(line["finding"]) or re.search(r"\b(must|shall|requires?)\b", line["finding"], re.I)):
            groups.append([i])
    rows = []
    for indexes in groups:
        cites = [lines[i] for i in indexes]
        states = {s for c in cites if (s := state(c["finding"]))}
        status = next(iter(states)) if len(states) == 1 and len({c["source_id"] for c in cites}) > 1 else "Unclear"
        rows.append(dict(status=status, citations=cites))
    if not rows:
        raise ValueError("No comparable evidence")
    return rows


def describe(runtime, citation):
    meta = runtime.inputs[citation["source_id"]]
    location = f"Page {citation['page']}" if meta["media_type"] == ".pdf" else "Text"
    return f"{meta['filename']} ({location}): {citation['finding']}"


def render(runtime, rows):
    return [row["status"] + " - " + " | ".join(describe(runtime, c) for c in row["citations"]) for row in rows]


def validate_read(record, source, mid, task_id, tool):
    meta, data = record.metadata, record.data
    if (meta.status != "succeeded" or meta.task_id != task_id or meta.mission_id != mid
            or meta.tool_id != tool or meta.validated_arguments.get("file_id") != source
            or data.get("source_id") != source or data.get("partial")
            or not any(p["text"].strip() for p in pages(data))
            or [p["page"] for p in pages(data)] != list(range(1, data.get("page_count", 1)+1))):
        raise ValueError("Incomplete source")


def verify(runtime, executor, registered, summaries):
    mid = runtime.definition.mission_id
    if len(summaries) != 1:
        raise ValueError("Missing comparison")
    summary, = summaries
    task = runtime.tasks[summary.task_id]
    records = []
    for dep, source in runtime.document_sources.items():
        executor.workspace.resolve(mid, source)
        ref, = runtime.tasks[dep].evidence_references
        record = executor.results[ref]
        validate_read(record, source, mid, dep, READERS[runtime.inputs[source]["media_type"]])
        if record.result_id != ref or registered[ref] != record.model_dump(mode="json"):
            raise ValueError("Changed extraction")
        records.append(executor.observation(record))
    from app.agents.researcher import comparison_contract
    refs = [o.result_id for o in records]
    decision = next(d["decision"] for d in runtime.decisions if d["task"] == task.task_id)
    rows = compare(records, comparison_contract(refs).model_validate(decision))
    if (task.evidence_references != refs or set(task.definition.dependencies) != set(runtime.document_sources)
            or rows != task.output["comparison"] or summary.rendered_summary != "\n".join(render(runtime, rows))
            or [c.model_dump() for c in summary.findings] != [c for row in rows for c in row["citations"]]):
        raise ValueError("Changed comparison")
    sources = {c.source_id for c in summary.findings}
    missing = set(runtime.inputs) - sources
    if any(row["status"] == "Unclear" for row in rows):
        missing.add("uncertain")
    return dict(kind="research", checks=["Document identity and complete extraction", "Source and passage references"],
                missing=sorted(missing), comparison=rows)


def overview(rows):
    from collections import Counter
    counts = Counter(row["status"] for row in rows)
    return f"{len(rows)} items compared. " + ", ".join(f"{k}: {counts[k]}" for k in
        ("Completed", "Outstanding", "Partial", "Unclear")) + "."


def report_sections(runtime, rows):
    sections = ["Objective\n" + runtime.definition.input.objective,
                "Documents analyzed\n" + "\n".join(v["filename"] for v in runtime.inputs.values()),
                "Executive summary\n" + overview(rows)]
    table = []
    for row in rows:
        quotes = [describe(runtime, c) for c in row["citations"]]
        table.append([quotes[0], "\n".join(quotes[1:]) or "No corroborating source", row["status"]])
    for status in ("Completed", "Outstanding", "Partial", "Unclear"):
        items = [str(i) + ". " + row["citations"][0]["finding"] for i, row in enumerate(rows, 1)
                 if row["status"] == status]
        if items or status in ("Completed", "Outstanding"):
            sections.append(status + " requirements\n" + ("\n".join(items) or "None established."))
    sections.extend(["Conclusion\n" + ("Further evidence is needed for unresolved items."
                     if any(r["status"] != "Completed" for r in rows) else "All matched items report completion."),
                     "Limitations\nStatuses interpret supplied statements only. They do not independently certify implementation. "
                     "Conflicting or insufficient evidence is marked unclear."])
    return sections, table
