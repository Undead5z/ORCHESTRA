"""Mission-contained files with checksum integrity and atomic artifact publication.

This is an in-memory authority.  Rename and registry mutation are not a durable transaction.
"""
from __future__ import annotations
import hashlib, os, shutil, stat, threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from app.core.config import Settings, get_settings
from app.schemas.tools import ArtifactReference, InputReference

_MAX_BYTES=20*1024*1024
_ALLOWED={".csv",".txt",".md",".pdf",".json"}
class WorkspaceError(ValueError): pass
class InputIntegrityError(WorkspaceError): pass
class ArtifactIntegrityError(WorkspaceError): pass

class WorkspaceService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings=settings or get_settings(); self.root=self.settings.missions_dir.resolve()
        self.files: dict[str, tuple[str, Path]]={}
        self.inputs: dict[str, InputReference]={}
        self.artifacts: dict[str, ArtifactReference]={}
        self._context: dict[str, dict]={}; self.budgets: dict[str,dict]={}; self.controls: dict[str,dict]={}; self.invocations: dict[str,tuple[str,object|None]]={}; self.lock=threading.RLock()

    @staticmethod
    def _sha256(path:Path)->str:
        digest=hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda:stream.read(1024*1024),b""): digest.update(block)
        return digest.hexdigest()

    def _root(self, mission_id:str)->Path:
        if not mission_id or Path(mission_id).name != mission_id: raise WorkspaceError("Invalid mission reference.")
        root=(self.root/mission_id).resolve()
        if root.parent != self.root.resolve(): raise WorkspaceError("Workspace escape denied.")
        return root

    def _contained(self, root:Path, path:Path, *, exists:bool=True)->Path:
        try: real=path.resolve(strict=exists)
        except FileNotFoundError: raise WorkspaceError("Workspace file missing.")
        if real != root and root not in real.parents: raise WorkspaceError("Workspace escape denied.")
        # Refuse symlinks/reparse-points in an authoritative workspace path.
        current=root
        for part in real.relative_to(root).parts:
            current=current/part
            if current.is_symlink() or (current.exists() and getattr(current.stat(),"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)):
                raise WorkspaceError("Unsafe workspace link denied.")
        return real

    def create(self, mission_id: str) -> Path:
        root=self._root(mission_id)
        for name in ("inputs","intermediate","outputs","temporary"): (root/name).mkdir(parents=True, exist_ok=True)
        return root

    def import_input(self, mission_id: str, source: Path) -> str:
        source=Path(source)
        if source.is_absolute() is False: source=source.resolve()
        source=source.resolve(strict=True)
        if not source.is_file() or source.suffix.lower() not in _ALLOWED or source.stat().st_size > self.settings.max_input_file_size_mb*1024*1024: raise WorkspaceError("Invalid or oversized input file.")
        root=self.create(mission_id)
        existing=[value for value in self.inputs.values() if value.mission_id==mission_id]
        if len(existing)>=self.settings.max_mission_input_files: raise WorkspaceError("mission_input_count_exceeded")
        if sum(value.size_bytes for value in existing)+source.stat().st_size > self.settings.max_mission_input_size_mb*1024*1024: raise WorkspaceError("mission_input_size_exceeded")
        target=root/"inputs"/f"{uuid4().hex}_{source.name}"
        shutil.copyfile(source,target)
        target=self._contained(root,target)
        if target.stat().st_size > self.settings.max_input_file_size_mb*1024*1024 or sum(value.size_bytes for value in existing)+target.stat().st_size > self.settings.max_mission_input_size_mb*1024*1024: target.unlink(missing_ok=True); raise WorkspaceError("mission_input_size_exceeded")
        file_id=f"file_{uuid4().hex}"
        meta=InputReference(file_id=file_id,mission_id=mission_id,filename=source.name,media_type=source.suffix.lower(),size_bytes=target.stat().st_size,sha256=self._sha256(target),imported_at=datetime.now(timezone.utc))
        self.files[file_id]=(mission_id,target); self.inputs[file_id]=meta
        return file_id

    def resolve(self, mission_id: str, file_id: str) -> Path:
        try: owner,path=self.files[file_id]
        except KeyError as exc: raise WorkspaceError("Unknown approved file reference.") from exc
        if owner != mission_id: raise WorkspaceError("Cross-mission file access denied.")
        root=self.create(mission_id); real=self._contained(root,path)
        if file_id in self.inputs:
            meta=self.inputs[file_id]
            if real.stat().st_size != meta.size_bytes or self._sha256(real) != meta.sha256: raise InputIntegrityError("Registered input integrity check failed.")
        if file_id in self.artifacts: self.verify_artifact(mission_id,file_id)
        return real

    def set_mission_control(self, mission_id:str, *, cancelled:bool=False, deadline_monotonic:float|None=None)->None:
        self.controls[mission_id]={"cancelled":cancelled,"deadline":deadline_monotonic}

    def consume_tool_iteration(self, mission_id:str, task_id:str|None=None)->None:
        with self.lock:
            budget=self.budgets.setdefault(mission_id,{"attempts":0,"executions":0,"tasks":{},"iterations":0})
            task=budget["tasks"].setdefault(task_id or "lifecycle",{"attempts":0,"executions":0,"iterations":0})
            if budget["iterations"]>=self.settings.max_agent_tool_iterations:
                raise WorkspaceError("tool_iteration_budget_exhausted")
            budget["iterations"]+=1; task["iterations"]=task.get("iterations",0)+1

    def begin_invocation(self, invocation_id:str, mission_id:str, tool_id:str, source_refs:list[str])->None:
        self._context[invocation_id]={"mission_id":mission_id,"tool_id":tool_id,"source_refs":list(source_refs),"artifacts":[]}
    def end_invocation(self, invocation_id:str)->None: self._context.pop(invocation_id,None)

    def _validate_structure(self,path:Path,media_type:str)->None:
        head=path.read_bytes()[:16]
        suffix=path.suffix.lower()
        if media_type=="image/png" and not head.startswith(b"\x89PNG\r\n\x1a\n"): raise WorkspaceError("Invalid PNG artifact.")
        if media_type=="application/pdf" and not head.startswith(b"%PDF"): raise WorkspaceError("Invalid PDF artifact.")
        if media_type=="application/json":
            import json; json.loads(path.read_text(encoding="utf-8"))
        if not path.stat().st_size: raise WorkspaceError("Invalid empty artifact.")

    def write_output(self, mission_id: str, filename: str, content: bytes, media_type: str) -> ArtifactReference:
        if Path(filename).name != filename or not content or len(content)>self.settings.max_artifact_size_mb*1024*1024: raise WorkspaceError("Invalid output artifact.")
        root=self.create(mission_id)
        existing=[value for value in self.artifacts.values() if value.mission_id==mission_id]
        if len(existing)>=self.settings.max_mission_artifacts: raise WorkspaceError("artifact_count_exceeded")
        if sum(value.size_bytes for value in existing)+len(content)>self.settings.max_mission_output_size_mb*1024*1024: raise WorkspaceError("mission_output_size_exceeded")
        invocation_id=next((key for key,value in self._context.items() if value["mission_id"]==mission_id),None)
        if not invocation_id: raise WorkspaceError("Output requires trusted invocation context.")
        temporary=root/"temporary"/f"{invocation_id}_{uuid4().hex}.part"; final=root/"outputs"/f"{uuid4().hex}_{filename}"
        try:
            temporary.write_bytes(content); self._contained(root,temporary); self._validate_structure(temporary,media_type)
            checksum=self._sha256(temporary); size=temporary.stat().st_size
            context=self._context[invocation_id]
            artifact=ArtifactReference(artifact_id=f"artifact_{uuid4().hex}",mission_id=mission_id,filename=final.name,media_type=media_type,size_bytes=size,sha256=checksum,created_at=datetime.now(timezone.utc),invocation_id=invocation_id,tool_id=context["tool_id"],source_refs=context["source_refs"],validation_status="staged",path=str(temporary))
            context["artifacts"].append(artifact)
            return artifact.model_copy(update={"path":None})
        except Exception:
            temporary.unlink(missing_ok=True); final.unlink(missing_ok=True); raise

    def publish_invocation(self, invocation_id:str)->list[ArtifactReference]:
        context=self._context.get(invocation_id)
        if not context: raise WorkspaceError("Unknown trusted invocation context.")
        root=self.create(context["mission_id"]); published=[]
        with self.lock:
            existing=[item for item in self.artifacts.values() if item.mission_id==context["mission_id"]]
            staged=context["artifacts"]
            if len(existing)+len(staged)>self.settings.max_mission_artifacts: raise WorkspaceError("artifact_count_exceeded")
            if sum(item.size_bytes for item in existing)+sum(item.size_bytes for item in staged)>self.settings.max_mission_output_size_mb*1024*1024: raise WorkspaceError("mission_output_size_exceeded")
            # Check the entire batch before any registry entry is visible.
            for staged_artifact in staged:
                temporary=Path(staged_artifact.path or "")
                if not temporary.exists() or self._sha256(temporary)!=staged_artifact.sha256:
                    raise WorkspaceError("Staged artifact integrity check failed.")
                self._validate_structure(temporary,staged_artifact.media_type)
            for staged_artifact in staged:
                temporary=Path(staged_artifact.path or "")
                final=root/"outputs"/staged_artifact.filename; os.replace(temporary,final); final=self._contained(root,final)
                artifact=staged_artifact.model_copy(update={"validation_status":"published","path":str(final)})
                self.artifacts[artifact.artifact_id]=artifact; self.files[artifact.artifact_id]=(artifact.mission_id,final); published.append(artifact)
            context["artifacts"]=published
        return [item.model_copy(update={"path":None}) for item in published]

    def verify_artifact(self, mission_id:str, artifact_id:str)->ArtifactReference:
        try: artifact=self.artifacts[artifact_id]
        except KeyError as exc: raise WorkspaceError("Unknown registered artifact.") from exc
        if artifact.mission_id != mission_id: raise WorkspaceError("Cross-mission artifact access denied.")
        path=self._contained(self.create(mission_id),self.files[artifact_id][1])
        if path.stat().st_size != artifact.size_bytes or self._sha256(path) != artifact.sha256: raise ArtifactIntegrityError("Registered artifact integrity check failed.")
        self._validate_structure(path,artifact.media_type)
        return artifact

    def discard_invocation(self, invocation_id:str)->None:
        context=self._context.get(invocation_id)
        if context: self.discard_artifacts(context["artifacts"])

    def discard_artifacts(self, artifacts:list[ArtifactReference])->None:
        for artifact in artifacts:
            stored=self.artifacts.pop(artifact.artifact_id,None); entry=self.files.pop(artifact.artifact_id,None)
            if entry and stored and entry[0]==stored.mission_id: entry[1].unlink(missing_ok=True)
            elif artifact.path: Path(artifact.path).unlink(missing_ok=True)
