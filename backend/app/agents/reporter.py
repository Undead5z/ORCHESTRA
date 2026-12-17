from app.agents.base import BaseAgent
from app.agents.prompts.reporter import SYSTEM_PROMPT, VERSION
from app.core.exceptions import AgentExecutionException
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.verification import ReportingInput, ReportingOutput, VerificationVerdict


class ReportingAgent(BaseAgent[ReportingInput, ReportingOutput]):
    agent_id = "reporter"
    display_name = "Reporting Agent"
    role = AgentRole.REPORTER
    description = "Composes structured content while preserving verification limits."
    capabilities = [AgentCapability.STRUCTURED_REPORTING]
    permissions = PermissionMetadata(
        declared_permissions=["compose_structured_report"],
        implemented_permissions=["compose_structured_report"],
        prohibited_actions=["generate_files", "invent_artifacts", "conceal_limitations"],
    )
    prompt_version = VERSION
    system_prompt = SYSTEM_PROMPT
    input_model = ReportingInput
    output_model = ReportingOutput
    model_setting_name = "reporting_model"
    max_tokens_setting_name = "reporting_max_output_tokens"

    def validate_output(self, output: ReportingOutput, payload: ReportingInput) -> None:
        if payload.checked_analysis:
            # Numerical publication takes its title, references and findings
            # exclusively from the application. No model links are published.
            output.artifact_references = []
            output.evidence_references = []
            output.sections = []
            return
        sources = set(payload.source_references)
        artifacts = set(payload.artifact_references)
        referenced = set(output.evidence_references)
        for section in output.sections:
            referenced.update(section.evidence_references)
        if any(reference not in sources for reference in referenced):
            raise AgentExecutionException("invalid_report", "Report references an unknown source.")
        if any(reference not in artifacts for reference in output.artifact_references):
            raise AgentExecutionException("invalid_report", "Report references an unavailable artifact.")
        if payload.verification_results.verdict != VerificationVerdict.PASSED:
            if not (output.unverified_findings or output.limitations):
                raise AgentExecutionException("invalid_report", "Report must preserve verification limitations.")
