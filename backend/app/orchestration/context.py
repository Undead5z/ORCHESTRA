"""Role-scoped context construction; no unbounded transcript forwarding."""
from __future__ import annotations
import re
from app.tools.compatibility import compatible, document_comparison, READERS
from app.schemas.tasks import ExecutionInput, ManagerInput, TaskDefinition, ToolDefinition, ToolExecutionResult

class MissionContextBuilder:
    def __init__(self, tool_registry=None): self.tool_registry=tool_registry
    def manager_input(self, runtime) -> ManagerInput:
        source_ids = [item.source_id for item in runtime.definition.input.source_excerpts]
        source_ids.extend(item.source_id for item in runtime.definition.input.dataset_metadata)
        capabilities=list(runtime.definition.configuration.available_capabilities)
        mapping = {role.value: [s.tool_id for s in self.tool_registry.for_role(role)]
                   for role in self.worker_roles(runtime)} if self.tool_registry else {}
        formats = {item["media_type"] for item in runtime.inputs.values()}
        objective = runtime.definition.input.objective.lower()
        from app.orchestration.requirements import grouped_analysis
        analysis = grouped_analysis(runtime)
        from app.orchestration.csv_steps import csv_steps
        steps = csv_steps(runtime)
        if steps and "executor" in mapping:
            mapping = {"executor": [name for name in mapping["executor"] if name in dict(steps)]}
        if analysis and "executor" in mapping:
            mapping = {"executor": [name for name in mapping["executor"] if name in analysis]}
        if formats == {".pdf"}:
            # File readers and dataset processors require compatible source formats.
            readers = {"read_pdf", "inspect_file", "list_input_files"}
            if len(runtime.inputs) == 1 and "pdf" in objective and not any(
                    word in objective for word in ("metadata", "page count", "inspect", "list files", "size")):
                readers = {"read_pdf"}
                # A citation-only summary requires the page-aware research contract.
                if ("read_pdf" in mapping.get("researcher", [])
                        and re.search(r"\b(?:summar\w*|findings|citations?|page references?)\b", objective)
                        and not re.search(r"\b(?:calculat\w*|comput\w*|total\w*|sum|average|rank\w*|arithmetic|convert\w*|export\w*)\b", objective)):
                    mapping = {"researcher": ["read_pdf"]}
            for role, tools in mapping.items():
                mapping[role] = [name for name in tools if name in readers or
                                 "file_id" not in self.tool_registry.get(name).input_model.model_fields
                                 and name != "list_input_files"]
        if document_comparison(runtime):
            readers = {READERS[fmt] for fmt in formats}
            mapping = {"researcher": sorted(readers.intersection(mapping.get("researcher", [])))}
        elif formats:
            mapping = {role: [tool for tool in tools if any(compatible(tool, fmt) for fmt in formats)]
                       for role, tools in mapping.items()}
        for tool in sorted({name for tools in mapping.values() for name in tools}):
            capabilities.extend([tool, "tool:"+tool])
        source_ids.extend(runtime.input_file_ids)
        return ManagerInput(task_limit=1 if steps or runtime.definition.input.pdf_report and len(runtime.inputs)==1 else runtime.definition.configuration.budget.max_tasks, files=list(runtime.inputs.values()), worker_tools=mapping, user_objective=runtime.definition.input.objective, available_input_files=source_ids, available_agent_roles=self.worker_roles(runtime), available_capabilities=capabilities, constraints=runtime.definition.input.constraints + (["Plan the grouped analysis only. The application delivers requested charts and reports after review."] if analysis else []) + ["CSV, PDF, TXT and Markdown only. No shell, arbitrary files, browsing or OCR. Use exact worker_tools IDs as required_capabilities. For files prefer one comprehensive task per input (executor for datasets, researcher for documents). Include every needed operation, with column and group_by when known. No governance tasks."], requested_output_formats=runtime.definition.input.requested_deliverables)

    def worker_roles(self, runtime):
        from app.schemas.agents import AgentRole
        roles = []
        if "supplied_evidence_analysis" in runtime.definition.configuration.available_capabilities:
            roles.append(AgentRole.RESEARCHER)
        if "tool_proposal" in runtime.definition.configuration.available_capabilities:
            roles.append(AgentRole.EXECUTOR)
        return roles

    def research_input(self, runtime, task: TaskDefinition):
        from app.schemas.evidence import ResearchInput
        source_ids = [item.source_id for item in runtime.definition.input.source_excerpts]
        source_ids.extend(item.source_id for item in runtime.definition.input.dataset_metadata)
        source_ids.extend(runtime.input_file_ids)
        return ResearchInput(assigned_task=task.description, mission_objective=runtime.definition.input.objective, document_excerpts=runtime.definition.input.source_excerpts, dataset_metadata=runtime.definition.input.dataset_metadata, available_source_ids=source_ids, existing_evidence=runtime.definition.input.evidence, constraints=runtime.definition.input.constraints, available_capabilities=runtime.definition.configuration.available_capabilities)

    def tools(self, role):
        return [ToolDefinition(tool_id=s.tool_id, description=s.description,
                allowed_capabilities=[s.permission.value], arguments_schema=s.input_schema)
                for s in self.tool_registry.for_role(role)]

    @staticmethod
    def validated_research(runtime):
        from app.schemas.verification import ResearchSummary
        return [ResearchSummary(task_id=t.task_id, requirement=t.definition.expected_output,
                                status=t.status.value, findings=t.output["structured_summary"]["findings"],
                                rendered_summary=t.output["interpretation"], limitations=runtime.limitations)
                for t in runtime.tasks.values() if t.status == "completed" and t.output
                and t.output.get("structured_summary")]

    def results(self, runtime, tasks=None):
        items = list(runtime.definition.input.trusted_tool_results)
        for result in runtime.tool_results:
            meta = result["metadata"]
            task = runtime.tasks[meta["task_id"]]
            if tasks is not None and task.task_id not in tasks:
                continue
            success = meta["status"] == "succeeded"
            if task.evidence_references and result["result_id"] not in task.evidence_references:
                continue
            summary = str(dict(task=task.task_id, status=task.status.value, arguments=meta["validated_arguments"],
                               artifacts=[a["artifact_id"] for a in result["artifacts"]],
                               error=result["error"], data=result["data"] if success else {}))
            if success and meta["tool_id"] == "inspect_csv" and (task.output or {}).get("numeric_findings"):
                # Discovery samples are not aggregate evidence. Only expose the
                # requested dimensions and source size to downstream reviewers.
                from app.orchestration.requirements import grouped_analysis
                group = grouped_analysis(runtime, require_delivery=False)["group_data"]
                summary = str(dict(rows=result["data"]["rows"], measure=group["column"],
                                   grouping=group["group_by"], operation=group["operation"]))
            if success and meta["tool_id"]=="group_data" and result["data"]["rows"]:
                column=meta["validated_arguments"]["column"]
                top=max(result["data"]["rows"],key=lambda row:row[column])
                summary=f"Highest numeric {column} for {result['data']['operation']}: {top}. "+summary
            if success and meta["tool_id"] == "read_pdf":
                pages = " ".join(f"Page {page['page']}: {page['text'].strip()}"
                                 for page in result["data"]["pages"])
                summary = f"{result['data']['source_id']} {pages}"
            if len(summary)>1800:
                summary = summary[:1800]+" [partial evidence]"
            items.append(ToolExecutionResult(tool_id=meta["tool_id"], status=meta["status"],
                         output_reference=result["result_id"], trusted=success, summary=summary))
        return items

    def execution_input(self, runtime, task: TaskDefinition):
        from app.schemas.agents import AgentRole
        from app.tools.compatibility import compatible
        scopes = [*task.dependencies, task.task_id]
        # Dispatcher-owned task observations are the only same-task evidence
        # forwarded to the next decision; cross-task records remain excluded.
        observed = set(getattr(runtime, "task_observations", {}).get(task.task_id, []))
        dependency_refs = {ref for dependency in task.dependencies
                           for ref in runtime.tasks[dependency].evidence_references}
        trusted = [item for item in self.results(runtime, scopes)
                   if item.trusted and item.output_reference in observed | dependency_refs]
        declared_tools = self.tools(AgentRole.EXECUTOR) if self.tool_registry else []
        formats = {item["media_type"] for item in runtime.inputs.values()}
        if formats:
            declared_tools = [tool for tool in declared_tools
                              if any(compatible(tool.tool_id, fmt) for fmt in formats)]
        return ExecutionInput(assigned_task=task, mission_objective=runtime.definition.input.objective, available_tools=declared_tools, input_references=runtime.input_file_ids, prior_research_findings=runtime.research_findings, existing_tool_results=trusted, constraints=runtime.definition.input.constraints + ["Propose only listed compatible tools and opaque registered input identifiers. Reuse successful observations; never repeat a completed operation."])
