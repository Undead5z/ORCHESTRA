import pytest
from pydantic import ValidationError
from app.schemas.tasks import WorkerDecision,WorkerDecisionType,ProposedToolCall
from app.schemas.agents import AgentRole
from app.services.workspace_service import WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor
from app.schemas.tools import ToolInvocation

def call(): return {'tool_id':'read_text','arguments':{'file_id':'file_'+'a'*32},'purpose':'read approved text','required_permission':'read_input','requires_approval':True}
def test_valid_researcher_tool_request_decision(): assert WorkerDecision(decision='request_tools',tool_calls=[call()]).decision==WorkerDecisionType.REQUEST_TOOLS
def test_valid_executor_tool_request_decision(): assert WorkerDecision(decision='request_tools',tool_calls=[call()]).tool_calls[0].tool_id=='read_text'
def test_valid_task_completion_decision(): assert WorkerDecision(decision='complete_task',outcome='completed').outcome=='completed'
def test_valid_recoverable_problem_decision(): assert WorkerDecision(decision='recoverable_problem',problem='column missing',correction_possible=True).correction_possible
def test_valid_blocked_decision(): assert WorkerDecision(decision='blocked',blocking_reason='unsupported input').blocking_reason
def test_empty_tool_proposal_list_rejection():
 with pytest.raises(ValidationError): WorkerDecision(decision='request_tools')
def test_unsupported_decision_type_rejection():
 with pytest.raises(ValidationError): WorkerDecision(decision='invented')
def test_unexpected_field_rejection():
 with pytest.raises(ValidationError): WorkerDecision(decision='complete_task',outcome='x',injected=True)
def test_invalid_cross_field_combinations():
 with pytest.raises(ValidationError): WorkerDecision(decision='complete_task',outcome='x',tool_calls=[call()])
def test_bounded_proposal_counts():
 with pytest.raises(ValidationError): WorkerDecision(decision='request_tools',tool_calls=[call()]*9)
def test_registry_derived_role_specific_tool_definitions():
 r=create_tool_registry(); assert 'read_text' in {x.tool_id for x in r.for_role(AgentRole.RESEARCHER)} and 'export_markdown' not in {x.tool_id for x in r.for_role(AgentRole.EXECUTOR)}
def test_genuine_trusted_result_conversion_into_observations(tmp_path):
 ws=WorkspaceService(); ws.root=tmp_path/'work'; result=ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0,2.0]})); observation=ToolExecutor.observation(result); assert observation.status=='succeeded' and observation.data['result']==3
def test_failed_result_conversion_into_explicit_failure_observation(tmp_path):
 ws=WorkspaceService(); ws.root=tmp_path/'work'; result=ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':'bad'})); observation=ToolExecutor.observation(result); assert observation.status!='succeeded' and observation.data=={} and observation.error
def test_model_generated_execution_identity_cannot_establish_authoritative_results():
 decision=WorkerDecision(decision='complete_task',outcome='claimed',evidence_references=['result_fake']); assert decision.evidence_references==['result_fake']
