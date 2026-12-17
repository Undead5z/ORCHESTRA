import time
import pytest
from app.core.config import Settings
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolExecutionStatus, ToolInvocation
from app.services.workspace_service import WorkspaceError, WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor

def make_csv(tmp_path, rows):
    source=tmp_path/'data.csv'; source.write_text('x,y\n'+'\n'.join(f'{n},{n}' for n in range(rows)))
    return source

def test_input_count_size_cleanup_and_mission_isolation(tmp_path):
    settings=Settings(max_input_file_size_mb=1,max_mission_input_size_mb=1,max_mission_input_files=1)
    ws=WorkspaceService(settings); ws.root=tmp_path/'work'; one=tmp_path/'one.txt'; one.write_text('one'); two=tmp_path/'two.txt'; two.write_text('two')
    original=one.read_bytes(); ws.import_input('a',one)
    with pytest.raises(WorkspaceError,match='mission_input_count_exceeded'): ws.import_input('a',two)
    assert one.read_bytes()==original and len(ws.inputs)==1 and ws.import_input('b',two)

def test_chart_limits_and_no_artifact_on_rejection(tmp_path):
    settings=Settings(max_chart_data_points=2); ws=WorkspaceService(settings); ws.root=tmp_path/'work'; file_id=ws.import_input('m',make_csv(tmp_path,3)); executor=ToolExecutor(create_tool_registry(),ws)
    for tool in ('generate_chart','generate_comparison_chart'):
        result=executor.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id=tool,arguments={'file_id':file_id,'x':'x','y':'y'}))
        assert result.metadata.status==ToolExecutionStatus.FAILED and not result.artifacts
    assert not ws.artifacts

def test_aggregation_limit_argument_result_and_iteration_limits(tmp_path):
    settings=Settings(max_tool_result_items=2,max_agent_tool_iterations=1)
    ws=WorkspaceService(settings); ws.root=tmp_path/'work'; file_id=ws.import_input('m',make_csv(tmp_path,3)); executor=ToolExecutor(create_tool_registry(),ws)
    grouped=executor.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='group_data',arguments={'file_id':file_id,'group_by':['x'],'column':'y'}))
    assert grouped.metadata.status==ToolExecutionStatus.FAILED
    tiny=WorkspaceService(Settings(max_tool_argument_bytes=15)); tiny.root=tmp_path/'tiny'; tiny_executor=ToolExecutor(create_tool_registry(),tiny)
    invalid=tiny_executor.execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0,2.0]}))
    assert invalid.error.code=='tool_argument_limit_exceeded'
    ws.consume_tool_iteration('m');
    with pytest.raises(WorkspaceError,match='tool_iteration_budget_exhausted'): ws.consume_tool_iteration('m')

def test_shared_mission_task_budget_replay_deadline_and_cancel(tmp_path):
    settings=Settings(max_mission_tool_calls=2,max_task_tool_calls=1,max_mission_tool_attempts=8,max_task_tool_attempts=4)
    ws=WorkspaceService(settings); ws.root=tmp_path/'work'; one=ToolExecutor(create_tool_registry(),ws); two=ToolExecutor(create_tool_registry(),ws)
    first=ToolInvocation(invocation_id='tool_'+'a'*32,mission_id='m',task_id='one',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})
    assert one.execute(first).metadata.status==ToolExecutionStatus.SUCCEEDED
    assert two.execute(first).metadata.status==ToolExecutionStatus.SUCCEEDED
    assert two.execute(ToolInvocation(mission_id='m',task_id='two',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[2.0]})).metadata.status==ToolExecutionStatus.SUCCEEDED
    assert one.execute(ToolInvocation(mission_id='m',task_id='three',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[3.0]})).error.code=='mission_tool_budget_exhausted'
    ws.set_mission_control('d',deadline_monotonic=time.monotonic()-1)
    assert one.execute(ToolInvocation(mission_id='d',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})).error.code=='mission_deadline_exceeded'
    ws.set_mission_control('c',cancelled=True)
    assert one.execute(ToolInvocation(mission_id='c',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0]})).error.code=='cancelled'
