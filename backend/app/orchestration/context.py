"""Role-scoped context construction; no unbounded transcript forwarding."""
from __future__ import annotations
from app.schemas.evidence import EvidenceReference
from app.schemas.tasks import ExecutionInput, ManagerInput, TaskDefinition, ToolDefinition

class MissionContextBuilder:
    def manager_input(self, runtime) -> ManagerInput:
        source_ids = [item.source_id for item in runtime.definition.input.source_excerpts]
        source_ids.extend(item.source_id for item in runtime.definition.input.dataset_metadata)
        return ManagerInput(user_objective=runtime.definition.input.objective, available_input_files=source_ids, available_agent_roles=self.worker_roles(runtime), available_capabilities=runtime.definition.configuration.available_capabilities, constraints=runtime.definition.input.constraints + ["Phase 3 has no executable tools. Only plan supplied-evidence analysis or tool proposals."], requested_output_formats=runtime.definition.input.requested_deliverables)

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
        return ResearchInput(assigned_task=task.description, mission_objective=runtime.definition.input.objective, document_excerpts=runtime.definition.input.source_excerpts, dataset_metadata=runtime.definition.input.dataset_metadata, available_source_ids=source_ids, existing_evidence=runtime.definition.input.evidence, constraints=runtime.definition.input.constraints, available_capabilities=runtime.definition.configuration.available_capabilities)

    def execution_input(self, runtime, task: TaskDefinition):
        declared_tools = [
            ToolDefinition(tool_id="calculate_revenue_by_product", description="Future Phase 4 calculation tool", allowed_capabilities=["data_analysis"], requires_approval=True),
            ToolDefinition(tool_id="generate_chart", description="Future Phase 4 chart tool", allowed_capabilities=["chart_generation"], requires_approval=True),
            ToolDefinition(tool_id="generate_pdf_report", description="Future Phase 4 report tool", allowed_capabilities=["pdf_generation"], requires_approval=True),
        ]
        return ExecutionInput(assigned_task=task, mission_objective=runtime.definition.input.objective, available_tools=declared_tools, input_references=list(runtime.outputs), prior_research_findings=runtime.research_findings, existing_tool_results=runtime.definition.input.trusted_tool_results, constraints=runtime.definition.input.constraints + ["These are future Phase 4 declarations only. Do not execute tools; report proposals or unavailable prerequisites only."])
