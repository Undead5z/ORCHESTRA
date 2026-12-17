import pytest
from pydantic import ValidationError
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolExecutionStatus, ToolInvocation
from app.services.workspace_service import WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor

# Fixtures follow handler result shapes and exercise every registered output model.
FIXTURES = [
("list_input_files", {"files":[{"file_id":"file_"+"a"*32,"name":"x.csv","size_bytes":1,"suffix":".csv"}]}, {"files":"bad"}),
("inspect_file", {"file_id":"file_"+"a"*32,"size_bytes":1,"format":".txt","valid":True}, {"file_id":"x","size_bytes":"1","format":".txt","valid":True}),
("read_text", {"source_id":"file_"+"a"*32,"content":"text","characters":4}, {"source_id":"x","content":3,"characters":4}),
("read_pdf", {"source_id":"file_"+"a"*32,"pages":[{"page":1,"text":"text"}],"page_count":1,"partial":False},  {"source_id":"x","pages":[{"page":0,"text":"x"}],"page_count":0}),
("inspect_csv", {"rows":1,"columns":["x"],"dtypes":{"x":"int64"},"sample":[{"x":1}]}, {"rows":-1,"columns":[],"dtypes":{},"sample":[]}),
("check_missing_values", {"missing":{"x":{"count":1,"percent":50.0}}}, {"missing":[]}),
("clean_dataset", {"original_rows":2,"result_rows":1,"operations":[{"operation":"drop_duplicates"}]}, {"original_rows":-1,"result_rows":1,"operations":[]}),
("calculate_statistics", {"column":"x","count":1,"sum":1.0,"mean":1.0,"median":1.0,"min":1.0,"max":1.0,"std":0.0}, {"column":"x","count":-1,"sum":1.0,"mean":1.0,"median":1.0,"min":1.0,"max":1.0,"std":0.0}),
("group_data", {"rows":[{"product":"A","revenue":1.0}],"operation":"sum"}, {"rows":[],"operation":"evil"}),
("filter_data", {"original_rows":2,"matching_rows":1,"filter":{"column":"x","operator":"equals"}}, {"original_rows":2,"matching_rows":-1,"filter":{}}),
("calculate", {"operation":"add","values":[1.0,2.0],"result":3.0}, {"operation":"add","values":"bad","result":3.0}),
("generate_chart", {"chart_type":"bar","source_file":"file_"+"a"*32}, {"chart_type":"unknown","source_file":3}),
("generate_comparison_chart", {"chart_type":"bar","source_file":"file_"+"a"*32}, {"chart_type":"unknown","source_file":3}),
("generate_pdf_report", {"artifact_created":True,"title":"Report"}, {"title":"Report"}),
("export_csv", {"artifact_created":True,"exported_rows":2}, {"artifact_created":"yes","exported_rows":2}),
("export_json", {"artifact_created":True,"exported":True}, {"artifact_created":True,"exported":"yes"}),
("export_markdown", {"artifact_created":True,"exported":True}, {"artifact_created":False,"unexpected":True}),
("validate_artifact", {"valid":True,"size_bytes":1,"png":True}, {"valid":True,"size_bytes":0,"png":"yes"}),
]

@pytest.mark.parametrize("tool_id,valid,invalid", FIXTURES, ids=[row[0] for row in FIXTURES])
def test_registered_output_contracts_accept_valid_and_reject_invalid(tool_id, valid, invalid):
    spec = create_tool_registry().get(tool_id)
    value = spec.output_model.model_validate(valid)
    assert value.model_dump(mode="json", exclude_none=True) == valid
    with pytest.raises(ValidationError): spec.output_model.model_validate(invalid)


def test_every_registered_tool_exposes_input_and_output_schema():
    registry = create_tool_registry(); assert len(registry.list()) == 18
    for spec in registry.list():
        assert spec.input_schema["type"] == "object" and spec.output_schema["type"] == "object" and callable(spec.handler)


def test_malformed_handler_output_cannot_become_trusted_success(tmp_path):
    workspace = WorkspaceService(); workspace.root = tmp_path; registry = create_tool_registry(); spec = registry.get("calculate")
    object.__setattr__(spec, "handler", lambda *_: ({"operation": "add"}, []))
    result = ToolExecutor(registry, workspace).execute(ToolInvocation(mission_id="mission", agent_role=AgentRole.EXECUTOR, tool_id="calculate", arguments={"operation":"add", "values":[1.0,2.0]}))
    assert result.metadata.status == ToolExecutionStatus.FAILED and result.error.code == "invalid_output" and result.data == {}


def test_invalid_output_artifact_is_discarded_without_touching_prior_artifact(tmp_path):
    workspace = WorkspaceService(); workspace.root = tmp_path; workspace.create("mission")
    workspace.begin_invocation("tool_"+"a"*32, "mission", "export_markdown", [])
    prior = workspace.write_output("mission", "prior.txt", b"safe", "text/plain")
    prior = workspace.publish_invocation("tool_"+"a"*32)[0]
    workspace.end_invocation("tool_"+"a"*32)
    registry = create_tool_registry(); spec = registry.get("calculate")
    def malformed(ws, mission, _args):
        artifact = ws.write_output(mission, "bad.txt", b"bad", "text/plain")
        return {"operation":"add"}, [artifact]
    object.__setattr__(spec, "handler", malformed)
    result = ToolExecutor(registry, workspace).execute(ToolInvocation(mission_id="mission", agent_role=AgentRole.EXECUTOR, tool_id="calculate", arguments={"operation":"add", "values":[1.0,2.0]}))
    assert result.metadata.status == ToolExecutionStatus.FAILED
    assert prior.artifact_id in workspace.artifacts
    assert all(item.filename != "bad.txt" for item in workspace.artifacts.values())
