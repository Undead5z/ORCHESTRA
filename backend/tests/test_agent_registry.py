import pytest

from app.agents.manager import ManagerAgent
from app.agents.registry import AgentRegistry, create_builtin_registry
from app.core.config import Settings
from app.schemas.agents import AgentRole


def test_registry_registers_six_agents_and_exposes_configuration() -> None:
    registry = create_builtin_registry(Settings(llm_model="default/model", manager_model="override/model"))
    definitions = registry.list()
    assert len(definitions) == 6
    assert registry.get_by_role(AgentRole.MANAGER).configuration.model == "override/model"
    assert registry.get("reporter").role == AgentRole.REPORTER


def test_registry_rejects_duplicates_and_unknown_agents() -> None:
    registry = AgentRegistry()
    registry.register(ManagerAgent(settings=Settings(llm_model="test/model")))
    with pytest.raises(ValueError):
        registry.register(ManagerAgent(settings=Settings(llm_model="test/model")))
    with pytest.raises(KeyError):
        registry.get("unknown")
