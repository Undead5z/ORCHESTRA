import hashlib
from pathlib import Path
import pytest
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolExecutionStatus, ToolInvocation
from app.services.workspace_service import WorkspaceService, WorkspaceError
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor


def setup_csv(tmp_path):
    source=tmp_path/'source.csv'; original=b'product,revenue\nA,2\nB,4\n'; source.write_bytes(original)
    ws=WorkspaceService(); ws.root=tmp_path/'workspace'; file_id=ws.import_input('one',source)
    return ws, source, original, file_id, ToolExecutor(create_tool_registry(),ws)

def test_input_checksum_and_modified_input_rejection(tmp_path):
    ws,source,original,file_id,executor=setup_csv(tmp_path)
    assert source.read_bytes()==original and ws.inputs[file_id].sha256==hashlib.sha256(original).hexdigest()
    ws.files[file_id][1].write_bytes(b'product,revenue\nA,9\n')
    result=executor.execute(ToolInvocation(mission_id='one',agent_role=AgentRole.EXECUTOR,tool_id='group_data',arguments={'file_id':file_id,'group_by':['product'],'column':'revenue'}))
    assert result.metadata.status==ToolExecutionStatus.FAILED and result.error.code=='input_integrity_failed'

def test_artifact_provenance_checksum_and_tamper_rejection(tmp_path):
    ws,_,_,file_id,executor=setup_csv(tmp_path)
    result=executor.execute(ToolInvocation(mission_id='one',agent_role=AgentRole.EXECUTOR,tool_id='generate_chart',arguments={'file_id':file_id,'x':'product','y':'revenue'}))
    artifact=result.artifacts[0]; path=ws.files[artifact.artifact_id][1]
    assert artifact.invocation_id==result.metadata.invocation_id and artifact.source_refs==[file_id]
    assert artifact.sha256==hashlib.sha256(path.read_bytes()).hexdigest() and artifact.size_bytes==path.stat().st_size
    checked=executor.execute(ToolInvocation(mission_id='one',agent_role=AgentRole.REPORTER,tool_id='validate_artifact',arguments={'artifact_id':artifact.artifact_id}))
    assert checked.data['valid'] is True
    path.write_bytes(b'X'*path.stat().st_size)
    tampered=executor.execute(ToolInvocation(mission_id='one',agent_role=AgentRole.REPORTER,tool_id='validate_artifact',arguments={'artifact_id':artifact.artifact_id}))
    assert tampered.metadata.status==ToolExecutionStatus.FAILED and tampered.error.code=='artifact_integrity_failed'

def test_idempotency_conflict_and_independent_repeat(tmp_path):
    ws,_,_,_,executor=setup_csv(tmp_path)
    first=ToolInvocation(invocation_id='tool_'+'a'*32,mission_id='one',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0,2.0]})
    result=executor.execute(first); repeat=executor.execute(first)
    assert repeat.result_id==result.result_id
    conflict=executor.execute(ToolInvocation(invocation_id=first.invocation_id,mission_id='one',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[9.0,2.0]}))
    assert conflict.metadata.status==ToolExecutionStatus.REJECTED
    second=executor.execute(ToolInvocation(mission_id='one',agent_role=AgentRole.EXECUTOR,tool_id='calculate',arguments={'operation':'add','values':[1.0,2.0]}))
    assert second.metadata.status==ToolExecutionStatus.SUCCEEDED and second.result_id!=result.result_id

def test_workspace_rejects_cross_mission_and_symlink_escape(tmp_path):
    ws,_,_,file_id,_=setup_csv(tmp_path)
    with pytest.raises(WorkspaceError): ws.resolve('two',file_id)
    outside=tmp_path/'outside.txt'; outside.write_text('x'); link=ws.create('one')/'inputs'/'escape.txt'
    try: link.symlink_to(outside)
    except (OSError,NotImplementedError): pytest.skip('Symlink creation is unavailable on this Windows test environment.')
    ws.files[file_id]=('one',link)
    with pytest.raises(WorkspaceError): ws.resolve('one',file_id)
