from app.agents.base import BaseAgent
from app.agents.prompts.critic import SYSTEM_PROMPT, VERSION
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.verification import scoped_review, CriticInput, CriticOutput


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
        from app.schemas.verification import AnalysisCriticOutput, review_contract
        if scoped_review(payload):
            return review_contract(AnalysisCriticOutput, payload)
        return self.output_model

    def build_user_message(self, payload):
        from app.schemas.verification import REVIEW_INSTRUCTIONS
        message = super().build_user_message(payload)
        if scoped_review(payload):
            return message.replace("Analyze this validated agent input.", REVIEW_INSTRUCTIONS)
        return message
