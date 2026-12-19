"""Deterministic registered handlers for approved mission files only."""
from __future__ import annotations
import io, json, math
from pathlib import Path
import fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from app.services.workspace_service import WorkspaceService

def _csv(ws,mission,args):
    path=ws.resolve(mission,args["file_id"])
    if path.suffix.lower() != ".csv": raise ValueError("CSV input required.")
    frame=pd.read_csv(path)
    if len(frame)>ws.settings.max_csv_rows: raise ValueError("csv_row_limit_exceeded")
    if len(frame.columns)>ws.settings.max_csv_columns: raise ValueError("csv_column_limit_exceeded")
    return frame,path

def list_input_files(ws,mission,args):
    root=ws.create(mission)/"inputs"; items=[]
    for fid,(owner,path) in ws.files.items():
        if owner==mission and path.parent==root: items.append({"file_id":fid,"name":path.name,"size_bytes":path.stat().st_size,"suffix":path.suffix.lower()})
    return {"files":items},[]
def inspect_file(ws,mission,args):
    path=ws.resolve(mission,args["file_id"]); data={"file_id":args["file_id"],"size_bytes":path.stat().st_size,"format":path.suffix.lower(),"valid":True}
    if path.suffix.lower()==".pdf":
        with fitz.open(path) as doc:data["page_count"]=doc.page_count
    return data,[]
def read_text(ws,mission,args):
    path=ws.resolve(mission,args["file_id"])
    if path.suffix.lower() not in {".txt",".md"}: raise ValueError("Plain text input required.")
    text=path.read_text(encoding="utf-8",errors="replace"); limit=min(int(args.get("max_chars",30000)),30000)
    limit=min(limit,ws.settings.max_text_extract_chars)
    if len(text)>limit: raise ValueError("text_extraction_limit_exceeded")
    return {"source_id":args["file_id"],"content":text,"characters":len(text)},[]
def read_pdf(ws,mission,args):
    path=ws.resolve(mission,args["file_id"])
    if path.suffix.lower()!=".pdf":raise ValueError("PDF input required.")
    with fitz.open(path) as doc:
        if doc.needs_pass:raise ValueError("Encrypted PDF unsupported.")
        if doc.page_count>ws.settings.max_pdf_pages:raise ValueError("pdf_page_limit_exceeded")
        start=max(0,int(args.get("start_page",1))-1); end=min(doc.page_count,int(args.get("end_page") or doc.page_count))
        if start>=end:raise ValueError("Invalid PDF page range.")
        if end-start>ws.settings.max_pdf_pages: raise ValueError("pdf_extraction_window_exceeded")
        pages=[{"page":i+1,"text":doc.load_page(i).get_text()[:ws.settings.max_text_extract_chars]} for i in range(start,end)]
        partial=end<doc.page_count; continuation=end+1 if partial else None
    if not any(item["text"].strip() for item in pages): raise ValueError("PDF has no usable text layer.")
    return {"source_id":args["file_id"],"pages":pages,"page_count":len(pages),"partial":partial,"continuation_start_page":continuation},[]
def inspect_csv(ws,mission,args):
    frame,path=_csv(ws,mission,args); return {"rows":len(frame),"columns":list(frame.columns),"dtypes":{k:str(v) for k,v in frame.dtypes.items()},"sample":frame.head(10).fillna("").to_dict("records")},[]
def missing(ws,mission,args):
    frame,_=_csv(ws,mission,args); counts=frame.isna().sum(); return {"missing":{k:{"count":int(v),"percent":float(v/len(frame)*100) if len(frame) else 0.0} for k,v in counts.items()}},[]
def clean(ws,mission,args):
    frame,path=_csv(ws,mission,args); original=len(frame); ops=args.get("operations",[])
    for op in ops:
        kind=op.get("operation"); col=op.get("column")
        if kind=="drop_duplicates":frame=frame.drop_duplicates()
        elif kind=="trim" and col in frame: frame[col]=frame[col].astype("string").str.strip()
        elif kind=="drop_missing" and col in frame:frame=frame.dropna(subset=[col])
        elif kind=="fill_constant" and col in frame:frame[col]=frame[col].fillna(op.get("value"))
        elif kind in {"fill_mean","fill_median"} and col in frame:frame[col]=frame[col].fillna(frame[col].mean() if kind=="fill_mean" else frame[col].median())
        else:raise ValueError("Unsupported cleaning operation.")
    artifact=ws.write_output(mission,"cleaned.csv",frame.to_csv(index=False).encode(),"text/csv"); return {"original_rows":original,"result_rows":len(frame),"operations":ops},[artifact]
def stats(ws,mission,args):
    frame,_=_csv(ws,mission,args); col=args["column"]
    if col not in frame or not pd.api.types.is_numeric_dtype(frame[col]):raise ValueError("Numerical column required.")
    series=frame[col].dropna(); return {"column":col,"count":int(series.count()),"sum":float(series.sum()),"mean":float(series.mean()),"median":float(series.median()),"min":float(series.min()),"max":float(series.max()),"std":float(series.std(ddof=0))},[]
def group(ws,mission,args):
    frame,_=_csv(ws,mission,args); keys=args["group_by"]; column=args["column"]; operation=args.get("operation","sum")
    if not set(keys+[column])<=set(frame.columns) or operation not in {"sum","mean","count","min","max"}:raise ValueError("Invalid aggregation.")
    out=frame.groupby(keys,dropna=False)[column].agg(operation).reset_index().sort_values(keys)
    if len(out)>ws.settings.max_tool_result_items: raise ValueError("aggregation_result_limit_exceeded")
    return {"rows":out.to_dict("records"),"operation":operation},[]
def filter_data(ws,mission,args):
    frame,_=_csv(ws,mission,args); col=args["column"]; op=args["operator"]; value=args.get("value")
    if col not in frame:raise ValueError("Unknown filter column.")
    s=frame[col]; masks={"equals":s.eq(value),"not_equals":s.ne(value),"greater_than":s.gt(value),"less_than":s.lt(value),"contains":s.astype(str).str.contains(str(value),regex=False,na=False),"is_null":s.isna(),"is_not_null":s.notna()}
    if op not in masks:raise ValueError("Unsupported filter operator.")
    out=frame[masks[op]]; artifact=ws.write_output(mission,"filtered.csv",out.to_csv(index=False).encode(),"text/csv"); return {"original_rows":len(frame),"matching_rows":len(out),"filter":{"column":col,"operator":op}},[artifact]
def calculate(ws,mission,args):
    values=[float(v) for v in args["values"]]; op=args["operation"]
    if len(values)>1000 or any(abs(v)>1e15 for v in values):raise ValueError("Invalid numerical input.")
    if op=="add": result=sum(values)
    elif op=="multiply":
        result=1
        for value in values:result*=value
    elif op=="average":result=sum(values)/len(values)
    elif op=="percentage_change":
        if len(values)!=2 or values[0]==0:raise ValueError("Invalid percentage-change operands.")
        result=(values[1]-values[0])/values[0]*100
    else:raise ValueError("Unsupported calculation operation.")
    return {"operation":op,"values":values,"result":result},[]
def chart(ws,mission,args):
    frame,_=_csv(ws,mission,args); x=args["x"]; y=args["y"]; kind=args.get("chart_type","bar")
    if len(frame)>ws.settings.max_chart_data_points: raise ValueError("chart_data_limit_exceeded")
    if x not in frame or y not in frame or kind not in {"bar","line","scatter","histogram","pie"}:raise ValueError("Invalid chart arguments.")
    if "_verified_rows" in args:
        frame=pd.DataFrame(args["_verified_rows"])
    elif args.get("aggregate"):
        frame=frame.groupby(x,as_index=False,dropna=False)[y].agg(args["aggregate"])
    fig,ax=plt.subplots(figsize=(8,5));
    if kind=="bar":ax.bar(frame[x].astype(str),frame[y])
    elif kind=="line":ax.plot(frame[x],frame[y])
    elif kind=="scatter":ax.scatter(frame[x],frame[y])
    elif kind=="histogram":ax.hist(frame[y])
    else:
        if (frame[y]<0).any() or frame[y].sum()<=0:raise ValueError("Invalid pie chart values.")
        ax.pie(frame[y],labels=frame[x].astype(str),autopct="%1.1f%%")
    ax.set_title(args.get("title","Chart")); ax.set_xlabel(x); ax.set_ylabel(y); fig.tight_layout(); buffer=io.BytesIO(); fig.savefig(buffer,format="png",dpi=140); plt.close(fig); artifact=ws.write_output(mission,"chart.png",buffer.getvalue(),"image/png"); return {"chart_type":kind,"source_file":args["file_id"]},[artifact]
def pdf_report(ws,mission,args):
    from html import escape
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Image, Spacer
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.colors import HexColor

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=52, rightMargin=52,
                            topMargin=68, bottomMargin=58, title=args["title"])
    def decorate(pdf, document):
        pdf.setFillColor(HexColor("#143354"))
        pdf.rect(0,750,612,42,fill=1,stroke=0)
        pdf.setFillColorRGB(1,1,1)
        pdf.setFont("Helvetica-Bold",10)
        pdf.drawString(52,766,"ORCHESTRA    /    MISSION REPORT")
        pdf.setFillColor(HexColor("#496177"))
        pdf.drawRightString(560,30,f"ORCHESTRA     /     {document.page}")
    def paragraph(text,size=11,color="#253951",bold=False):
        style = ParagraphStyle("body",fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size,leading=size*1.4,textColor=HexColor(color),spaceAfter=9)
        return Paragraph(escape(text).replace("\n","<br/>"),style)
    story=[paragraph(args["title"],22,bold=True)]
    for section in args["sections"]:
        heading,sep,body=section.partition("\n")
        if sep:
            story.append(paragraph(heading,13,"#007A78",True))
        story.append(paragraph(body if sep else heading))
        if heading == "Executive summary" and args.get("comparison_rows"):
            from reportlab.platypus import Table, TableStyle
            story.append(paragraph("Requirements and progress comparison", 13, "#007A78", True))
            table = Table([[paragraph(cell, 9, bold=True) for cell in ("Requirement / source", "Related evidence", "Status")]]
                          + [[paragraph(cell, 9) for cell in row] for row in args["comparison_rows"]],
                          colWidths=[205, 215, 88], repeatRows=1, splitInRow=1)
            table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), HexColor("#DAEEEC")),
                                       ("VALIGN", (0,0), (-1,-1), "TOP"),
                                       ("GRID", (0,0), (-1,-1), 0.4, HexColor("#BCCBD0"))]))
            story.extend([table, Spacer(1, 14)])
    if args.get("chart_id"):
        chart_ref=ws.verify_artifact(mission,args["chart_id"])
        if chart_ref.media_type!="image/png":
            raise ValueError("Expected a validated PNG")
        story.append(Image(str(ws.resolve(mission,args["chart_id"])),width=480,height=300))
    doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
    artifact=ws.write_output(mission,"report.pdf",buf.getvalue(),"application/pdf")
    return {"artifact_created":True,"title":args["title"]},[artifact]
def export_json(ws,mission,args):
    artifact=ws.write_output(mission,"export.json",json.dumps(args["data"],ensure_ascii=False,allow_nan=False).encode(),"application/json");return {"artifact_created":True,"exported":True},[artifact]
def export_markdown(ws,mission,args):
    artifact=ws.write_output(mission,"report.md",str(args["content"]).encode(),"text/markdown");return {"artifact_created":True,"exported":True},[artifact]
def export_csv(ws,mission,args):
    frame,_=_csv(ws,mission,args); frame=frame.map(lambda x:"'"+x if isinstance(x,str) and x.startswith(("=","+","-","@")) else x); artifact=ws.write_output(mission,"export.csv",frame.to_csv(index=False).encode(),"text/csv");return {"artifact_created":True,"exported_rows":len(frame)},[artifact]
def validate_artifact(ws,mission,args):
    artifact=ws.verify_artifact(mission,args["artifact_id"]); path=ws.resolve(mission,args["artifact_id"]); suffix=path.suffix.lower()
    if suffix==".pdf":
        with fitz.open(path) as doc: details={"pages":doc.page_count}; assert doc.page_count>0
    elif suffix==".png":
        with open(path,"rb") as f: assert f.read(8)==b"\x89PNG\r\n\x1a\n"
        details={"png":True}
    elif suffix==".json": json.loads(path.read_text()); details={"json":True}
    elif suffix==".csv": pd.read_csv(path); details={"csv":True}
    elif suffix==".md": details={"markdown":bool(path.read_text().strip())}
    else:raise ValueError("Unsupported artifact format.")
    return {"valid":True,"size_bytes":path.stat().st_size,**details},[]
