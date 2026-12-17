from pathlib import Path
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolExecutionStatus, ToolInvocation
from app.services.workspace_service import WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor


def test_registry_executes_csv_math_chart_pdf_and_validates_artifacts(tmp_path, monkeypatch):
    workspace=WorkspaceService(); workspace.root=tmp_path
    source=tmp_path/"source.csv"; source.write_text("product,revenue\nLaptop,250\nMouse,10\n")
    mission="mission_test"; file_id=workspace.import_input(mission,source); executor=ToolExecutor(create_tool_registry(),workspace)
    grouped=executor.execute(ToolInvocation(mission_id=mission,agent_role=AgentRole.EXECUTOR,tool_id="group_data",arguments={"file_id":file_id,"group_by":["product"],"column":"revenue","operation":"sum"}))
    assert grouped.metadata.status == ToolExecutionStatus.SUCCEEDED
    chart=executor.execute(ToolInvocation(mission_id=mission,agent_role=AgentRole.EXECUTOR,tool_id="generate_chart",arguments={"file_id":file_id,"x":"product","y":"revenue"}))
    assert chart.artifacts[0].size_bytes > 100
    pdf=executor.execute(ToolInvocation(mission_id=mission,agent_role=AgentRole.REPORTER,tool_id="generate_pdf_report",arguments={"title":"Test","sections":["Actual result"]}))
    checked=executor.execute(ToolInvocation(mission_id=mission,agent_role=AgentRole.REPORTER,tool_id="validate_artifact",arguments={"artifact_id":pdf.artifacts[0].artifact_id}))
    assert checked.data["valid"] is True


def test_argument_schema_rejects_unknown_fields_before_handler(tmp_path):
    workspace=WorkspaceService(); workspace.root=tmp_path; source=tmp_path/"x.csv"; source.write_text("a,b\n1,2\n")
    file_id=workspace.import_input("one",source); executor=ToolExecutor(create_tool_registry(),workspace)
    result=executor.execute(ToolInvocation(mission_id="one",agent_role=AgentRole.EXECUTOR,tool_id="group_data",arguments={"file_id":file_id,"group_by":["a"],"column":"b","unexpected":True}))
    assert result.metadata.status == ToolExecutionStatus.REJECTED
    assert result.error.code == "invalid_arguments"


def test_rejects_unauthorized_and_cross_mission_paths(tmp_path):
    workspace=WorkspaceService(); workspace.root=tmp_path; source=tmp_path/"x.txt"; source.write_text("safe")
    file_id=workspace.import_input("one",source); executor=ToolExecutor(create_tool_registry(),workspace)
    result=executor.execute(ToolInvocation(mission_id="two",agent_role=AgentRole.EXECUTOR,tool_id="read_text",arguments={"file_id":file_id}))
    assert result.metadata.status == ToolExecutionStatus.REJECTED
    result=executor.execute(ToolInvocation(mission_id="one",agent_role=AgentRole.MANAGER,tool_id="read_text",arguments={"file_id":file_id}))
    assert result.metadata.status == ToolExecutionStatus.REJECTED
