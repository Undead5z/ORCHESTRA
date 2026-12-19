from app.agents.base import BaseAgent
from app.agents.prompts.verifier import SYSTEM_PROMPT, VERSION
from app.core.exceptions import AgentExecutionException
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.verification import scoped_review, CheckStatus, VerificationInput, VerificationOutput, VerificationVerdict


class VerificationAgent(BaseAgent[VerificationInput, VerificationOutput]):
    agent_id = "verifier"
    display_name = "Verification Agent"
    role = AgentRole.VERIFIER
    description = "Validates claims against supplied, independently checkable evidence."
    capabilities = [AgentCapability.DETERMINISTIC_VERIFICATION]
    permissions = PermissionMetadata(
        declared_permissions=["assess_supplied_checks"],
        implemented_permissions=["assess_supplied_checks"],
        prohibited_actions=["perform_external_validation", "approve_missing_evidence"],
    )
    prompt_version = VERSION
    system_prompt = SYSTEM_PROMPT
    input_model = VerificationInput
    output_model = VerificationOutput
    model_setting_name = "verification_model"
    max_tokens_setting_name = "verification_max_output_tokens"

    def validate_output(self, output: VerificationOutput, payload: VerificationInput) -> None:
        if scoped_review(payload) and getattr(output, "observations", None) is not None:
            # Keep application checks out of model control.
            output.checks = [check.model_copy(deep=True) for check in payload.deterministic_checks]
            return
        returned = {check.check_id: check for check in output.checks}
        for deterministic in payload.deterministic_checks:
            observed = returned.get(deterministic.check_id)
            if observed is None or observed.status != deterministic.status:
                raise AgentExecutionException("invalid_verification", "Trusted deterministic check results must be preserved.")
            if deterministic.mandatory and deterministic.status in {CheckStatus.FAILED, CheckStatus.UNVERIFIED}:
                if output.verdict == VerificationVerdict.PASSED:
                    raise AgentExecutionException("invalid_verification", "Mandatory failed or unverified checks prevent a passed verdict.")


    def response_contract(self, payload):
        from app.schemas.verification import AnalysisVerificationOutput, review_contract
        if scoped_review(payload):
            return review_contract(AnalysisVerificationOutput, payload)
        return self.output_model

    def build_user_message(self, payload):
        from app.schemas.verification import REVIEW_INSTRUCTIONS
        message = super().build_user_message(payload)
        if scoped_review(payload):
            return message.replace("Analyze this validated agent input.", REVIEW_INSTRUCTIONS)
        return message
