import io
import pytest
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from app.core.config import Settings
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolInvocation,ToolExecutionStatus
from app.services.workspace_service import WorkspaceService
from app.tools import create_tool_registry
from app.tools.execution import ToolExecutor

def pdf(tmp_path,pages=3):
 p=tmp_path/'x.pdf'; b=io.BytesIO(); c=canvas.Canvas(b,pagesize=letter)
 for n in range(1,pages+1): c.drawString(50,700,f'PAGE {n}'); c.showPage()
 c.save(); p.write_bytes(b.getvalue()); return p

def run(tmp_path,settings,pages=3,args=None):
 ws=WorkspaceService(settings); ws.root=tmp_path/'work'; fid=ws.import_input('m',pdf(tmp_path,pages)); return ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='read_pdf',arguments={'file_id':fid,**(args or {})}))
def test_pdf_document_page_limit_rejection(tmp_path): assert run(tmp_path,Settings(max_pdf_pages=2),3).metadata.status==ToolExecutionStatus.FAILED
def test_pdf_invalid_page_range_rejection(tmp_path): assert run(tmp_path,Settings(),args={'start_page':3,'end_page':1}).metadata.status==ToolExecutionStatus.FAILED
def test_pdf_extraction_window_limit(tmp_path): assert run(tmp_path,Settings(max_pdf_pages=2),3,args={'start_page':1,'end_page':3}).metadata.status==ToolExecutionStatus.FAILED
def test_pdf_partial_extraction_returns_continuation(tmp_path):
 r=run(tmp_path,Settings(),3,{'start_page':1,'end_page':1}); assert r.data['partial'] and r.data['continuation_start_page']==2
def test_pdf_continuation_reads_correct_remaining_pages(tmp_path):
 r=run(tmp_path,Settings(),3,{'start_page':2,'end_page':3}); assert [x['page'] for x in r.data['pages']]==[2,3]
def test_pdf_character_limit_preserves_extraction_position(tmp_path): assert 'PAGE 2' in run(tmp_path,Settings(max_text_extract_chars=100),3,{'start_page':2,'end_page':2}).data['pages'][0]['text']
def test_text_extraction_character_limit(tmp_path):
 s=tmp_path/'x.txt'; s.write_text('abcdef'); ws=WorkspaceService(Settings(max_text_extract_chars=3)); ws.root=tmp_path/'work'; fid=ws.import_input('m',s); r=ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='read_text',arguments={'file_id':fid})); assert r.metadata.status==ToolExecutionStatus.FAILED
def test_text_continuation_does_not_skip_content(tmp_path):
 s=tmp_path/'x.txt'; s.write_text('abcdef'); ws=WorkspaceService(); ws.root=tmp_path/'work'; fid=ws.import_input('m',s); r=ToolExecutor(create_tool_registry(),ws).execute(ToolInvocation(mission_id='m',agent_role=AgentRole.EXECUTOR,tool_id='read_text',arguments={'file_id':fid,'max_chars':6})); assert r.data['content']=='abcdef'
