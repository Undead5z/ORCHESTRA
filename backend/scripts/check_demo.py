"""Bounded integration through ASGI using the real local model."""
import sys
import time
import json
from pathlib import Path
import fitz
from check_agent_tool_loop import (ROOT, LiveClient, OBJECTIVES, TestClient, app,
                                   get_settings, create_builtin_registry, validate)


class DemoClient(LiveClient):
    baseline = 54
    ceiling = 74


def run(name):
    settings=get_settings()
    remaining=DemoClient.ceiling-len(list(ROOT.glob("request-*.slot")))
    if remaining<6 or settings.llm_provider!="ollama" or settings.default_model!="qwen2.5:7b":
        return 2
    llm=DemoClient(settings,request_budget=min(7,remaining))
    registry=create_builtin_registry(settings,llm)
    if any(a.configuration.model!=settings.default_model for a in registry.list()):
        return 2
    with TestClient(app) as client:
        service=app.state.runner.service
        service.registry=service.nodes.registry=registry
        for route in ["/api/health","/api/health/llm"]:
            res=client.get(route)
            print(route,res.status_code,res.json()["status"],flush=True)
            if res.status_code!=200 or not res.json().get("configured",True):
                return 2
        base="/api/missions"
        body=dict(objective=OBJECTIVES[name],pdf_report=True,comparison_chart=name=="dataset")
        mid=client.post(base,json=body).json()["mission_id"]
        path=base+"/"+mid
        source=ROOT/("sales.csv" if name=="dataset" else "findings.pdf")
        key=client.post(path+"/inputs",params={"filename":source.name},content=source.read_bytes()).json()["file_id"]
        start=time.monotonic()
        assert client.post(path+"/start").status_code==202
        while app.state.runner.active:
            time.sleep(.5)
            client.get(path)
        r=service._missions[mid]
        out=client.get(path+"/result").json()
        files=client.get(path+"/artifacts").json()
        evidence=dict(request=body,plan=r.plan,decisions=r.decisions,results=r.tool_results,
                      critic=r.critic,verification=r.verification,output=out,files=files,
                      requests=llm.requests_made,elapsed=time.monotonic()-start,passed=False)
        target=ROOT/f"demo-{name}-{mid}.json"
        target.write_text(json.dumps(evidence,indent=2))
        print(target,out["status"],out["metrics"],flush=True)
        if out["status"] not in {"completed","partially_completed"} or not validate(name,r,key):
            return 1
        for item in files:
            data=client.get(path+"/artifacts/"+item["artifact_id"])
            data.raise_for_status()
            suffix=Path(item["filename"]).suffix
            (ROOT/f"{name}-{mid}{suffix}").write_bytes(data.content)
            if suffix==".pdf":
                with fitz.open(stream=data.content,filetype="pdf") as doc:
                    text=" ".join(" ".join(p.get_text() for p in doc).split())
                    if name=="dataset":
                        assert "272,500" in text and "Laptop" in text and any(p.get_images() for p in doc)
                    else:
                        assert "Orchid recorded 42" in text and "Cedar recorded 76" in text
        assert len(files)==(2 if name=="dataset" else 1)
        evidence["delivery_verified"]=True
        evidence["passed"]=out["status"]=="completed"
        target.write_text(json.dumps(evidence,indent=2))
        return 0 if evidence["passed"] else 1


if __name__=="__main__":
    sys.exit(run(sys.argv[1]))
