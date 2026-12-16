"""Authoritative lifecycle transition guards."""
from app.schemas.missions import MissionStatus, RuntimeTaskStatus

TERMINAL_MISSION_STATES = {MissionStatus.COMPLETED, MissionStatus.PARTIALLY_COMPLETED, MissionStatus.NEEDS_CLARIFICATION, MissionStatus.AWAITING_TOOLS, MissionStatus.FAILED, MissionStatus.CANCELLED}
_ALLOWED_MISSION = {
    MissionStatus.CREATED: {MissionStatus.PLANNING, MissionStatus.CANCELLED, MissionStatus.FAILED},
    MissionStatus.PLANNING: {MissionStatus.EXECUTING, MissionStatus.NEEDS_CLARIFICATION, MissionStatus.FAILED, MissionStatus.CANCELLED},
    MissionStatus.EXECUTING: {MissionStatus.REVIEWING, MissionStatus.AWAITING_TOOLS, MissionStatus.PARTIALLY_COMPLETED, MissionStatus.FAILED, MissionStatus.CANCELLED},
    MissionStatus.REVIEWING: {MissionStatus.VERIFYING, MissionStatus.PARTIALLY_COMPLETED, MissionStatus.FAILED, MissionStatus.CANCELLED},
    MissionStatus.VERIFYING: {MissionStatus.REPORTING, MissionStatus.PARTIALLY_COMPLETED, MissionStatus.FAILED, MissionStatus.CANCELLED},
    MissionStatus.REPORTING: {MissionStatus.COMPLETED, MissionStatus.PARTIALLY_COMPLETED, MissionStatus.AWAITING_TOOLS, MissionStatus.FAILED, MissionStatus.CANCELLED},
}
_ALLOWED_TASK = {
    RuntimeTaskStatus.PENDING: {RuntimeTaskStatus.READY, RuntimeTaskStatus.BLOCKED, RuntimeTaskStatus.CANCELLED},
    RuntimeTaskStatus.READY: {RuntimeTaskStatus.RUNNING, RuntimeTaskStatus.CANCELLED},
    RuntimeTaskStatus.RUNNING: {RuntimeTaskStatus.COMPLETED, RuntimeTaskStatus.FAILED, RuntimeTaskStatus.AWAITING_TOOL, RuntimeTaskStatus.CANCELLED},
}

def transition_mission(runtime, target: MissionStatus) -> None:
    if runtime.status in TERMINAL_MISSION_STATES or target not in _ALLOWED_MISSION.get(runtime.status, set()):
        raise ValueError(f"Invalid mission transition: {runtime.status.value} -> {target.value}")
    runtime.status = target

def transition_task(task, target: RuntimeTaskStatus) -> None:
    if target not in _ALLOWED_TASK.get(task.status, set()):
        raise ValueError(f"Invalid task transition: {task.status.value} -> {target.value}")
    task.status = target
