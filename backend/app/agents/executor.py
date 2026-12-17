import json
from app.agents.base import BaseAgent
from app.agents.worker import decision_contract, tool_context
from app.agents.prompts.executor import SYSTEM_PROMPT, VERSION
from app.core.exceptions import AgentExecutionException
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.tasks import ExecutionInput, ExecutionOutput, ExecutionProposalStatus, WorkerDecision, TrustedToolObservation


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

    def decide_with_metadata(self, payload: ExecutionInput, *, observations: list[TrustedToolObservation] | tuple = ()):
        config=self.configuration
        available = [t for t in payload.available_tools
                     if not payload.outstanding_tools or t.tool_id in payload.outstanding_tools]
        context={"objective":payload.mission_objective,"constraints":payload.constraints,"task":payload.assigned_task.model_dump(mode="json"),"inputs":payload.input_references,"tools":tool_context(available),"observations":[item.model_dump(mode="json") for item in observations],"constraint":"Use only listed tools and opaque references; never claim execution results."}
        local = self.settings.llm_provider == "ollama"
        if local:
            context["observations"] = [o.model_dump(mode="json",exclude_none=True,exclude_defaults=True,
                exclude={"invocation_id"}) for o in observations]
            context["successful_tools"] = [o.tool_id for o in observations if o.status == "succeeded"]
            context["instruction"] = ("Use request_tools for missing operations only. Batch independent calls. "
                "For grouping, group_by is a list of keys, column is the measure. Rank grouped rows directly. "
                "When finished use complete_task with numerical outcome, all successful result IDs in evidence_references and no tool_calls.")
        if payload.operations_covered:
            context["instruction"] = ("All required operations have evidence. No more calls are available. "
                "Provide complete_task with numeric totals, each group value and requested ranking in outcome and every required result_id, or blocked with a reason.")
            context["tools"] = {}
        structured=self.llm.complete_structured(system_message=self.system_prompt+" Request tools until all operations are covered. Copy exact file_id into arguments. Then complete_task with outcome containing actual findings and evidence_references containing every relevant result_id. Never repeat successful requests.",user_message="Choose one worker decision only. "+(json.dumps(context) if local else str(context)),response_model=decision_contract(available,payload.input_references,observations,local,payload.operations_covered, pending=bool(payload.outstanding_tools)),model=config.model,max_output_tokens=config.max_output_tokens,correction_attempts=config.structured_output_retries)
        self._validate_decision(structured.value,payload)
        return structured

    def decide(self, payload: ExecutionInput, *, observations: list[TrustedToolObservation] | tuple = ()) -> WorkerDecision:
        return self.decide_with_metadata(payload,observations=observations).value

    @staticmethod
    def _validate_decision(decision: WorkerDecision, payload: ExecutionInput) -> None:
        permitted={item.tool_id for item in payload.available_tools}
        if any(call.tool_id not in permitted for call in decision.tool_calls): raise AgentExecutionException("invalid_tool_proposal","Worker decision proposes unavailable tool.")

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
