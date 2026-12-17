import pytest
from app.core.config import Settings
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolInvocation,ToolExecutionStatus
from app.services.workspace_service import WorkspaceError,WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor

def csv(tmp_path,text='a,b\n1,2\n'): p=tmp_path/'x.csv'; p.write_text(text); return p
def execute(tmp_path,settings,tool,args):
 ws=WorkspaceService(settings); ws.root=tmp_path/'work'; return ws,ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id=tool,arguments=args))
def test_oversized_arguments_prevent_handler_execution(tmp_path): assert execute(tmp_path,Settings(max_tool_argument_bytes=5),'calculate',{'operation':'add','values':[1.0]})[1].error.code=='tool_argument_limit_exceeded'
def test_oversized_result_cannot_become_trusted_success(tmp_path):
 ws=WorkspaceService(Settings(max_tool_result_bytes=5)); ws.root=tmp_path/'work'; r=create_tool_registry(); object.__setattr__(r.get('calculate'),'handler',lambda *_:({'operation':'add','values':[1.0],'result':1.0},[])); assert ToolExecutor(r,ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})).error.code=='tool_result_limit_exceeded'
def test_oversized_artifact_result_triggers_rollback(tmp_path):
 ws=WorkspaceService(Settings(max_tool_result_bytes=500,max_mission_artifacts=2)); ws.root=tmp_path/'work'; r=create_tool_registry(); e=ToolExecutor(r,ws)
 prior=e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.REPORTER,tool_id='export_markdown',arguments={'content':'prior'})).artifacts[0]; prior_path=ws.files[prior.artifact_id][1]; original=prior_path.read_bytes(); captured={}
 def handler(workspace,mission,args):
  artifact=workspace.write_output(mission,'too-large.md',b'# valid','text/markdown'); captured['id']=artifact.artifact_id; captured['path']=next((workspace.create(mission)/'temporary').iterdir()); return {'artifact_created':True,'exported':True,'title':'x'*1000},[artifact]
 object.__setattr__(r.get('export_markdown'),'handler',handler)
 result=e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.REPORTER,tool_id='export_markdown',arguments={'content':'x'}))
 assert result.error.code=='tool_result_limit_exceeded' and result.metadata.status==ToolExecutionStatus.REJECTED and not result.artifacts
 assert captured['id'] not in ws.artifacts and not captured['path'].exists() and prior.artifact_id in ws.artifacts and prior_path.read_bytes()==original
def test_csv_row_limit_rejection(tmp_path):
 s=Settings(max_csv_rows=1); ws=WorkspaceService(s); ws.root=tmp_path/'work'; fid=ws.import_input('m',csv(tmp_path,'a\n1\n2\n')); assert ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='inspect_csv',arguments={'file_id':fid})).metadata.status==ToolExecutionStatus.FAILED
def test_csv_column_limit_rejection(tmp_path):
 s=Settings(max_csv_columns=1); ws=WorkspaceService(s); ws.root=tmp_path/'work'; fid=ws.import_input('m',csv(tmp_path,'a,b\n1,2\n')); assert ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='inspect_csv',arguments={'file_id':fid})).metadata.status==ToolExecutionStatus.FAILED
def test_csv_inline_filter_result_limit(tmp_path):
 ws=WorkspaceService(Settings(max_tool_result_items=1)); ws.root=tmp_path/'work'; fid=ws.import_input('m',csv(tmp_path,'a\n1\n2\n')); r=ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='filter_data',arguments={'file_id':fid,'column':'a','operator':'greater_than','value':0})); assert r.data['matching_rows']==2
def test_derived_dataset_respects_resource_limits(tmp_path):
 ws=WorkspaceService(Settings(max_mission_artifacts=1)); ws.root=tmp_path/'work'; fid=ws.import_input('m',csv(tmp_path)); e=ToolExecutor(create_tool_registry(),ws); assert e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='clean_dataset',arguments={'file_id':fid,'operations':[{'operation':'drop_duplicates'}]})).artifacts; assert e.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='export_csv',arguments={'file_id':fid})).metadata.status==ToolExecutionStatus.REJECTED
def test_individual_input_size_limit(tmp_path):
 p=tmp_path/'x.txt'; p.write_bytes(b'x'*1025*1024); ws=WorkspaceService(Settings(max_input_file_size_mb=1)); ws.root=tmp_path/'work';
 with pytest.raises(WorkspaceError): ws.import_input('m',p)
def test_aggregate_input_size_limit(tmp_path):
 p=tmp_path/'x.txt'; p.write_bytes(b'x'*700000); q=tmp_path/'y.txt'; q.write_bytes(b'y'*700000); ws=WorkspaceService(Settings(max_mission_input_size_mb=1,max_input_file_size_mb=1)); ws.root=tmp_path/'work'; ws.import_input('m',p);
 with pytest.raises(WorkspaceError): ws.import_input('m',q)
def test_failed_import_releases_input_capacity(tmp_path):
 bad=tmp_path/'bad.exe'; bad.write_bytes(b'x'); good=tmp_path/'good.txt'; good.write_text('x'); ws=WorkspaceService(Settings(max_mission_input_files=1)); ws.root=tmp_path/'work';
 with pytest.raises(WorkspaceError): ws.import_input('m',bad)
 assert ws.import_input('m',good)
def test_chart_exact_point_limit_succeeds(tmp_path):
 ws=WorkspaceService(Settings(max_chart_data_points=2)); ws.root=tmp_path/'work'; fid=ws.import_input('m',csv(tmp_path,'a,b\n1,2\n2,3\n')); r=ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='generate_chart',arguments={'file_id':fid,'x':'a','y':'b'})); assert r.metadata.status==ToolExecutionStatus.SUCCEEDED
def test_invalid_resource_configuration_rejected():
 with pytest.raises(Exception): Settings(max_mission_tool_calls=2,max_mission_tool_attempts=1)
