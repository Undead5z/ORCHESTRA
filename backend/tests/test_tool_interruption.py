import time
from pathlib import Path
from app.core.config import Settings
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolInvocation,ToolExecutionStatus
from app.services.workspace_service import WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor

def setup(tmp_path, **settings):
    ws=WorkspaceService(Settings(**settings)); ws.root=tmp_path/'work'; registry=create_tool_registry(); return ws,registry,ToolExecutor(registry,ws)
def invoke(executor, mission='m', tool='export_markdown', **arguments):
    return executor.execute(ToolInvocation(mission_id=mission,agent_role=AgentRole.REPORTER,tool_id=tool,arguments=arguments or {'content':'safe'}))
def prior_artifact(executor):
    result=invoke(executor,content='prior'); assert result.metadata.status==ToolExecutionStatus.SUCCEEDED; return result.artifacts[0]
def staging_handler(control):
    captured={}
    def handler(ws,mission,args):
        artifact=ws.write_output(mission,'staged.md',b'# staged','text/markdown'); captured['id']=artifact.artifact_id; captured['path']=next((ws.create(mission)/'temporary').iterdir()); captured['temporary']=ws.create(mission)/'temporary'
        control(ws,mission)
        return {'artifact_created':True,'exported':True},[artifact]
    return handler,captured

def test_expired_tool_deadline_prevents_execution(tmp_path):
    ws,r,e=setup(tmp_path,max_tool_execution_seconds=1); ws.set_mission_control('m',deadline_monotonic=time.monotonic()-1); result=invoke(e); assert result.error.code=='mission_deadline_exceeded' and not ws.artifacts

def test_effective_deadline_uses_shorter_mission_limit(tmp_path):
    ws,r,e=setup(tmp_path,max_tool_execution_seconds=60); ws.set_mission_control('m',deadline_monotonic=time.monotonic()-1); assert invoke(e).error.code=='mission_deadline_exceeded'

def test_deadline_expires_during_handler_execution(tmp_path):
    ws,r,e=setup(tmp_path,max_tool_execution_seconds=1); handler,captured=staging_handler(lambda w,m:w.set_mission_control(m,deadline_monotonic=time.monotonic()-1)); object.__setattr__(r.get('export_markdown'),'handler',handler); result=invoke(e); assert result.metadata.status==ToolExecutionStatus.FAILED and result.error.code=='mission_deadline_exceeded' and captured['id'] not in ws.artifacts

def test_post_handler_deadline_prevents_artifact_publication(tmp_path):
    ws,r,e=setup(tmp_path); prior=prior_artifact(e); checksum=ws.artifacts[prior.artifact_id].sha256; handler,captured=staging_handler(lambda w,m:w.set_mission_control(m,deadline_monotonic=time.monotonic()-1)); object.__setattr__(r.get('export_markdown'),'handler',handler)
    result=invoke(e)
    assert result.metadata.status==ToolExecutionStatus.FAILED and result.error.code=='mission_deadline_exceeded'
    assert captured['id'] not in ws.artifacts and not captured['path'].exists() and not list(captured['temporary'].iterdir())
    assert prior.artifact_id in ws.artifacts and ws.artifacts[prior.artifact_id].sha256==checksum and result.result_id in e.results and not result.artifacts

def test_post_handler_deadline_prevents_trusted_success(tmp_path):
    ws,r,e=setup(tmp_path); handler,_=staging_handler(lambda w,m:w.set_mission_control(m,deadline_monotonic=time.monotonic()-1)); object.__setattr__(r.get('export_markdown'),'handler',handler); result=invoke(e); assert result.metadata.status!=ToolExecutionStatus.SUCCEEDED and result.data=={} and result.error.code=='mission_deadline_exceeded'

def test_cancellation_before_handler_prevents_execution(tmp_path):
    ws,r,e=setup(tmp_path); called=[]; object.__setattr__(r.get('export_markdown'),'handler',lambda *_:called.append(1)); ws.set_mission_control('m',cancelled=True); result=invoke(e); assert result.error.code=='cancelled' and not called

def test_cancellation_during_processing_checkpoint(tmp_path):
    ws,r,e=setup(tmp_path); handler,captured=staging_handler(lambda w,m:w.set_mission_control(m,cancelled=True)); object.__setattr__(r.get('export_markdown'),'handler',handler); result=invoke(e); assert result.error.code=='cancelled' and captured['id'] not in ws.artifacts

def test_post_handler_cancellation_prevents_artifact_publication(tmp_path):
    ws,r,e=setup(tmp_path); prior=prior_artifact(e); checksum=ws.artifacts[prior.artifact_id].sha256; handler,captured=staging_handler(lambda w,m:w.set_mission_control(m,cancelled=True)); object.__setattr__(r.get('export_markdown'),'handler',handler)
    result=invoke(e)
    assert result.metadata.status==ToolExecutionStatus.FAILED and result.error.code=='cancelled' and not result.artifacts
    assert captured['id'] not in ws.artifacts and not captured['path'].exists() and not list(captured['temporary'].iterdir())
    assert prior.artifact_id in ws.artifacts and ws.artifacts[prior.artifact_id].sha256==checksum

def test_cancellation_prevents_trusted_success_registration(tmp_path):
    ws,r,e=setup(tmp_path); handler,_=staging_handler(lambda w,m:w.set_mission_control(m,cancelled=True)); object.__setattr__(r.get('export_markdown'),'handler',handler); result=invoke(e); assert result.metadata.status!=ToolExecutionStatus.SUCCEEDED and result.data=={} and not result.artifacts

def test_interruption_cleanup_preserves_completed_artifacts(tmp_path):
    ws,r,e=setup(tmp_path); prior=prior_artifact(e); original=ws.files[prior.artifact_id][1].read_bytes(); handler,_=staging_handler(lambda w,m:w.set_mission_control(m,cancelled=True)); object.__setattr__(r.get('export_markdown'),'handler',handler); invoke(e); assert ws.files[prior.artifact_id][1].read_bytes()==original
