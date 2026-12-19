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

    def response_contract(self, payload):
        if not payload.validated_research:
            return super().response_contract(payload)
        from pydantic import model_validator
        from pydantic_core import PydanticCustomError

        # Validate semantic constraints inside the existing metered retry loop.
        class CitedReport(ReportingOutput):
            @classmethod
            def model_json_schema(cls, **kwargs):
                schema = super().model_json_schema(**kwargs)
                for target in (schema, schema["$defs"]["ReportSection"]):
                    refs = target["properties"]["evidence_references"]
                    if payload.source_references:
                        refs["items"]["enum"] = list(dict.fromkeys(payload.source_references))
                    else:
                        refs["maxItems"] = 0
                artifacts = schema["properties"]["artifact_references"]
                if payload.artifact_references:
                    artifacts["items"]["enum"] = payload.artifact_references
                else:
                    artifacts["maxItems"] = 0
                return schema

            @model_validator(mode="after")
            def enforce_sources(report):
                verification = payload.verification_results
                if (verification.verdict != VerificationVerdict.PASSED
                        and not any(s.strip() for s in report.limitations + report.unverified_findings)):
                    # The verifier owns these restrictions even if the model omits them.
                    report.completion_status = "partial"
                    report.verified_conclusions = []
                    report.unverified_findings = [
                        f"Verification {verification.verdict.value}: {verification.verification_summary}",
                        *verification.unverified_claims, *verification.failed_checks,
                        *verification.required_additional_verification,
                    ]
                try:
                    self.validate_output(report, payload)
                except AgentExecutionException as exc:
                    raise PydanticCustomError("report_contract", exc.message) from None
                report.evidence_references = list(dict.fromkeys([
                    *report.evidence_references,
                    *(ref for summary in payload.validated_research for finding in summary.findings
                      for ref in (finding.source_id, finding.result_id)),
                ]))
                return report

        return CitedReport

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
