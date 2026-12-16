from app.agents.base import BaseAgent
from app.agents.prompts.executor import SYSTEM_PROMPT, VERSION
from app.core.exceptions import AgentExecutionException
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.tasks import ExecutionInput, ExecutionOutput, ExecutionProposalStatus


class ExecutionAgent(BaseAgent[ExecutionInput, ExecutionOutput]):
    agent_id = "executor"
    display_name = "Execution Agent"
    role = AgentRole.EXECUTOR
    description = "Plans approved tool calls; it does not execute tools in Phase 2."
    capabilities = [AgentCapability.TOOL_PROPOSAL]
    permissions = PermissionMetadata(
        declared_permissions=["propose_tool_calls"],
        implemented_permissions=["propose_tool_calls"],
        prohibited_actions=["execute_tools", "shell_execution", "code_execution"],
    )
    prompt_version = VERSION
    system_prompt = SYSTEM_PROMPT
    input_model = ExecutionInput
    output_model = ExecutionOutput
    model_setting_name = "execution_model"
    max_tokens_setting_name = "execution_max_output_tokens"

    def validate_output(self, output: ExecutionOutput, payload: ExecutionInput) -> None:
        tools = {tool.tool_id: tool for tool in payload.available_tools}
        for call in output.proposed_tool_calls:
            tool = tools.get(call.tool_id)
            if tool is None:
                raise AgentExecutionException("invalid_tool_proposal", "Proposed tool is not available.")
            if call.required_permission not in tool.allowed_capabilities:
                raise AgentExecutionException("unauthorized_tool_proposal", "Proposed tool permission is not declared.")
            if call.requires_approval != tool.requires_approval:
                raise AgentExecutionException("invalid_tool_proposal", "Tool approval requirement does not match its definition.")
        if output.status == ExecutionProposalStatus.OBSERVED_RESULTS and not payload.existing_tool_results:
            raise AgentExecutionException("invalid_execution_claim", "Observed results require supplied tool results.")
