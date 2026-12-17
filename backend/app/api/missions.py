"""Single-process local demo API. Use one Uvicorn worker."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import RLock

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.missions import MissionResult, MissionSummary, RuntimeTask
from app.schemas.events import MissionEvent
from app.services.mission_service import MissionService

router = APIRouter(prefix="/missions", tags=["missions"])


class Create(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True,str_strip_whitespace=True)
    objective: str = Field(min_length=1,max_length=6000)
    text: str | None = Field(default=None,min_length=1,max_length=12000)
    pdf_report: bool = False
    comparison_chart: bool = False


class Upload(BaseModel):
    file_id: str
    filename: str
    media_type: str
    size_bytes: int
    sha256: str


class Artifact(BaseModel):
    artifact_id: str
    filename: str
    media_type: str
    size_bytes: int
    sha256: str
    invocation_id: str
    tool_id: str
    source_refs: list[str]


class Runner:
    def __init__(self,service: MissionService):
        self.service=service
        self.lock=RLock()
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.active=None

    def get(self,mid):
        try:
            return self.service._get(mid)
        except KeyError:
            raise HTTPException(404,"Unknown mission")

    def execute(self,mid):
        try:
            self.service.execute(mid)
        except Exception:
            self.get(mid).fail("execution_error","Mission execution failed.")
        finally:
            with self.lock:
                self.active=None


@router.post("",status_code=201)
def create(request: Request, body: Create) -> MissionSummary:
    runner=request.app.state.runner
    with runner.lock:
        data=body.model_dump()
        text=data.pop("text")
        if text:
            data["source_excerpts"]=[dict(source_id="supplied_text",content=text)]
        data["pdf_report"] |= bool(re.search(r"\b(pdf report|downloadable (?:pdf|report)|(?:generate|create|write|produce|prepare) (?:a )?(?:structured )?report)\b",body.objective,re.I))
        data["comparison_chart"] |= "comparison chart" in body.objective.lower()
        mid=runner.service.create(data)
        return runner.service.result(mid).summary


@router.get("")
def history(request: Request) -> list[MissionSummary]:
    runner=request.app.state.runner
    with runner.lock:
        return [runner.service.result(mid).summary for mid in reversed(runner.service._missions)]


@router.get("/{mid}")
def status(request: Request,mid: str) -> MissionSummary:
    runner=request.app.state.runner
    runner.get(mid)
    return runner.service.result(mid).summary


@router.post("/{mid}/inputs",status_code=201)
async def upload(request: Request,mid: str,filename: str) -> Upload:
    runner=request.app.state.runner
    runner.get(mid)
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_. -]{0,95}\.(csv|txt|md|pdf)",filename,re.I):
        raise HTTPException(422,"Use a simple CSV, PDF, TXT or Markdown filename")
    settings=runner.service.settings
    with TemporaryDirectory(dir=settings.uploads_dir) as folder:
        path=Path(folder)/("input_"+filename)
        with path.open("xb") as stream:
            async for chunk in request.stream():
                if stream.tell()+len(chunk)>settings.max_input_file_size_mb*1024*1024:
                    raise HTTPException(413,"Input too large")
                stream.write(chunk)
        with runner.lock:
            if runner.active==mid or runner.get(mid).status!="created":
                raise HTTPException(409,"Inputs frozen")
            try:
                key=runner.service.import_input(mid,path)
            except (ValueError,OSError):
                raise HTTPException(422,"Input rejected")
            return Upload(**runner.get(mid).inputs[key])


@router.post("/{mid}/start",status_code=202)
def start(request: Request,mid: str) -> MissionSummary:
    runner=request.app.state.runner
    with runner.lock:
        r=runner.get(mid)
        if runner.active or r.status!="created":
            raise HTTPException(409,"Runner busy or mission already started")
        if runner.service.settings.llm_provider!="ollama":
            raise HTTPException(503,"Local Ollama required")
        if re.search(r"\b(shell|powershell|cmd\.exe|bash|execute code)\b|[a-z]:[\\/]|/etc/|\.\.[\\/]",r.definition.input.objective,re.I):
            r.fail("unsupported","Shell and host filesystem access are unavailable.")
        else:
            runner.active=mid
            runner.pool.submit(runner.execute,mid)
        return status(request,mid)


@router.post("/{mid}/cancel",status_code=202)
def cancel(request: Request,mid: str) -> MissionSummary:
    runner=request.app.state.runner
    with runner.lock:
        r=runner.get(mid)
        if r.status in {"completed","partially_completed","failed","cancelled","awaiting_tools","needs_clarification"}:
            raise HTTPException(409,"Mission already finished")
        runner.service.cancel(mid)
        if runner.active!=mid:
            runner.service.nodes._cancel(r)
        return status(request,mid)


@router.get("/{mid}/tasks")
def tasks(request: Request,mid: str) -> list[RuntimeTask]:
    return list(request.app.state.runner.get(mid).tasks.values())


@router.get("/{mid}/events")
def events(request: Request,mid: str) -> list[MissionEvent]:
    return list(request.app.state.runner.get(mid).events)


@router.get("/{mid}/result")
def result(request: Request,mid: str) -> MissionResult:
    runner=request.app.state.runner
    runner.get(mid)
    return runner.service.result(mid)


@router.get("/{mid}/artifacts")
def artifacts(request: Request,mid: str) -> list[Artifact]:
    runner=request.app.state.runner
    r=runner.get(mid)
    if r.status not in {"completed","partially_completed"}:
        return []
    try:
        return [Artifact(**runner.service.workspace.verify_artifact(mid,key).model_dump())
                for key in (r.report or {}).get("artifact_references",[])]
    except (ValueError,OSError):
        raise HTTPException(409,"Artifact integrity check failed")


@router.get("/{mid}/artifacts/{key}")
def download(request: Request,mid: str,key: str) -> Response:
    import hashlib
    for a in artifacts(request,mid):
        if a.artifact_id==key:
            data=request.app.state.runner.service.workspace.resolve(mid,key).read_bytes()
            if hashlib.sha256(data).hexdigest()!=a.sha256:
                raise HTTPException(409,"Artifact integrity check failed")
            return Response(data,media_type=a.media_type,headers={"Content-Disposition":f'attachment; filename="{a.filename}"'})
    raise HTTPException(404,"Unknown mission artifact")
