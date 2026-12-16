from app.agents.base import BaseAgent
from app.agents.prompts.verifier import SYSTEM_PROMPT, VERSION
from app.core.exceptions import AgentExecutionException
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.verification import CheckStatus, VerificationInput, VerificationOutput, VerificationVerdict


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
        returned = {check.check_id: check for check in output.checks}
        for deterministic in payload.deterministic_checks:
            observed = returned.get(deterministic.check_id)
            if observed is None or observed.status != deterministic.status:
                raise AgentExecutionException("invalid_verification", "Trusted deterministic check results must be preserved.")
            if deterministic.mandatory and deterministic.status in {CheckStatus.FAILED, CheckStatus.UNVERIFIED}:
                if output.verdict == VerificationVerdict.PASSED:
                    raise AgentExecutionException("invalid_verification", "Mandatory failed or unverified checks prevent a passed verdict.")
