"""Application-level, non-orchestrating entry point for individual agents."""

from typing import Any

from app.agents.registry import AgentRegistry, create_builtin_registry
from app.schemas.agents import AgentExecutionContext, AgentExecutionResult


class AgentService:
    def __init__(self, registry: AgentRegistry | None = None) -> None:
        self.registry = registry or create_builtin_registry()

    def invoke(
        self,
        agent_id: str,
        payload: dict[str, Any],
        context: AgentExecutionContext | None = None,
    ) -> AgentExecutionResult:
        """Invoke exactly one requested agent; this never delegates or schedules work."""
        return self.registry.get(agent_id).run(payload, context)
