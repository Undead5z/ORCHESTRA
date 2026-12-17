"""Allowlisted callable-tool registry; no dynamic imports or executable model code."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable
from pydantic import BaseModel
from app.schemas.agents import AgentRole
from app.schemas.tools import ToolCategory, ToolPermission

@dataclass(frozen=True)
class ToolSpec:
    tool_id: str; name: str; description: str; category: ToolCategory
    roles: set[AgentRole]; permission: ToolPermission; input_model: type[BaseModel]; output_model: type[BaseModel]; handler: Callable[..., tuple[dict[str,Any],list]]; available: bool=True
    @property
    def input_schema(self) -> dict[str, Any]: return self.input_model.model_json_schema()
    @property
    def output_schema(self) -> dict[str, Any]: return self.output_model.model_json_schema()
class ToolRegistry:
    def __init__(self): self._tools: dict[str,ToolSpec]={}
    def register(self,spec:ToolSpec)->None:
        if spec.tool_id in self._tools: raise ValueError("Duplicate tool identifier.")
        self._tools[spec.tool_id]=spec
    def get(self,tool_id:str)->ToolSpec:
        try:return self._tools[tool_id]
        except KeyError as exc: raise KeyError("Unknown tool.") from exc
    def for_role(self,role:AgentRole)->list[ToolSpec]: return [x for x in self._tools.values() if x.available and role in x.roles]
    def list(self)->list[ToolSpec]: return list(self._tools.values())
