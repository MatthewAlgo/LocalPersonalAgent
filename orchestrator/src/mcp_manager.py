import asyncio
from typing import Any

import httpx
from fastapi import HTTPException

from mcp import ClientSession
from mcp.client.sse import sse_client


class SSESessionManager:
    """Manages persistent SSE connections to MCP servers with heartbeats and tool caching."""

    def __init__(self, server_urls: dict[str, str], internal_service_token: str = ""):
        self._server_urls = server_urls
        self._internal_service_token = internal_service_token
        self._sessions: dict[str, ClientSession] = {}
        self._tasks: dict[str, asyncio.Task] = {}
        self._tool_catalog: list[dict[str, Any]] = []
        self._catalog_lock = asyncio.Lock()

    async def get_session(self, server_name: str) -> ClientSession:
        if server_name not in self._sessions:
            if server_name not in self._tasks or self._tasks[server_name].done():
                self._tasks[server_name] = asyncio.create_task(self._maintain_session(server_name))

            for _ in range(20):
                if server_name in self._sessions:
                    return self._sessions[server_name]
                await asyncio.sleep(0.5)
            raise HTTPException(status_code=504, detail=f"MPC server '{server_name}' connection timeout.")
        return self._sessions[server_name]

    async def _maintain_session(self, server_name: str):
        url = self._server_urls.get(server_name)
        if not url:
            return

        while True:
            heartbeat_task = None
            try:
                headers = {"Authorization": f"Bearer {self._internal_service_token}"} if self._internal_service_token else {}
                async with sse_client(url, headers=headers) as (read_stream, write_stream):
                    session = ClientSession(read_stream, write_stream)
                    await session.initialize()
                    self._sessions[server_name] = session
                    heartbeat_task = asyncio.create_task(self._heartbeat_loop(server_name, session))
                    asyncio.create_task(self.refresh_tool_catalog())
                    await asyncio.Event().wait()
            except asyncio.CancelledError:
                if heartbeat_task:
                    heartbeat_task.cancel()
                break
            except Exception:
                self._sessions.pop(server_name, None)
                if heartbeat_task:
                    heartbeat_task.cancel()
                await asyncio.sleep(5)

    async def _heartbeat_loop(self, server_name: str, session: ClientSession):
        while True:
            try:
                await asyncio.sleep(30)
                await session.list_tools()
            except Exception:
                self._sessions.pop(server_name, None)
                if server_name in self._tasks:
                    self._tasks[server_name].cancel()
                break

    async def refresh_tool_catalog(self):
        if self._catalog_lock.locked():
            return

        async with self._catalog_lock:
            new_catalog: list[dict[str, Any]] = []
            server_names = set(self._server_urls.keys()) | set(self._sessions.keys())
            for server in server_names:
                server_tools = await self._list_tools_for_server(server)
                if not server_tools:
                    server_tools = await self._list_tools_http_fallback(server)
                new_catalog.extend(server_tools)

            self._tool_catalog = new_catalog

    async def _list_tools_for_server(self, server_name: str) -> list[dict[str, Any]]:
        try:
            session = self._sessions.get(server_name)
            if not session:
                return []

            response = await session.list_tools()
            response_tools = getattr(response, "tools", None) or []
            tools: list[dict[str, Any]] = []
            for tool in response_tools:
                input_schema = getattr(tool, "inputSchema", None)
                if input_schema is None:
                    input_schema = getattr(tool, "input_schema", None)
                tools.append({
                    "server": server_name,
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": input_schema,
                })
            return tools
        except Exception:
            return []

    async def _list_tools_http_fallback(self, server_name: str) -> list[dict[str, Any]]:
        server_url = self._server_urls.get(server_name)
        if not server_url:
            return []

        tools_url = server_url.rsplit("/sse", 1)[0] + "/tools"
        headers = {"Authorization": f"Bearer {self._internal_service_token}"} if self._internal_service_token else {}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(tools_url, headers=headers)
                if response.status_code >= 400:
                    return []
                payload = response.json()
        except Exception:
            return []

        tools = payload.get("tools") if isinstance(payload, dict) else None
        if not isinstance(tools, list):
            return []
        return [tool for tool in tools if isinstance(tool, dict)]

    async def get_tool_catalog(self) -> list[dict[str, Any]]:
        if not self._tool_catalog and self._sessions:
            await self.refresh_tool_catalog()
        return self._tool_catalog

    async def bootstrap_sessions(self) -> None:
        for server_name in self._server_urls:
            if server_name not in self._tasks or self._tasks[server_name].done():
                self._tasks[server_name] = asyncio.create_task(self._maintain_session(server_name))

        loop = asyncio.get_running_loop()
        deadline = loop.time() + 10
        while loop.time() < deadline:
            if self._tool_catalog:
                return
            if self._sessions:
                await self.refresh_tool_catalog()
                if self._tool_catalog:
                    return
            await asyncio.sleep(0.2)

        await self.refresh_tool_catalog()

    async def close_all(self):
        for task in self._tasks.values():
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks.values(), return_exceptions=True)
        self._sessions.clear()
        self._tasks.clear()
        self._tool_catalog.clear()

    def drop_session(self, server_name: str) -> None:
        self._sessions.pop(server_name, None)
