from pathlib import Path

from app.core.config import Settings
from app.schemas.agents import AgentRole
from app.schemas.missions import MissionInput, RuntimeTask
from app.schemas.tasks import OperationRequirement, TaskDefinition
from app.schemas.tools import ToolInvocation
from app.services.mission_service import MissionService


class Registry:
    def get_by_role(self, role):
        raise AssertionError("agents are not invoked by operation-resolution tests")


def runtime_with_csv(tmp_path, *, mission_id=None):
    service = MissionService(settings=Settings(), registry=Registry())
    service.workspace.root = tmp_path / "workspace"
    mission_id = mission_id or service.create(MissionInput(objective="calculate revenue"))
    if mission_id not in service._missions:
        mission_id = service.create(MissionInput(objective="calculate revenue"))
    source = tmp_path / f"{mission_id}.csv"
    source.write_text("product,revenue,units\nA,10,1\nB,20,2\n", encoding="utf8")
    file_id = service.import_input(mission_id, source)
    runtime = service._missions[mission_id]
    return service, runtime, file_id


def record(service, runtime, task, tool_id, arguments):
    result = service.tool_executor.execute(ToolInvocation(
        mission_id=runtime.definition.mission_id, task_id=task.task_id,
        agent_role=AgentRole.EXECUTOR, tool_id=tool_id, arguments=arguments,
    ))
    runtime.tool_results.append(result.model_dump(mode="json"))
    return result


def task(task_id, operations):
    return RuntimeTask(definition=TaskDefinition(task_id=task_id, assigned_agent=AgentRole.EXECUTOR,
        description="calculate revenue", expected_output="total", operations=operations))


def test_operations_complete_requires_exact_validated_arguments_and_source(tmp_path):
    service, runtime, file_id = runtime_with_csv(tmp_path)
    current = task("T1", [OperationRequirement(tool_id="calculate_statistics", arguments={"file_id":file_id, "column":"revenue"})])
    runtime.tasks[current.task_id] = current
    record(service, runtime, current, "calculate_statistics", {"file_id":file_id, "column":"units"})
    assert not service.nodes._operations_complete(runtime, current)
    record(service, runtime, current, "calculate_statistics", {"column":"revenue", "file_id":file_id})
    assert service.nodes._operations_complete(runtime, current)


def test_operations_complete_rejects_wrong_task_mission_failed_and_untrusted_records(tmp_path):
    service, runtime, file_id = runtime_with_csv(tmp_path)
    required = [OperationRequirement(tool_id="calculate_statistics", arguments={"file_id":file_id, "column":"revenue"})]
    current = task("T1", required); other = task("T2", required)
    runtime.tasks.update({"T1":current, "T2":other})
    record(service, runtime, other, "calculate_statistics", {"file_id":file_id, "column":"revenue"})
    assert not service.nodes._operations_complete(runtime, current)
    # A forged runtime record cannot become trusted: no dispatcher result exists.
    forged = runtime.tool_results[-1].copy(); forged["result_id"] = "result_forged"; forged["metadata"] = {**forged["metadata"], "task_id":"T1", "mission_id":"other-mission"}
    runtime.tool_results.append(forged)
    assert not service.nodes._operations_complete(runtime, current)
    failed = record(service, runtime, current, "calculate_statistics", {"file_id":file_id, "column":"missing"})
    assert failed.metadata.status.value != "succeeded"
    assert not service.nodes._operations_complete(runtime, current)
