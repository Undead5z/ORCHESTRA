from app.agents.base import BaseAgent
from app.tools.compatibility import compatible
from app.agents.prompts.manager import SYSTEM_PROMPT, VERSION
from app.core.exceptions import AgentExecutionException
from app.schemas.agents import AgentCapability, AgentRole, PermissionMetadata
from app.schemas.tasks import ManagerInput, ManagerOutput


class ManagerAgent(BaseAgent[ManagerInput, ManagerOutput]):
    agent_id = "manager"
    display_name = "Manager Agent"
    role = AgentRole.MANAGER
    description = "Creates validated future task plans without executing them."
    capabilities = [AgentCapability.PLANNING]
    permissions = PermissionMetadata(
        declared_permissions=["plan_tasks", "assign_roles"],
        implemented_permissions=["plan_tasks"],
        prohibited_actions=["delegate", "execute_tools", "schedule_work"],
    )
    prompt_version = VERSION
    system_prompt = SYSTEM_PROMPT
    input_model = ManagerInput
    output_model = ManagerOutput
    model_setting_name = "manager_model"
    max_tokens_setting_name = "manager_max_output_tokens"

    def response_contract(self, payload):
        if self.settings.llm_provider != "ollama" or not payload.files:
            return ManagerOutput

        class FilePlan(ManagerOutput):
            @classmethod
            def model_json_schema(cls, **kwargs):
                schema = super().model_json_schema(**kwargs)
                schema["properties"]["planned_tasks"]["maxItems"] = payload.task_limit
                task = schema["$defs"]["TaskDefinition"]
                tools = sorted({name for ids in payload.worker_tools.values() for name in ids})
                task["properties"]["required_capabilities"]["items"]["enum"] = tools
                # Defer argument discovery to workers when planning from file metadata.
                task["properties"].pop("operations")
                task["additionalProperties"] = False
                schema["$defs"]["AgentRole"]["enum"] = list(payload.worker_tools)
                return schema

        return FilePlan

    def validate_output(self, output: ManagerOutput, payload: ManagerInput) -> None:
        tasks = output.planned_tasks
        if len(tasks) > self.settings.max_plan_tasks:
            raise AgentExecutionException("invalid_plan", "Plan exceeds the configured task limit.")
        ids = [task.task_id for task in tasks]
        if len(ids) != len(set(ids)):
            raise AgentExecutionException("invalid_plan", "Plan contains duplicate task identifiers.")
        known_ids = set(ids)
        allowed_roles = set(payload.available_agent_roles)
        allowed_capabilities = set(payload.available_capabilities)
        for task in tasks:
            if task.assigned_agent not in allowed_roles:
                raise AgentExecutionException("invalid_plan", "Plan assigns an unavailable agent role.")
            if task.task_id in task.dependencies:
                raise AgentExecutionException("invalid_plan", "Plan contains a self dependency.")
            if any(dependency not in known_ids for dependency in task.dependencies):
                raise AgentExecutionException("invalid_plan", "Plan references a missing dependency.")
            if allowed_capabilities and any(capability not in allowed_capabilities for capability in task.required_capabilities):
                raise AgentExecutionException("invalid_plan", "Plan requests an unavailable capability.")
            if payload.worker_tools:
                permitted = set(payload.worker_tools.get(task.assigned_agent.value, []))
                operations = {op.tool_id for op in task.operations}
                operations.update(cap.removeprefix("tool:") for cap in task.required_capabilities
                                  if cap not in {"supplied_evidence_analysis","tool_proposal"})
                if not operations <= permitted:
                    raise AgentExecutionException("invalid_plan", "Tool unavailable for assigned role.")
                if any("file_id" in op.arguments and op.arguments["file_id"] not in payload.available_input_files
                       for op in task.operations):
                    raise AgentExecutionException("invalid_plan", "Unregistered operation input.")
                for op in task.operations:
                    for source in payload.files:
                        if op.arguments.get("file_id") == source.get("file_id") and not compatible(op.tool_id, source["media_type"]):
                            raise AgentExecutionException("invalid_plan", "Select a tool compatible with the source format.")
        graph = {task.task_id: set(task.dependencies) for task in tasks}
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(task_id: str) -> None:
            if task_id in visiting:
                raise AgentExecutionException("invalid_plan", "Plan contains circular dependencies.")
            if task_id not in visited:
                visiting.add(task_id)
                for dependency in graph[task_id]:
                    visit(dependency)
                visiting.remove(task_id)
                visited.add(task_id)

        for task_id in graph:
            visit(task_id)
