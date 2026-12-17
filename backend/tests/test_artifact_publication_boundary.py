from app.schemas.agents import AgentRole
from app.core.config import Settings
from app.schemas.tools import ToolInvocation,ToolExecutionStatus
from app.services.workspace_service import WorkspaceService,WorkspaceError
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor

def run_case(tmp_path, data, control=None):
 ws=WorkspaceService(Settings()); ws.root=tmp_path/'work'; r=create_tool_registry(); seen={}
 def handler(workspace,mission,args):
  artifact=workspace.write_output(mission,'proof.md',b'# staged','text/markdown'); seen['id']=artifact.artifact_id; seen['temporary']=next((workspace.create(mission)/'temporary').iterdir()); seen['public_before']=artifact.artifact_id in workspace.artifacts
  if control: control(workspace,mission)
  return data,[artifact]
 object.__setattr__(r.get('export_markdown'),'handler',handler); result=ToolExecutor(r,ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.REPORTER,tool_id='export_markdown',arguments={'content':'x'})); return ws,result,seen

def test_staged_artifact_is_not_publicly_accessible(tmp_path):
 ws,result,seen=run_case(tmp_path,{'artifact_created':True,'exported':True}); assert seen['public_before'] is False and result.metadata.status==ToolExecutionStatus.SUCCEEDED

def test_invalid_output_never_publishes_artifact(tmp_path):
 ws,result,seen=run_case(tmp_path,{'bad':True}); assert result.error.code=='invalid_output' and not seen['public_before'] and seen['id'] not in ws.artifacts and not seen['temporary'].exists()

def test_oversized_result_never_publishes_artifact(tmp_path,monkeypatch):
 ws=WorkspaceService(Settings(max_tool_result_bytes=20)); ws.root=tmp_path/'work'; r=create_tool_registry(); seen={}
 def handler(workspace,mission,args):
  a=workspace.write_output(mission,'x.md',b'# x','text/markdown'); seen['id']=a.artifact_id; return {'artifact_created':True,'exported':True,'title':'x'*100},[a]
 object.__setattr__(r.get('export_markdown'),'handler',handler); result=ToolExecutor(r,ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.REPORTER,tool_id='export_markdown',arguments={'content':'x'})); assert result.error.code=='tool_result_limit_exceeded' and seen['id'] not in ws.artifacts

def test_deadline_expiration_never_publishes_artifact(tmp_path):
 ws,result,seen=run_case(tmp_path,{'artifact_created':True,'exported':True},lambda w,m:w.set_mission_control(m,deadline_monotonic=0)); assert result.error.code=='mission_deadline_exceeded' and seen['id'] not in ws.artifacts

def test_cancellation_never_publishes_artifact(tmp_path):
 ws,result,seen=run_case(tmp_path,{'artifact_created':True,'exported':True},lambda w,m:w.set_mission_control(m,cancelled=True)); assert result.error.code=='cancelled' and seen['id'] not in ws.artifacts

def test_validated_artifact_publishes_successfully(tmp_path):
 ws,result,seen=run_case(tmp_path,{'artifact_created':True,'exported':True}); assert result.artifacts[0].artifact_id in ws.artifacts and not seen['temporary'].exists()

def test_failed_publication_preserves_prior_artifacts(tmp_path):
 ws=WorkspaceService(Settings()); ws.root=tmp_path/'work'; r=create_tool_registry(); e=ToolExecutor(r,ws); prior=e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.REPORTER,tool_id='export_markdown',arguments={'content':'prior'})).artifacts[0]; original=ws.artifacts[prior.artifact_id].sha256
 def bad(workspace,mission,args):
  a=workspace.write_output(mission,'bad.md',b'# bad','text/markdown'); return {'bad':True},[a]
 object.__setattr__(r.get('export_markdown'),'handler',bad); e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.REPORTER,tool_id='export_markdown',arguments={'content':'bad'})); assert prior.artifact_id in ws.artifacts and ws.artifacts[prior.artifact_id].sha256==original
