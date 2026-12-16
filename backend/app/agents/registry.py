"""Registry for the six built-in Phase 2 agents."""

from app.agents.base import BaseAgent
from app.agents.critic import CriticAgent
from app.agents.executor import ExecutionAgent
from app.agents.manager import ManagerAgent
from app.agents.reporter import ReportingAgent
from app.agents.researcher import ResearchAgent
from app.agents.verifier import VerificationAgent
from app.core.config import Settings
from app.schemas.agents import AgentDefinition, AgentRole


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        if agent.agent_id in self._agents:
            raise ValueError(f"Agent '{agent.agent_id}' is already registered.")
        if any(item.role == agent.role for item in self._agents.values()):
            raise ValueError(f"Agent role '{agent.role.value}' is already registered.")
        self._agents[agent.agent_id] = agent

    def get(self, identifier: str) -> BaseAgent:
        try:
            return self._agents[identifier]
        except KeyError as exc:
            raise KeyError(f"Unknown agent '{identifier}'.") from exc

    def get_by_role(self, role: AgentRole) -> BaseAgent:
        for agent in self._agents.values():
            if agent.role == role:
                return agent
        raise KeyError(f"No agent registered for role '{role.value}'.")

    def list(self) -> list[AgentDefinition]:
        return [
            AgentDefinition(
                identifier=agent.agent_id,
                display_name=agent.display_name,
                role=agent.role,
                description=agent.description,
                capabilities=agent.capabilities,
                permissions=agent.permissions,
                prompt_version=agent.prompt_version,
                configuration=agent.configuration,
            )
            for agent in self._agents.values()
        ]


def create_builtin_registry(settings: Settings | None = None, llm: object | None = None) -> AgentRegistry:
    registry = AgentRegistry()
    for agent_class in (ManagerAgent, ResearchAgent, ExecutionAgent, CriticAgent, VerificationAgent, ReportingAgent):
        registry.register(agent_class(settings=settings, llm=llm))
    return registry
