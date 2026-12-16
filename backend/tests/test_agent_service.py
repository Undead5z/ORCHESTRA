from app.agents.registry import create_builtin_registry
from app.core.config import Settings
from app.services.agent_service import AgentService
from conftest import FakeStructuredLLM


def test_agent_service_invokes_only_selected_agent() -> None:
    fake = FakeStructuredLLM({
        "interpreted_objective": "x", "objective_summary": "x", "planned_tasks": [],
    })
    service = AgentService(create_builtin_registry(Settings(llm_model="test/model"), fake))
    result = service.invoke("manager", {"user_objective": "plan"})
    assert result.output is not None
    assert len(fake.calls) == 1
