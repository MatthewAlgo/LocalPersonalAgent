from __future__ import annotations

import inspect
import logging
import os
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

import uvicorn
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse

from .contracts import ToolDescriptor, ToolInvokeRequest, ToolInvokeResponse

ToolHandler = Callable[[BaseModel], Any | Awaitable[Any]]


@dataclass
class ToolRegistration:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: ToolHandler


class MCPServerBase:
    def __init__(self, server_name: str, port: int, token_env_var: str = "INTERNAL_SERVICE_TOKEN") -> None:
        self.server_name = server_name
        self.port = port
        self.token = os.getenv(token_env_var, "")
        self.mcp = FastMCP(server_name, host="0.0.0.0", port=port)
        self.logger = logging.getLogger(server_name)
        self._tools: dict[str, ToolRegistration] = {}

    def register_tool(
        self,
        *,
        name: str,
        description: str,
        input_model: type[BaseModel],
        handler: ToolHandler,
    ) -> None:
        registration = ToolRegistration(
            name=name,
            description=description.strip(),
            input_model=input_model,
            handler=handler,
        )
        self._tools[name] = registration

        async def tool_adapter(**kwargs: Any) -> Any:
            return await self._invoke_tool(name, kwargs)

        tool_adapter.__name__ = name
        tool_adapter.__doc__ = registration.description
        self.mcp.tool()(tool_adapter)

    async def _invoke_tool(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        registration = self._tools.get(tool_name)
        if not registration:
            raise ValueError(f"Unknown tool '{tool_name}'")

        validated = registration.input_model.model_validate(arguments)
        result = registration.handler(validated)
        if inspect.isawaitable(result):
            result = await result
        return result

    def build_app(self):
        app = self.mcp.sse_app()

        class AuthMiddleware:
            def __init__(self, wrapped_app, token: str):
                self.app = wrapped_app
                self.token = token

            async def __call__(self, scope, receive, send):
                if scope.get("type") == "http" and self.token:
                    headers = {
                        key.decode("latin-1").lower(): value.decode("latin-1")
                        for key, value in scope.get("headers", [])
                    }
                    if headers.get("authorization") != f"Bearer {self.token}":
                        response = JSONResponse(
                            {"error": "Forbidden: Invalid Internal Service Token"},
                            status_code=403,
                        )
                        await response(scope, receive, send)
                        return
                await self.app(scope, receive, send)

        app.add_middleware(AuthMiddleware, token=self.token)

        async def list_tools_http(request: Request) -> JSONResponse:
            tools = [
                ToolDescriptor(
                    server=self.server_name,
                    name=tool.name,
                    description=tool.description,
                ).model_dump()
                for tool in self._tools.values()
            ]
            return JSONResponse({"ok": True, "tools": tools})

        async def invoke_tool_http(request: Request) -> JSONResponse:
            try:
                payload = ToolInvokeRequest.model_validate(await request.json())
            except ValidationError as exc:
                return JSONResponse(
                    {"ok": False, "error": "Invalid payload", "details": exc.errors()},
                    status_code=422,
                )
            except Exception:
                return JSONResponse({"ok": False, "error": "Invalid JSON payload"}, status_code=400)

            if payload.tool not in self._tools:
                return JSONResponse(
                    ToolInvokeResponse(
                        ok=False,
                        server=self.server_name,
                        tool=payload.tool,
                        error=f"Unknown tool '{payload.tool}'",
                    ).model_dump(),
                    status_code=400,
                )

            try:
                result = await self._invoke_tool(payload.tool, payload.arguments)
                return JSONResponse(
                    ToolInvokeResponse(
                        ok=True,
                        server=self.server_name,
                        tool=payload.tool,
                        result=result,
                    ).model_dump()
                )
            except ValidationError as exc:
                self.logger.warning("Validation failed for %s: %s", payload.tool, exc)
                return JSONResponse(
                    ToolInvokeResponse(
                        ok=False,
                        server=self.server_name,
                        tool=payload.tool,
                        error="Invalid tool arguments",
                    ).model_dump(),
                    status_code=422,
                )
            except Exception as exc:
                # Graceful degradation: return a structured failure instead of crashing the server.
                self.logger.exception("Tool execution failed for %s", payload.tool)
                return JSONResponse(
                    ToolInvokeResponse(
                        ok=False,
                        server=self.server_name,
                        tool=payload.tool,
                        error=str(exc),
                    ).model_dump(),
                    status_code=500,
                )

        app.add_route("/tools", list_tools_http, methods=["GET"])
        app.add_route("/invoke", invoke_tool_http, methods=["POST"])
        return app

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO)
        app = self.build_app()
        uvicorn.run(app, host="0.0.0.0", port=self.port)
