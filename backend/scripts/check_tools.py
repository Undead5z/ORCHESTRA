"""Independent deterministic execution verification for all registered tools; no LLM calls."""
from __future__ import annotations
import hashlib, json, tempfile
from pathlib import Path
import fitz
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import pandas as pd
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolInvocation,ToolExecutionStatus
from app.services.workspace_service import WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor

def main():
 with tempfile.TemporaryDirectory() as directory:
  root=Path(directory); sales=root/'sales.csv'; sales.write_text('product,month,units,revenue\nLaptop,January,2,100000\nMouse,January,10,5000\nKeyboard,January,5,7500\nLaptop,February,3,150000\nMouse,February,8,4000\nKeyboard,February,4,6000\n')
  cleaning=root/'clean.csv'; cleaning.write_text('product,revenue\n Laptop ,100\n Laptop ,100\nMouse,\nKeyboard,50\n')
  text=root/'known.txt'; text.write_text('ORCHESTRA known text fixture.')
  pdf=root/'known.pdf'; c=canvas.Canvas(str(pdf),pagesize=letter); c.drawString(48,700,'PDF PAGE ONE'); c.showPage(); c.drawString(48,700,'PDF PAGE TWO'); c.save()
  ws=WorkspaceService(); ws.root=root/'workspaces'; mission='tool_verification'; sales_id=ws.import_input(mission,sales); clean_id=ws.import_input(mission,cleaning); text_id=ws.import_input(mission,text); pdf_id=ws.import_input(mission,pdf); original_sales=hashlib.sha256(sales.read_bytes()).hexdigest(); executor=ToolExecutor(create_tool_registry(),ws); passed=[]
  def run(tool,args,role,task=None):
   result=executor.execute(ToolInvocation(mission_id=mission,task_id=task or tool,agent_role=role,tool_id=tool,arguments=args)); assert result.metadata.status==ToolExecutionStatus.SUCCEEDED,(tool,result.error); return result
  def ok(number,name,check): check(); passed.append(name); print(f'[{number:02d}/18] {name:<28} PASS')
  ok(1,'list_input_files',lambda: (lambda r: assert_(set([sales_id,clean_id,text_id,pdf_id])<=set(x['file_id'] for x in r.data['files'])))(run('list_input_files',{},AgentRole.EXECUTOR)))
  ok(2,'inspect_file',lambda: assert_(run('inspect_file',{'file_id':pdf_id},AgentRole.EXECUTOR).data['page_count']==2))
  ok(3,'read_text',lambda: assert_(run('read_text',{'file_id':text_id},AgentRole.EXECUTOR).data['content']=='ORCHESTRA known text fixture.'))
  def pdf_check():
   first=run('read_pdf',{'file_id':pdf_id,'start_page':1,'end_page':1},AgentRole.EXECUTOR); second=run('read_pdf',{'file_id':pdf_id,'start_page':2,'end_page':2},AgentRole.EXECUTOR); assert_('PDF PAGE ONE' in first.data['pages'][0]['text'] and first.data['continuation_start_page']==2 and 'PDF PAGE TWO' in second.data['pages'][0]['text'])
  ok(4,'read_pdf',pdf_check)
  ok(5,'inspect_csv',lambda: (lambda d: assert_(d['rows']==6 and d['columns']==['product','month','units','revenue']))(run('inspect_csv',{'file_id':sales_id},AgentRole.EXECUTOR).data))
  ok(6,'check_missing_values',lambda: assert_(run('check_missing_values',{'file_id':clean_id},AgentRole.EXECUTOR).data['missing']['revenue']['count']==1))
  cleaned=run('clean_dataset',{'file_id':clean_id,'operations':[{'operation':'drop_duplicates'},{'operation':'trim','column':'product'},{'operation':'drop_missing','column':'revenue'}]},AgentRole.EXECUTOR); cleaned_artifact=cleaned.artifacts[0]
  ok(7,'clean_dataset',lambda: assert_(pd.read_csv(ws.files[cleaned_artifact.artifact_id][1]).shape[0]==2 and cleaned_artifact.source_refs==[clean_id] and hashlib.sha256(sales.read_bytes()).hexdigest()==original_sales))
  stats=run('calculate_statistics',{'file_id':sales_id,'column':'revenue'},AgentRole.EXECUTOR)
  ok(8,'calculate_statistics',lambda: assert_(stats.data['sum']==272500 and stats.data['min']==4000 and stats.data['max']==150000 and stats.data['median']==6750))
  product=run('group_data',{'file_id':sales_id,'group_by':['product'],'column':'revenue'},AgentRole.EXECUTOR); month=run('group_data',{'file_id':sales_id,'group_by':['month'],'column':'revenue'},AgentRole.EXECUTOR)
  ok(9,'group_data',lambda: assert_({x['product']:x['revenue'] for x in product.data['rows']}=={'Keyboard':13500,'Laptop':250000,'Mouse':9000} and {x['month']:x['revenue'] for x in month.data['rows']}=={'February':160000,'January':112500}))
  filtered=run('filter_data',{'file_id':sales_id,'column':'product','operator':'equals','value':'Laptop'},AgentRole.EXECUTOR); filtered_artifact=filtered.artifacts[0]
  ok(10,'filter_data',lambda: assert_(filtered.data['matching_rows']==2 and pd.read_csv(ws.files[filtered_artifact.artifact_id][1])['revenue'].sum()==250000 and filtered_artifact.source_refs==[sales_id]))
  ok(11,'calculate',lambda: assert_(run('calculate',{'operation':'add','values':[125.0,275.0]},AgentRole.EXECUTOR).data['result']==400 and run('calculate',{'operation':'multiply','values':[12.0,8.0]},AgentRole.EXECUTOR).data['result']==96 and run('calculate',{'operation':'percentage_change','values':[100.0,125.0]},AgentRole.EXECUTOR).data['result']==25))
  chart=run('generate_chart',{'file_id':sales_id,'x':'product','y':'revenue','title':'Revenue'},AgentRole.EXECUTOR); chart_artifact=chart.artifacts[0]
  ok(12,'generate_chart',lambda: assert_(ws.files[chart_artifact.artifact_id][1].read_bytes().startswith(b'\x89PNG') and chart_artifact.source_refs==[sales_id] and chart_artifact.invocation_id==chart.metadata.invocation_id))
  comparison=run('generate_comparison_chart',{'file_id':sales_id,'x':'product','y':'revenue','title':'Comparison'},AgentRole.EXECUTOR); comparison_artifact=comparison.artifacts[0]
  ok(13,'generate_comparison_chart',lambda: assert_(ws.files[comparison_artifact.artifact_id][1].read_bytes().startswith(b'\x89PNG') and comparison_artifact.source_refs==[sales_id]))
  report=run('generate_pdf_report',{'title':'Sales Report','sections':['Total revenue 272500']},AgentRole.REPORTER); report_artifact=report.artifacts[0]
  ok(14,'generate_pdf_report',lambda: assert_('Sales Report' in ''.join(p.get_text() for p in fitz.open(ws.files[report_artifact.artifact_id][1]))))
  exported_csv=run('export_csv',{'file_id':sales_id},AgentRole.EXECUTOR); csv_artifact=exported_csv.artifacts[0]
  ok(15,'export_csv',lambda: assert_(pd.read_csv(ws.files[csv_artifact.artifact_id][1]).shape[0]==6))
  exported_json=run('export_json',{'data':{'total_revenue':272500,'source':sales_id}},AgentRole.REPORTER); json_artifact=exported_json.artifacts[0]
  ok(16,'export_json',lambda: assert_(json.loads(ws.files[json_artifact.artifact_id][1].read_text())['total_revenue']==272500))
  exported_md=run('export_markdown',{'content':'# Sales\nSource: '+sales_id},AgentRole.REPORTER); md_artifact=exported_md.artifacts[0]
  ok(17,'export_markdown',lambda: assert_('# Sales' in ws.files[md_artifact.artifact_id][1].read_text()))
  def validate_all():
   for artifact in (chart_artifact,report_artifact,csv_artifact,json_artifact,md_artifact): assert_(run('validate_artifact',{'artifact_id':artifact.artifact_id},AgentRole.REPORTER,task='validate').data['valid'])
   path=ws.files[md_artifact.artifact_id][1]; path.write_text('# modified'); bad=executor.execute(ToolInvocation(mission_id=mission,task_id='tamper',agent_role=AgentRole.REPORTER,tool_id='validate_artifact',arguments={'artifact_id':md_artifact.artifact_id})); assert_(bad.metadata.status==ToolExecutionStatus.FAILED)
  ok(18,'validate_artifact',validate_all)
  assert len(passed)==18; print('Tool verification: 18/18\nOverall result: PASS')
 return 0
def assert_(condition):
 if not condition: raise AssertionError('independent verification assertion failed')
if __name__=='__main__': raise SystemExit(main())
