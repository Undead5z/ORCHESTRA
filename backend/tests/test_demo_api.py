import time
import fitz
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.core.config import Settings
from test_phase42_graph import Provider


@pytest.mark.parametrize("cancel",[False,True])
def test_mission_api(tmp_path,cancel):
    from threading import Event
    provider=Provider(tmp_path,"aggregate")
    app=create_app(Settings(llm_provider="ollama"))
    gate=Event()
    complete=provider.complete
    def wait(**kw):
        from dataclasses import replace
        import json
        gate.wait(5)
        response=complete(**kw)
        data=json.loads(response.content)
        if "planned_tasks" in data:
            data["planned_tasks"][0]["expected_output"]="Provide insights on total revenue, revenue by units"
        return replace(response,content=json.dumps(data))
    provider.complete=wait
    with TestClient(app) as c:
        runner=app.state.runner
        runner.service.registry=runner.service.nodes.registry=provider.service.registry
        runner.service.workspace.root=tmp_path/"api"
        url="/api/missions"
        mid=c.post(url,json=dict(objective=provider.goal,pdf_report=True,comparison_chart=True)).json()["mission_id"]
        path=url+"/"+mid
        assert c.get(url+"/bad").status_code==404
        assert c.post(path+"/inputs?filename=../bad.csv",content=b"x").status_code==422
        res=c.post(path+"/inputs?filename=data.csv",content=(tmp_path/"sales.csv").read_bytes())
        assert res.status_code==201,res.text
        provider.file=res.json()["file_id"]
        assert c.post(path+"/start").status_code==202
        assert c.post(path+"/start").status_code==409
        assert c.get(path).status_code==200
        if cancel:
            assert c.post(path+"/cancel").status_code==202
        gate.set()
        for _ in range(300):
            if not runner.active: break
            time.sleep(.02)
        result=c.get(path+"/result").json()
        assert result["status"]==("cancelled" if cancel else "completed"),result.get("failure")
        assert c.get(path+"/events").json()
        if cancel: return
        assert c.get(path+"/tasks").json()[0]["status"]=="completed"
        other=c.post(url,json={"objective":"execute shell"}).json()["mission_id"]
        assert c.post(url+"/"+other+"/start").json()["status"]=="failed"
        assert len(c.get(url).json())==2
        files=c.get(path+"/artifacts").json()
        assert len(files)==2
        key=files[-1]["artifact_id"]
        assert c.get(url+"/"+other+"/artifacts/"+key).status_code==404
        with fitz.open(stream=c.get(path+"/artifacts/"+key).content,filetype="pdf") as doc:
            assert "23.00" in "".join(page.get_text() for page in doc)
            assert any(page.get_images() for page in doc)
        assert c.get(url,headers={"Origin":"http://localhost:5173"}).headers["access-control-allow-origin"]=="http://localhost:5173"


def test_cosmetic_review(tmp_path):
    from dataclasses import replace
    import json
    p=Provider(tmp_path,"aggregate")
    orig=p.complete
    def review(**kw):
        response=orig(**kw)
        data=json.loads(response.content)
        if "review_summary" in data:
            data.update(verdict="revision_required",issues=[dict(issue_id="i",severity="low",category="formatting",description="Spacing",required_correction="Trim")])
        return replace(response,content=json.dumps(data))
    p.complete=review
    out=p.run()
    assert out.status=="completed" and "Spacing" in out.summary.limitations


@pytest.mark.parametrize("case",["txt","md","pdf"])
def test_document_pdf_delivery(tmp_path,case):
    p=Provider(tmp_path,case)
    p.runtime.definition.input.pdf_report=True
    out=p.run()
    assert out.status=="completed"
    key=out.report["artifact_references"][-1]
    artifact=p.service.workspace.verify_artifact(p.mid,key)
    assert artifact.media_type=="application/pdf"
    assert set(out.tasks[0].evidence_references)<=set(artifact.source_refs)
    with fitz.open(p.service.workspace.resolve(p.mid,key)) as doc:
        content=" ".join(page.get_text() for page in doc)
        assert ("Delta 42" if case=="pdf" else "Blue heron 128") in content
