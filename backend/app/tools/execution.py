"""Controlled dispatcher: validation, in-memory idempotency, and trusted provenance."""
from __future__ import annotations
from datetime import datetime, timezone
import json, threading, time
from app.schemas.tools import ToolExecutionMetadata, ToolExecutionStatus, ToolError, TrustedToolResult, ToolInvocation
from app.services.workspace_service import WorkspaceService, WorkspaceError, InputIntegrityError, ArtifactIntegrityError
from app.tools.registry import ToolRegistry
from app.tools.compatibility import compatible
from app.schemas.tasks import TrustedToolObservation
from pydantic import ValidationError
class OutputValidationFailure(Exception): pass
class ResourceError(Exception):
    def __init__(self, code:str): self.code=code

class ToolExecutor:
    def __init__(self, registry:ToolRegistry, workspace:WorkspaceService):
        self.registry=registry; self.workspace=workspace; self.results:dict[str,TrustedToolResult]={}; self.calls:dict[str,int]={}
        self._lock=workspace.lock; self._invocations=workspace.invocations

    @staticmethod
    def observation(result: TrustedToolResult)->TrustedToolObservation:
        return TrustedToolObservation(arguments=result.metadata.validated_arguments,error_code=result.error.code if result.error else None,invocation_id=result.metadata.invocation_id,result_id=result.result_id,tool_id=result.metadata.tool_id,status=result.metadata.status.value,data=result.data if result.metadata.status==ToolExecutionStatus.SUCCEEDED else {},input_references=result.metadata.input_references,artifact_references=[item.artifact_id for item in result.artifacts],error=result.error.message if result.error else None)

    @staticmethod
    def _identity(invocation:ToolInvocation, arguments:dict)->str:
        return json.dumps({"mission":invocation.mission_id,"task":invocation.task_id,"agent":invocation.agent_role.value,"tool":invocation.tool_id,"arguments":arguments},sort_keys=True,separators=(",",":"),default=str)

    def execute(self, invocation:ToolInvocation, *, notify=None)->TrustedToolResult:
        started=datetime.now(timezone.utc); clock=time.perf_counter(); tool_deadline=clock+self.workspace.settings.max_tool_execution_seconds; status=ToolExecutionStatus.REJECTED; data={}; artifacts=[]; error=None; arguments={}; sources=[]; reserved=False
        task_scope=invocation.task_id or "lifecycle"
        def register():
            meta=ToolExecutionMetadata(invocation_id=invocation.invocation_id,mission_id=invocation.mission_id,tool_id=invocation.tool_id,status=status,started_at=started,completed_at=datetime.now(timezone.utc),duration_seconds=time.perf_counter()-clock,task_id=invocation.task_id,agent_role=invocation.agent_role,validated_arguments=arguments,input_references=sources)
            result=TrustedToolResult(invocation=invocation,metadata=meta,data=data,artifacts=artifacts,error=error)
            with self._lock:
                self.results[result.result_id]=result
                if reserved: self._invocations[invocation.invocation_id]=(self._identity(invocation,arguments),result)
            return result

        try:
            with self.workspace.lock:
                control=self.workspace.controls.get(invocation.mission_id,{})
                if control.get("cancelled"): raise ResourceError("cancelled")
                if control.get("deadline") is not None and time.monotonic()>=control["deadline"]: raise ResourceError("mission_deadline_exceeded")
                if time.monotonic()>=tool_deadline: raise ResourceError("tool_deadline_exceeded")
                budget=self.workspace.budgets.setdefault(invocation.mission_id,{"attempts":0,"executions":0,"tasks":{},"iterations":0})
                task=budget["tasks"].setdefault(task_scope,{"attempts":0,"executions":0})
                budget["attempts"]+=1; task["attempts"]+=1
                if budget["attempts"]>self.workspace.settings.max_mission_tool_attempts: raise ResourceError("tool_attempt_budget_exhausted")
                if task["attempts"]>self.workspace.settings.max_task_tool_attempts: raise ResourceError("tool_attempt_budget_exhausted")
            if len(json.dumps(invocation.arguments,default=str).encode())>self.workspace.settings.max_tool_argument_bytes: raise ResourceError("tool_argument_limit_exceeded")
            spec=self.registry.get(invocation.tool_id)
            if not spec.available: raise PermissionError("Tool unavailable.")
            if invocation.agent_role not in spec.roles: raise PermissionError("Tool unauthorized for agent role.")
            arguments=spec.input_model.model_validate(invocation.arguments).model_dump()
            sources=[arguments[key] for key in ("file_id", "artifact_id") if key in arguments]
            if arguments.get("file_id"):
                path = self.workspace.resolve(invocation.mission_id, arguments["file_id"])
                if not compatible(invocation.tool_id, path.suffix.lower()):
                    raise ResourceError("incompatible_file_type")
            chart_rows = None
            if invocation.tool_id == "generate_comparison_chart" and arguments.get("result_id"):
                group = self.results.get(arguments["result_id"])
                expected = dict(file_id=arguments["file_id"], group_by=[arguments["x"]],
                                column=arguments["y"], operation=arguments["aggregate"])
                if (not group or group.metadata.mission_id != invocation.mission_id
                        or group.metadata.tool_id != "group_data" or group.metadata.status != "succeeded"
                        or group.metadata.validated_arguments != expected):
                    raise WorkspaceError("Invalid chart evidence.")
                sources.append(group.result_id)
                chart_rows = group.data["rows"]
            if invocation.tool_id == "generate_pdf_report":
                if arguments.get("chart_id"):
                    sources.append(arguments["chart_id"])
                for ref in arguments["result_ids"]:
                    prior_result = self.results.get(ref)
                    if not prior_result or prior_result.metadata.mission_id != invocation.mission_id or prior_result.metadata.status.value != "succeeded":
                        raise WorkspaceError("Invalid report source.")
                    sources.append(ref)
            identity=self._identity(invocation,arguments)
            with self._lock:
                prior=self._invocations.get(invocation.invocation_id)
                if prior:
                    if prior[0] != identity: raise PermissionError("Invocation identifier reuse conflicts with trusted context.")
                    if prior[1] is None: raise RuntimeError("Invocation already in progress.")
                    return prior[1]
                self._invocations[invocation.invocation_id]=(identity,None); reserved=True
            with self.workspace.lock:
                budget=self.workspace.budgets[invocation.mission_id]; task=budget["tasks"][task_scope]
                if budget["executions"]>=self.workspace.settings.max_mission_tool_calls: raise ResourceError("mission_tool_budget_exhausted")
                if task["executions"]>=self.workspace.settings.max_task_tool_calls: raise ResourceError("task_tool_budget_exhausted")
                budget["executions"]+=1; task["executions"]+=1
            self.calls[invocation.mission_id]=self.calls.get(invocation.mission_id,0)+1
            self.workspace.begin_invocation(invocation.invocation_id,invocation.mission_id,invocation.tool_id,sources)
            if notify:
                notify("tool_authorized")
                notify("tool_started")
            handler_args = arguments if chart_rows is None else {**arguments, "_verified_rows": chart_rows}
            data,artifacts=spec.handler(self.workspace,invocation.mission_id,handler_args)
            try: data=spec.output_model.model_validate(data).model_dump(mode="json")
            except ValidationError as exc: raise OutputValidationFailure() from exc
            if len(json.dumps(data,default=str).encode())>self.workspace.settings.max_tool_result_bytes: raise ResourceError("tool_result_limit_exceeded")
            with self._lock:
                control=self.workspace.controls.get(invocation.mission_id,{})
                if control.get("cancelled"): raise ResourceError("cancelled")
                if control.get("deadline") is not None and time.monotonic()>=control["deadline"]: raise ResourceError("mission_deadline_exceeded")
                if time.monotonic()>=tool_deadline: raise ResourceError("tool_deadline_exceeded")
                # Staged artifacts cannot resolve publicly until every result gate passes.
                if any(item.invocation_id != invocation.invocation_id for item in artifacts): raise OutputValidationFailure()
                artifacts=self.workspace.publish_invocation(invocation.invocation_id)
                status=ToolExecutionStatus.SUCCEEDED
                return register()
        except ResourceError as exc: data={}; artifacts=[]; error=ToolError(code=exc.code,message=("Use read_pdf for PDF, read_text for text or Markdown, and dataset tools only for CSV."
                if exc.code == "incompatible_file_type" else "Tool execution rejected by trusted resource controls.")); status=ToolExecutionStatus.FAILED if exc.code in {"cancelled","mission_deadline_exceeded","tool_deadline_exceeded"} else ToolExecutionStatus.REJECTED
        except KeyError: error=ToolError(code="unknown_tool",message="Unknown tool identifier.")
        except PermissionError as exc:error=ToolError(code="unauthorized_tool",message=str(exc))
        except ValidationError: error=ToolError(code="invalid_arguments",message="Tool arguments failed schema validation.")
        except InputIntegrityError as exc:error=ToolError(code="input_integrity_failed",message=str(exc)); status=ToolExecutionStatus.FAILED
        except ArtifactIntegrityError as exc:error=ToolError(code="artifact_integrity_failed",message=str(exc)); status=ToolExecutionStatus.FAILED
        except OutputValidationFailure:
            self.workspace.discard_invocation(invocation.invocation_id); artifacts=[]; data={}; error=ToolError(code="invalid_output",message="Tool handler output failed schema validation."); status=ToolExecutionStatus.FAILED
        except WorkspaceError as exc:error=ToolError(code="invalid_file_reference",message=str(exc)); status=ToolExecutionStatus.REJECTED
        except Exception as exc:error=ToolError(code="tool_execution_failed",message="Operation failed. Check file format, column and arguments."); status=ToolExecutionStatus.FAILED
        finally:
            if status != ToolExecutionStatus.SUCCEEDED and reserved: self.workspace.discard_invocation(invocation.invocation_id); artifacts=[]
            if reserved: self.workspace.end_invocation(invocation.invocation_id)
        return register()
