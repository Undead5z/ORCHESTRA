from app.agents.base import BaseAgent
from app.agents.prompts.researcher import SYSTEM_PROMPT, VERSION
from app.core.exceptions import AgentExecutionException
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.evidence import ResearchInput, ResearchOutput


class ResearchAgent(BaseAgent[ResearchInput, ResearchOutput]):
    agent_id = "researcher"
    display_name = "Research Agent"
    role = AgentRole.RESEARCHER
    description = "Analyzes supplied evidence without external browsing or file access."
    capabilities = [AgentCapability.SUPPLIED_EVIDENCE_ANALYSIS]
    permissions = PermissionMetadata(
        declared_permissions=["analyze_supplied_evidence", "propose_research"],
        implemented_permissions=["analyze_supplied_evidence"],
        prohibited_actions=["web_search", "open_files", "fabricate_citations"],
    )
    prompt_version = VERSION
    system_prompt = SYSTEM_PROMPT
    input_model = ResearchInput
    output_model = ResearchOutput
    model_setting_name = "research_model"
    max_tokens_setting_name = "research_max_output_tokens"

    def validate_output(self, output: ResearchOutput, payload: ResearchInput) -> None:
        supplied = set(payload.available_source_ids)
        supplied.update(item.source_id for item in payload.document_excerpts)
        supplied.update(item.source_id for item in payload.dataset_metadata)
        supplied.update(item.source_id for item in payload.existing_evidence)
        for reference in output.evidence_references:
            if reference.source_id not in supplied:
                raise AgentExecutionException("invalid_evidence", "Research output references an unknown source.")
        for finding in output.key_findings:
            if any(source_id not in supplied for source_id in finding.evidence_source_ids):
                raise AgentExecutionException("invalid_evidence", "Research finding cites an unknown source.")
            if not finding.inference and not finding.evidence_source_ids:
                raise AgentExecutionException("invalid_evidence", "Evidence-supported findings require supplied source IDs.")
