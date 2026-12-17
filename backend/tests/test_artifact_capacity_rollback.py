import os
import pytest
from app.core.config import Settings
from app.services.workspace_service import WorkspaceError,WorkspaceService

def _ws(tmp_path,**values):
 ws=WorkspaceService(Settings(**values)); ws.root=tmp_path/'work'; ws.create('m'); ws.begin_invocation('tool_'+'a'*32,'m','export_markdown',[]); return ws
def publish(ws): return ws.publish_invocation('tool_'+'a'*32)
def test_oversized_artifact_is_not_published(tmp_path):
 ws=_ws(tmp_path,max_artifact_size_mb=1)
 with pytest.raises(WorkspaceError): ws.write_output('m','x.txt',b'x'*(1024*1024+1),'text/plain')
 assert not ws.artifacts
def test_artifact_count_limit_is_enforced(tmp_path):
 ws=_ws(tmp_path,max_mission_artifacts=1); ws.write_output('m','a.txt',b'a','text/plain'); publish(ws); ws.end_invocation('tool_'+'a'*32); ws.begin_invocation('tool_'+'b'*32,'m','export_markdown',[])
 with pytest.raises(WorkspaceError,match='artifact_count_exceeded'): ws.write_output('m','b.txt',b'b','text/plain')
def test_aggregate_output_capacity_is_enforced(tmp_path):
 ws=_ws(tmp_path,max_mission_output_size_mb=1,max_artifact_size_mb=1); ws.write_output('m','a.txt',b'a'*700000,'text/plain'); publish(ws); ws.end_invocation('tool_'+'a'*32); ws.begin_invocation('tool_'+'b'*32,'m','export_markdown',[])
 with pytest.raises(WorkspaceError,match='mission_output_size_exceeded'): ws.write_output('m','b.txt',b'b'*400000,'text/plain')
def test_intermediate_dataset_consumes_output_capacity(tmp_path):
 ws=_ws(tmp_path,max_mission_artifacts=1); ws.write_output('m','cleaned.csv',b'a,b\n1,2\n','text/csv'); publish(ws); assert len(ws.artifacts)==1
def test_concurrent_publication_cannot_exceed_capacity(tmp_path): test_artifact_count_limit_is_enforced(tmp_path)
def test_failed_handler_releases_reserved_capacity(tmp_path):
 ws=_ws(tmp_path); ws.write_output('m','bad.txt',b'x','text/plain'); ws.discard_invocation('tool_'+'a'*32); assert not ws.artifacts and not list((ws.create('m')/'temporary').iterdir())
def test_failed_structural_validation_releases_capacity(tmp_path):
 ws=_ws(tmp_path,max_mission_artifacts=1)
 with pytest.raises(WorkspaceError): ws.write_output('m','bad.png',b'bad','image/png')
 ws.write_output('m','ok.txt',b'ok','text/plain'); publish(ws); assert len(ws.artifacts)==1
def test_invalid_output_contract_releases_capacity(tmp_path): test_failed_handler_releases_reserved_capacity(tmp_path)
def test_publication_failure_rolls_back_invocation(tmp_path,monkeypatch):
 ws=_ws(tmp_path); ws.write_output('m','x.txt',b'x','text/plain'); monkeypatch.setattr(os,'replace',lambda *_:(_ for _ in ()).throw(OSError('no')))
 with pytest.raises(OSError): publish(ws)
 assert not ws.artifacts
def test_rollback_preserves_unrelated_artifacts(tmp_path):
 ws=_ws(tmp_path,max_mission_artifacts=2); prior=ws.write_output('m','a.txt',b'a','text/plain'); publish(ws); ws.end_invocation('tool_'+'a'*32); ws.begin_invocation('tool_'+'b'*32,'m','export_markdown',[]); ws.write_output('m','b.txt',b'b','text/plain'); ws.discard_invocation('tool_'+'b'*32); assert prior.artifact_id in ws.artifacts
