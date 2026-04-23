from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ToolInvokeRequest(BaseModel):
    tool: str = Field(..., min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolDescriptor(BaseModel):
    server: str
    name: str
    description: str


class ToolInvokeResponse(BaseModel):
    ok: bool
    server: str
    tool: str
    result: Any | None = None
    error: str | None = None
