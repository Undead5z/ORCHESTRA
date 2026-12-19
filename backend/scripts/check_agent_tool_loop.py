"""Sequential local acceptance. Atomic request slots survive separate runs."""
import argparse
import atexit
import json
import re
import sys
import time
import shutil
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reportlab.pdfgen.canvas import Canvas
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.core.llm import LLMClient, LLMRequestBudgetError, request_meter
from app.services.mission_service import MissionService
from app.agents.registry import create_builtin_registry

ROOT = Path(__file__).resolve().parents[2] / "storage" / "phase42-runs" / f"run-{uuid.uuid4().hex}"
# This script owns only its unique run directory; it never consumes or requires
# reservations from another live-validation run.
PREVIOUS = 24
ADDITIONAL = 20
CAP = PREVIOUS + ADDITIONAL
PDF_BASELINE = 48
PDF_CEILING = 56
atexit.register(lambda: shutil.rmtree(ROOT, ignore_errors=True))
OBJECTIVES = dict(
    dataset="Inspect the supplied sales dataset, calculate total revenue, determine revenue by product and identify the highest-revenue product using actual tool results.",
    document="Read the supplied PDF, identify the key findings and provide an accurate structured summary with source and page references.",
)


class LiveClient(LLMClient):
    baseline = PREVIOUS
    ceiling = CAP
    def _consume_request_budget(self):
        meter = request_meter.get()
        if self.requests_made >= self._request_budget:
            raise LLMRequestBudgetError("Scenario allowance exhausted")
        if any(not (ROOT/f"request-{i:02}.slot").is_file() for i in range(1, self.baseline+1)):
            raise LLMRequestBudgetError("Prior reservations missing")
        for i in range(self.baseline+1,self.ceiling+1):
            slot = ROOT/f"request-{i:02}.slot"
            try:
                slot.touch(exist_ok=False)
            except FileExistsError:
                continue
            try:
                super()._consume_request_budget()
            except LLMRequestBudgetError:
                slot.unlink()
                raise
            slot.write_text(meter.runtime.definition.mission_id)
            return
        raise LLMRequestBudgetError("Aggregate allocation exhausted")


class PDFClosureClient(LiveClient):
    baseline = PDF_BASELINE
    ceiling = PDF_CEILING


def fixture(name):
    if name=="dataset":
        path=ROOT/"sales.csv"
        path.write_text("""product,month,units,revenue
Laptop,January,2,100000
Mouse,January,10,5000
Keyboard,January,5,7500
Laptop,February,3,150000
Mouse,February,8,4000
Keyboard,February,4,6000
""")
    else:
        path=ROOT/"findings.pdf"
        if path.exists():
            return path
        c=Canvas(str(path))
        for line in ["Orchid recorded 42 deliveries.", "Cedar recorded 76 deliveries."]:
            c.drawString(50,700,line)
            c.showPage()
        c.save()
    return path


def validate(name,r,key):
    accepted = {ref for t in r.tasks.values() for ref in t.evidence_references}
    returned = {ref for e in r.events if e.event_type=="observation_supplied" for ref in e.metadata["results"]}
    records = [x for x in r.tool_results if x["metadata"]["status"]=="succeeded"
               and key in x["metadata"]["input_references"] and x["result_id"] in returned]
    findings = " ".join(t.output.get("interpretation") or "" for t in r.tasks.values() if t.output)
    if not r.plan or not accepted or not accepted <= returned or not records:
        return False
    if name=="document":
        pages = {p["page"]:p["text"] for x in records if x["metadata"]["tool_id"]=="read_pdf"
                 and x["metadata"]["agent_role"]=="researcher" and x["result_id"] in accepted for p in x["data"]["pages"]}
        citations = [c for summary in (r.report or {}).get("validated_research", [])
                     for c in summary["findings"] if c["source_id"] == key and c["result_id"] in accepted]
        if not r.critic or not r.verification or not all(
                any(c["page"] == n and phrase in c["finding"] for c in citations)
                for n, phrase in [(1,"Orchid recorded 42 deliveries"),(2,"Cedar recorded 76 deliveries")]):
            return False
        return key in findings and all(word in pages.get(n,"") and number in pages.get(n,"")
            and re.search(rf"(?:page|p)\.?\s*{n}\b[^;]{{0,90}}{word}[^;]{{0,60}}{number}|{word}[^;]{{0,60}}{number}[^;]{{0,90}}(?:page|p)\.?\s*{n}\b",findings,re.I)
            for n,word,number in [(1,"Orchid","42"),(2,"Cedar","76")])
    inspections = [x["data"] for x in records if x["metadata"]["tool_id"]=="inspect_csv"]
    totals = [x["data"]["sum"] for x in records if x["metadata"]["tool_id"]=="calculate_statistics"
              and x["data"]["column"]=="revenue" and x["result_id"] in accepted]
    groups = [{row["product"]:row["revenue"] for row in x["data"]["rows"]} for x in records
              if x["metadata"]["tool_id"]=="group_data" and x["result_id"] in accepted
              and x["metadata"]["validated_arguments"]["group_by"]==["product"]
              and x["metadata"]["validated_arguments"]["column"]=="revenue" and x["data"]["operation"]=="sum"]
    return (any(d["rows"]==6 and len(d["columns"])==4 and sum(row["units"] for row in d["sample"])==32 for d in inspections)
            and 272500 in totals and {"Laptop":250000,"Mouse":9000,"Keyboard":13500} in groups
            and "Laptop" in findings and "272500" in findings.replace(",",""))


def save_trace(name,mid,r,out,service,start,validation_error,passed,llm):
    evidence=dict(exit_code=0 if passed else 1,objective=OBJECTIVES[name],files=r.inputs,available_capabilities=service.nodes.context.manager_input(r).worker_tools,
                  accepted_tasks=[t.definition.model_dump(mode='json') for t in r.tasks.values()],plan=r.plan,decisions=r.decisions,
                  critic=r.critic,verification=r.verification,results=r.tool_results,output=out.model_dump(mode="json"),budget=service.workspace.budgets.get(mid),
                  elapsed=time.monotonic()-start,validation_error=validation_error,passed=passed,requests=llm.requests_made,
                  limitations=["Supplied evidence only","Cooperative deadlines"])
    path=ROOT/f"{name}-{mid}.json"
    path.write_text(json.dumps(evidence,indent=2),encoding="utf8")
    return path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("scenario",choices=[*OBJECTIVES,"both"])
    parser.add_argument("--limit",type=int,choices=range(1,ADDITIONAL+1),default=10)
    args=parser.parse_args()
    settings=get_settings()
    if settings.llm_provider!="ollama" or settings.ollama_model!="qwen2.5:7b" or settings.ollama_base_url.host not in {"localhost","127.0.0.1","[::1]"}:
        return 2
    with TestClient(app) as client:
        for route in ("/api/health","/api/health/llm"):
            response=client.get(route)
            print(route,response.status_code,response.json().get("status"),flush=True)
            if response.status_code!=200 or not response.json().get("configured",True):
                return 2
    ROOT.mkdir(parents=True,exist_ok=True)
    # Acquire only this run's synthetic prior allocation; no shared phase42
    # reservations are read or modified.
    for i in range(1, PDF_BASELINE + 1):
        (ROOT / f"request-{i:02}.slot").write_text("owned-by-this-test")
    success=True
    for name in OBJECTIVES if args.scenario=="both" else [args.scenario]:
        if name != "document":
            parser.error("Current allocation is exclusively for document verification.")
        remaining = PDF_CEILING - len(list(ROOT.glob("request-*.slot")))
        if min(args.limit, remaining) < 6:
            return 2
        llm=PDFClosureClient(settings,request_budget=min(args.limit, remaining))
        registry=create_builtin_registry(settings,llm)
        if any(agent.configuration.model!=settings.ollama_model for agent in registry.list()):
            print("Unexpected role override")
            return 2
        service=MissionService(settings=settings,registry=registry)
        mid=service.create(dict(objective=OBJECTIVES[name],configuration=dict(budget=dict(
            max_tasks=1,max_generation_requests=args.limit,max_total_tokens=settings.max_mission_total_tokens,
            timeout_seconds=settings.mission_timeout_seconds))))
        key=service.import_input(mid,fixture(name))
        start=time.monotonic()
        r=service._missions[mid]
        validation_error = None
        try:
            out=service.execute(mid)
            passed = out.status=="completed" and validate(name,r,key)
        except Exception as exc:
            passed = False
            validation_error = type(exc).__name__
            out=service.result(mid)
        path=save_trace(name,mid,r,out,service,start,validation_error,passed,llm)
        print(path,passed,out.status.value,out.metrics,flush=True)
        success &= passed
        if any(e.metadata.get("code") in {"authentication","rate_limit","quota"} for e in r.events):
            return 2
    return int(not success)


if __name__=="__main__":
    sys.exit(main())
