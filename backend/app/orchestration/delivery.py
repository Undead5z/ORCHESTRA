"""Publish requested deliverables through the existing dispatcher."""
from app.schemas.agents import AgentRole
from app.schemas.events import MissionEventType as Event
from app.schemas.tools import ToolInvocation


def deliver(runtime, executor, *, partial=False):
    request = runtime.definition.input
    mid = runtime.definition.mission_id
    report = runtime.report
    cited = {ref for task in runtime.tasks.values() for ref in task.evidence_references}
    records = [r for r in runtime.tool_results if r["result_id"] in cited and r["metadata"]["status"]=="succeeded"]
    published = []
    report["artifact_references"] = []

    def call(role, tool, **args):
        invocation = ToolInvocation(mission_id=mid,agent_role=role,tool_id=tool,arguments=args)
        result = executor.execute(invocation)
        runtime.tool_results.append(result.model_dump(mode="json"))
        runtime.event(Event.TOOL_FAILED if result.error else Event.TOOL_COMPLETED,tool,agent_role=role,
                      metadata=dict(tool_id=tool,invocation_id=invocation.invocation_id,result_id=result.result_id))
        if result.error:
            raise ValueError(result.error.code)
        return result

    def publish(role, tool, **args):
        artifact = call(role,tool,**args).artifacts[0]
        check = call(AgentRole.VERIFIER,"validate_artifact",artifact_id=artifact.artifact_id)
        if not check.data["valid"]:
            raise ValueError("Invalid artifact")
        published.append(artifact.artifact_id)
        runtime.event(Event.ARTIFACT_GENERATED,tool,metadata={"artifact_id":artifact.artifact_id})
        return artifact.artifact_id

    chart = None
    if request.comparison_chart:
        group = next((r for r in records if r["metadata"]["tool_id"]=="group_data"
                      and len(r["metadata"]["validated_arguments"]["group_by"])==1),None)
        if not group:
            raise ValueError("Comparison requires a single grouping key")
        a = group["metadata"]["validated_arguments"]
        x,y = a["group_by"][0],a["column"]
        chart = publish(AgentRole.EXECUTOR,"generate_comparison_chart",file_id=a["file_id"],
                        x=x,y=y,aggregate=a["operation"],result_id=group["result_id"],chart_type="bar",title=f"{y} by {x}")
    if request.pdf_report:
        sections=[]
        def add(title,items):
            if items:
                sections.append(title+"\n"+"\n".join(items))
        add("Objective",[request.objective])
        if partial:
            add("Review pending",["This evidence report contains only validated source excerpts and tool results. The mission review did not pass."])
        else:
            add("Executive summary",[report["executive_summary"]])
            add("Key findings",report.get("key_findings"))
        add("Evidence",[f"{c['source_id']} Page {c['page']}: {c['finding']} [{c['result_id']}]"
                        for summary in report.get("validated_research",[]) for c in summary["findings"]])
        if not partial and not report.get("validated_research"):
            add("Research",runtime.research_findings)
        for r in records:
            data=r["data"]
            tool=r["metadata"]["tool_id"]
            if tool=="inspect_csv":
                add("Dataset",[f"{data['rows']} rows. Columns: "+", ".join(data["columns"])])
            if tool=="calculate_statistics":
                add(data["column"],[f"Sum {data['sum']:,.2f}   |   Mean {data['mean']:,.2f}   |   Count {data['count']}"])
            if tool=="group_data" and data["operation"]=="sum" and data["rows"] and not report.get("numbers_checked"):
                column=r["metadata"]["validated_arguments"]["column"]
                highest=max(data["rows"],key=lambda row:row[column])
                add("Highest grouped total",["   /   ".join(f"{k}: {v}" for k,v in highest.items())])
            if tool=="group_data":
                add("Grouped results ("+data["operation"]+")",["   /   ".join(f"{k}: {v}" for k,v in row.items()) for row in data["rows"]])
        add("Sources",[f"{v['filename']}  {k}" for k,v in runtime.inputs.items()]
            + [s.source_id for s in request.source_excerpts])
        if report.get("numbers_checked"):
            if partial:
                add("Verified numerical findings", report["key_findings"])
            add("Calculation references", [f"{r['metadata']['tool_id']}: {r['result_id']}" for r in records])
        if not partial:
            add("Conclusion",report.get("verified_conclusions") or [s["content"] for s in report.get("sections",[])])
        add("Limitations",runtime.limitations+([] if partial else report.get("limitations",[])))
        table = []
        if report.get("comparison") and not report.get("evidence_only"):
            from app.orchestration.documents import report_sections
            sections, table = report_sections(runtime, report["comparison"])
            if partial:
                sections.insert(0, "Review pending\nThe mission has unresolved requirements.")
        publish(AgentRole.REPORTER,"generate_pdf_report",title="Evidence report - review pending" if partial else report["report_title"][:160],
                sections=sections,comparison_rows=table,chart_id=chart,result_ids=[r["result_id"] for r in records])
    # Recheck the registered set after all writes, including any embedded chart.
    import fitz
    from PIL import Image
    if len(set(published)) != int(request.pdf_report) + int(request.comparison_chart):
        raise ValueError("Incomplete publication")
    for key in published:
        artifact = executor.workspace.verify_artifact(mid, key)
        path = executor.workspace.resolve(mid, key)
        if key == chart:
            if artifact.media_type != "image/png":
                raise ValueError("Wrong chart type")
            with Image.open(path) as image:
                if image.format != "PNG":
                    raise ValueError("Unreadable chart")
                image.load()
        else:
            if artifact.media_type != "application/pdf":
                raise ValueError("Wrong report type")
            with fitz.open(path) as doc:
                text = " ".join(" ".join(page.get_text() for page in doc).split())
                if any(s.split("\n",1)[0] not in text for s in sections if s.startswith(("Objective", "Evidence\n", "Grouped results", "Sources\n"))):
                    raise ValueError("Missing report sections")
                if not text or "Objective" not in text or (chart and not any(page.get_images() for page in doc)):
                    raise ValueError("Missing report content")
    report["artifact_references"] = published
