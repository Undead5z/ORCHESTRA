from app.agents.base import BaseAgent
from app.agents.prompts.critic import SYSTEM_PROMPT, VERSION
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.verification import CriticInput, CriticOutput


class CriticAgent(BaseAgent[CriticInput, CriticOutput]):
    agent_id = "critic"
    display_name = "Critic Agent"
    role = AgentRole.CRITIC
    description = "Identifies actionable quality and evidence defects."
    capabilities = [AgentCapability.QUALITY_REVIEW]
    permissions = PermissionMetadata(
        declared_permissions=["review_candidate_outputs"],
        implemented_permissions=["review_candidate_outputs"],
        prohibited_actions=["approve_unverified_claims", "execute_corrections"],
    )
    prompt_version = VERSION
    system_prompt = SYSTEM_PROMPT
    input_model = CriticInput
    output_model = CriticOutput
    model_setting_name = "critic_model"
    max_tokens_setting_name = "critic_max_output_tokens"


    def response_contract(self, payload):
        from app.schemas.verification import AnalysisCriticOutput
        return AnalysisCriticOutput if payload.checked_analysis else self.output_model

    def build_user_message(self, payload):
        message = super().build_user_message(payload)
        if not payload.checked_analysis:
            return message
        return message.replace("Analyze this validated agent input.",
            "Review this structured analysis. Return a summary and observations with a subject. "
            "Statistics, groups, ranking and references have independent application checks. "
            "Label concerns about these under their exact subject. Reserve unsupported_claim and "
            "unverified_requirement for substantive qualitative claims or requirements outside these checks. "
            "Use an empty observations list when there are no concerns.")
