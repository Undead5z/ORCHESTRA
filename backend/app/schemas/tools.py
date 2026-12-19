"""Strongly typed contracts for the fixed Phase 4.1 tool surface."""
from __future__ import annotations
from datetime import datetime
from enum import Enum
from math import isfinite
from typing import Annotated, Any, Literal
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.schemas.agents import AgentRole

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
class ToolCategory(str, Enum): DOCUMENT="document"; DATASET="dataset"; MATH="math"; VISUALIZATION="visualization"; ARTIFACT="artifact"
class ToolExecutionStatus(str, Enum): SUCCEEDED="succeeded"; FAILED="failed"; REJECTED="rejected"
class ToolPermission(str, Enum): READ_INPUT="read_input"; PROCESS_DATA="process_data"; CALCULATE="calculate"; GENERATE_CHART="generate_chart"; GENERATE_REPORT="generate_report"; EXPORT="export"; VALIDATE_ARTIFACT="validate_artifact"
class FileArgs(StrictModel): file_id: str = Field(pattern=r"^(file|artifact)_[0-9a-f]{32}$")
class ListInputFilesArgs(StrictModel): pass
class InspectFileArgs(FileArgs): pass
class ReadTextArgs(FileArgs): max_chars: int = Field(default=30000, ge=1, le=30000)
class ReadPdfArgs(FileArgs): start_page: int = Field(default=1, ge=1, le=100); end_page: int | None = Field(default=None, ge=1, le=100)
class InspectCsvArgs(FileArgs): sample_rows: int = Field(default=10, ge=1, le=50)
class CheckMissingValuesArgs(FileArgs): pass

class CleaningOperation(StrictModel):
    operation: Literal["drop_duplicates", "trim", "drop_missing", "fill_constant", "fill_mean", "fill_median"]
    column: str | None = Field(default=None, min_length=1, max_length=128)
    value: str | int | float | None = None
    @model_validator(mode="after")
    def policy(self):
        if self.operation != "drop_duplicates" and not self.column: raise ValueError("Cleaning operation requires column.")
        if self.operation == "fill_constant" and self.value is None: raise ValueError("Constant fill requires value.")
        return self
class CleanDatasetArgs(FileArgs): operations: list[CleaningOperation] = Field(min_length=1, max_length=20)
class CalculateStatisticsArgs(FileArgs): column: str = Field(min_length=1, max_length=128)
class GroupDataArgs(FileArgs): group_by: list[str] = Field(min_length=1, max_length=3); column: str = Field(min_length=1,max_length=128); operation: Literal["sum","mean","count","min","max"]="sum"

class FilterDataArgs(FileArgs):
    column: str = Field(min_length=1,max_length=128)
    operator: Literal["equals","not_equals","greater_than","less_than","contains","is_null","is_not_null"]
    value: str | int | float | bool | None = None
    @model_validator(mode="after")
    def filter_value(self):
        if self.operator not in {"is_null","is_not_null"} and self.value is None: raise ValueError("Filter value required.")
        return self
class CalculateArgs(StrictModel):
    operation: Literal["add","multiply","average","percentage_change"]
    values: list[float] = Field(min_length=1,max_length=1000)
    @field_validator("values")
    @classmethod
    def finite(cls,value):
        if any(not isfinite(item) for item in value): raise ValueError("Values must be finite.")
        return value
    @model_validator(mode="after")
    def arity(self):
        if self.operation=="percentage_change" and (len(self.values)!=2 or self.values[0]==0): raise ValueError("Percentage change needs nonzero base and comparison.")
        return self
class GenerateChartArgs(FileArgs): chart_type: Literal["bar","line","scatter","histogram","pie"]="bar"; x: str=Field(min_length=1,max_length=128); y: str=Field(min_length=1,max_length=128); title: str=Field(default="Chart",max_length=160)
class GenerateComparisonChartArgs(GenerateChartArgs):
    result_id: str | None = Field(default=None, pattern=r"^result_[0-9a-f]{32}$")
    aggregate: Literal['sum','mean','max','min','count'] | None = None
class GeneratePdfReportArgs(StrictModel):
    comparison_rows: list[Annotated[list[str], Field(min_length=3, max_length=3)]] = Field(default_factory=list, max_length=100)
    chart_id: str | None = Field(default=None, pattern=r"^artifact_[0-9a-f]{32}$")
    result_ids: list[str] = Field(default_factory=list,max_length=100)
    title: str=Field(min_length=1,max_length=160); sections: list[str]=Field(min_length=1,max_length=50)
class ExportCsvArgs(FileArgs): pass
class ExportJsonArgs(StrictModel): data: dict[str,Any]=Field(max_length=500)
class ExportMarkdownArgs(StrictModel): content: str=Field(min_length=1,max_length=30000)
class ValidateArtifactArgs(StrictModel): artifact_id: str=Field(pattern=r"^artifact_[0-9a-f]{32}$")
class FileMetadataResult(StrictModel): file_id: str; size_bytes: int=Field(ge=0); format: str; valid: bool
class ListInputFilesResult(StrictModel): files: list[dict[str, str|int]]=Field(max_length=100)
class InspectFileResult(FileMetadataResult): page_count: int|None=Field(default=None,ge=1)
class ReadTextResult(StrictModel): source_id: str; content: str=Field(max_length=30000); characters: int=Field(ge=0,le=30000)
class PdfPageResult(StrictModel): page: int=Field(ge=1); text: str=Field(max_length=30000)
class ReadPdfResult(StrictModel): source_id: str; pages: list[PdfPageResult]=Field(min_length=1,max_length=100); page_count: int=Field(ge=1,le=100); partial: bool=False; continuation_start_page: int|None=Field(default=None,ge=1)
class InspectCsvResult(StrictModel): rows: int=Field(ge=0); columns: list[str]=Field(max_length=100); dtypes: dict[str,str]; sample: list[dict[str,Any]]=Field(max_length=50)
class MissingValuesResult(StrictModel): missing: dict[str,dict[str,int|float]]
class CleanDatasetResult(StrictModel): original_rows: int=Field(ge=0); result_rows: int=Field(ge=0); operations: list[CleaningOperation]
class StatisticsResult(StrictModel): column: str; count: int=Field(ge=0); sum: float; mean: float; median: float; min: float; max: float; std: float
class GroupDataResult(StrictModel): rows: list[dict[str,Any]]=Field(max_length=500); operation: Literal["sum","mean","count","min","max"]
class FilterDataResult(StrictModel): original_rows: int=Field(ge=0); matching_rows: int=Field(ge=0); filter: dict[str,str]
class CalculateResult(StrictModel): operation: Literal["add","multiply","average","percentage_change"]; values: list[float]; result: float
class ChartResult(StrictModel): chart_type: Literal["bar","line","scatter","histogram","pie"]; source_file: str
class ArtifactResult(StrictModel): artifact_created: bool; exported: bool|None=None; title: str|None=None; exported_rows: int|None=Field(default=None,ge=0)
class ArtifactValidationResult(StrictModel): valid: bool; size_bytes: int=Field(ge=1); pages: int|None=Field(default=None,ge=1); png: bool|None=None; json: bool|None=None; csv: bool|None=None; markdown: bool|None=None
class ToolError(StrictModel): code: str; message: str
class InputReference(StrictModel): file_id: str; mission_id: str; filename: str; media_type: str; size_bytes: int=Field(ge=0); sha256: str=Field(pattern=r"^[0-9a-f]{64}$"); imported_at: datetime
class ArtifactReference(StrictModel): artifact_id: str; mission_id: str; filename: str; media_type: str; size_bytes: int=Field(ge=1); sha256: str=Field(pattern=r"^[0-9a-f]{64}$"); created_at: datetime; invocation_id: str; tool_id: str; source_refs: list[str]=Field(default_factory=list); validation_status: Literal["staged","published","integrity_failed"]; path: str|None=None
class ToolInvocation(StrictModel): invocation_id: str=Field(default_factory=lambda:f"tool_{uuid4().hex}"); mission_id: str; task_id: str|None=None; agent_role: AgentRole; tool_id: str; arguments: dict[str,Any]=Field(default_factory=dict)
class ToolExecutionMetadata(StrictModel): invocation_id: str; mission_id: str; tool_id: str; status: ToolExecutionStatus; started_at: datetime; completed_at: datetime; duration_seconds: float; task_id: str|None=None; agent_role: AgentRole|None=None; validated_arguments: dict[str,Any]=Field(default_factory=dict); input_references: list[str]=Field(default_factory=list)
class TrustedToolResult(StrictModel): result_id: str=Field(default_factory=lambda:f"result_{uuid4().hex}"); invocation: ToolInvocation; metadata: ToolExecutionMetadata; data: dict[str,Any]=Field(default_factory=dict); artifacts: list[ArtifactReference]=Field(default_factory=list); error: ToolError|None=None
class ToolBudget(StrictModel): max_calls: int=Field(default=30,ge=1,le=100); max_artifacts: int=Field(default=20,ge=1,le=100); max_result_items: int=Field(default=500,ge=1,le=1000)
