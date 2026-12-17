import threading
from app.core.config import Settings
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolInvocation, ToolExecutionStatus
from app.services.workspace_service import WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor

def _setup(tmp_path, **limits):
    ws=WorkspaceService(Settings(**limits)); ws.root=tmp_path/'work'; registry=create_tool_registry(); return ws,registry

def test_concurrent_mission_budget_cannot_be_exceeded(tmp_path):
    ws,r=_setup(tmp_path,max_mission_tool_calls=1,max_task_tool_calls=2); started=threading.Event(); release=threading.Event(); count=[]
    def handler(*_): count.append(1); started.set(); release.wait(2); return {'operation':'add','values':[1.0],'result':1.0},[]
    object.__setattr__(r.get('calculate'),'handler',handler); e1=ToolExecutor(r,ws); e2=ToolExecutor(r,ws); out=[]
    t=threading.Thread(target=lambda:out.append(e1.execute(ToolInvocation(mission_id='m',task_id='a',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})))); t.start(); assert started.wait(1)
    out.append(e2.execute(ToolInvocation(mission_id='m',task_id='b',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]}))); release.set(); t.join()
    assert len(count)==1 and any(x.error and x.error.code=='mission_tool_budget_exhausted' for x in out)

def test_concurrent_task_budget_cannot_be_exceeded(tmp_path):
    ws,r=_setup(tmp_path,max_mission_tool_calls=2,max_task_tool_calls=1); e=ToolExecutor(r,ws)
    assert e.execute(ToolInvocation(mission_id='m',task_id='a',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})).metadata.status==ToolExecutionStatus.SUCCEEDED
    assert e.execute(ToolInvocation(mission_id='m',task_id='a',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[2.0]})).error.code=='task_tool_budget_exhausted'

def test_duplicate_in_progress_invocation_executes_once(tmp_path):
    ws,r=_setup(tmp_path); e=ToolExecutor(r,ws); entered=threading.Event(); release=threading.Event(); count=[]
    def handler(*_): count.append(1); entered.set(); release.wait(2); return {'operation':'add','values':[1.0],'result':1.0},[]
    object.__setattr__(r.get('calculate'),'handler',handler); inv=ToolInvocation(invocation_id='tool_'+'a'*32,mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]}); t=threading.Thread(target=lambda:e.execute(inv)); t.start(); assert entered.wait(1); duplicate=e.execute(inv); release.set(); t.join(); assert len(count)==1 and duplicate.error.code=='tool_execution_failed'

def test_failed_handler_consumes_execution_budget(tmp_path):
    ws,r=_setup(tmp_path,max_mission_tool_calls=1); object.__setattr__(r.get('calculate'),'handler',lambda *_:(_ for _ in ()).throw(ValueError('x'))); e=ToolExecutor(r,ws); e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})); assert e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[2.0]})).error.code=='mission_tool_budget_exhausted'

def test_invalid_and_unauthorized_calls_consume_attempt_budget(tmp_path):
    ws,r=_setup(tmp_path,max_mission_tool_calls=1,max_task_tool_calls=1,max_mission_tool_attempts=2,max_task_tool_attempts=2); e=ToolExecutor(r,ws); e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.MANAGER,tool_id='calculate',arguments={})); e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='unknown',arguments={})); assert e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})).error.code=='tool_attempt_budget_exhausted'

def test_attempt_budget_persists_across_dispatchers(tmp_path):
    ws,r=_setup(tmp_path,max_mission_tool_calls=1,max_task_tool_calls=1,max_mission_tool_attempts=1,max_task_tool_attempts=2); ToolExecutor(r,ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='unknown',arguments={})); assert ToolExecutor(r,ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='unknown',arguments={})).error.code=='tool_attempt_budget_exhausted'

def test_concurrent_missions_have_independent_budgets(tmp_path):
    ws,r=_setup(tmp_path,max_mission_tool_calls=1); e=ToolExecutor(r,ws); assert all(e.execute(ToolInvocation(mission_id=m,agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})).metadata.status==ToolExecutionStatus.SUCCEEDED for m in ('a','b'))
