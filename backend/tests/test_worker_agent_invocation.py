from types import SimpleNamespace
import pytest
from app.agents.researcher import ResearchAgent
from app.agents.executor import ExecutionAgent
from app.core.config import Settings
from app.schemas.evidence import ResearchInput
from app.schemas.tasks import ExecutionInput,TaskDefinition,ToolDefinition,WorkerDecision,TrustedToolObservation

class FakeLLM:
 def __init__(self,value): self.value=value; self.calls=[]
 def complete_structured(self,**kwargs): self.calls.append(kwargs); return SimpleNamespace(value=self.value)
def research_payload(): return ResearchInput(assigned_task='read',mission_objective='x',available_source_ids=['file_'+'a'*32])
def executor_payload(): return ExecutionInput(assigned_task=TaskDefinition(task_id='t',assigned_agent='executor',description='x',expected_output='x'),mission_objective='x',available_tools=[ToolDefinition(tool_id='calculate',description='x',allowed_capabilities=['calculate'])])
def call(tool='read_text'): return {'tool_id':tool,'arguments':{'file_id':'file_'+'a'*32},'purpose':'read','required_permission':'read_input'}
def test_researcher_requests_worker_decision_schema():
 llm=FakeLLM(WorkerDecision(decision='complete_task',outcome='done')); assert ResearchAgent(settings=Settings(llm_model='x'),llm=llm).decide(research_payload(),available_tools=[]).outcome=='done' and llm.calls[0]['response_model'] is WorkerDecision
def test_executor_requests_worker_decision_schema():
 llm=FakeLLM(WorkerDecision(decision='complete_task',outcome='done')); assert ExecutionAgent(settings=Settings(llm_model='x'),llm=llm).decide(executor_payload()).outcome=='done' and llm.calls[0]['response_model'] is WorkerDecision
def test_researcher_returns_valid_tool_request():
 llm=FakeLLM(WorkerDecision(decision='request_tools',tool_calls=[call()])); assert ResearchAgent(settings=Settings(llm_model='x'),llm=llm).decide(research_payload(),available_tools=[ToolDefinition(tool_id='read_text',description='x',allowed_capabilities=['read_input'])]).tool_calls
def test_executor_returns_valid_tool_request():
 llm=FakeLLM(WorkerDecision(decision='request_tools',tool_calls=[{**call('calculate'),'arguments':{'operation':'add','values':[1.0]}}])); assert ExecutionAgent(settings=Settings(llm_model='x'),llm=llm).decide(executor_payload()).tool_calls
def test_worker_can_return_completion_decision(): assert ExecutionAgent(settings=Settings(llm_model='x'),llm=FakeLLM(WorkerDecision(decision='complete_task',outcome='x'))).decide(executor_payload()).decision.value=='complete_task'
def test_worker_can_return_blocked_decision(): assert ResearchAgent(settings=Settings(llm_model='x'),llm=FakeLLM(WorkerDecision(decision='blocked',blocking_reason='x'))).decide(research_payload(),available_tools=[]).blocking_reason=='x'
def test_worker_receives_previous_trusted_observation():
 llm=FakeLLM(WorkerDecision(decision='complete_task',outcome='x')); obs=TrustedToolObservation(invocation_id='i',result_id='r',tool_id='calculate',status='succeeded',data={'result':3}); ExecutionAgent(settings=Settings(llm_model='x'),llm=llm).decide(executor_payload(),observations=[obs]); assert 'calculate' in llm.calls[0]['user_message']
def test_worker_receives_only_role_permitted_tools():
 llm=FakeLLM(WorkerDecision(decision='complete_task',outcome='x')); ResearchAgent(settings=Settings(llm_model='x'),llm=llm).decide(research_payload(),available_tools=[ToolDefinition(tool_id='read_text',description='x',allowed_capabilities=['read_input'])]); assert 'read_text' in llm.calls[0]['user_message']
def test_invalid_model_decision_is_rejected():
 llm=FakeLLM(WorkerDecision(decision='request_tools',tool_calls=[call('shell')]));
 with pytest.raises(Exception): ResearchAgent(settings=Settings(llm_model='x'),llm=llm).decide(research_payload(),available_tools=[])
def test_existing_agent_invocation_remains_compatible(): assert ExecutionAgent(settings=Settings(llm_model='x')).input_model is ExecutionInput
