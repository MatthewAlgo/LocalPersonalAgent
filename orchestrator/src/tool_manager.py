import logging
from typing import Any, List, Dict, Optional
import asyncio

import httpx

logger = logging.getLogger(__name__)

class ToolManager:
    """Centralized service for tool discovery, caching, and invocation."""
    
    def __init__(self, mcp_manager: Any):
        self.mcp_manager = mcp_manager
        self._cache: List[Dict[str, Any]] = []
        self._last_refresh: float = 0
        self._refresh_interval: int = 300  # 5 minutes

    async def get_tools(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """Get the tool catalog, using cache if available."""
        now = asyncio.get_running_loop().time()
        if force_refresh or not self._cache or (now - self._last_refresh > self._refresh_interval):
            await self.mcp_manager.refresh_tool_catalog()
            self._cache = await self.mcp_manager.get_tool_catalog()
            if not self._cache:
                self._cache = await self._discover_tools_via_http()
            self._last_refresh = now
            logger.info(f"Tool catalog refreshed: {len(self._cache)} tools found.")
        return self._cache

    async def _discover_tools_via_http(self) -> List[Dict[str, Any]]:
        discovered: List[Dict[str, Any]] = []
        server_urls: Dict[str, str] = getattr(self.mcp_manager, "_server_urls", {}) or {}
        internal_token: str = getattr(self.mcp_manager, "_internal_service_token", "") or ""
        headers = {"Authorization": f"Bearer {internal_token}"} if internal_token else {}

        async with httpx.AsyncClient(timeout=10.0) as client:
            for server, sse_url in server_urls.items():
                tools_url = sse_url.rsplit("/sse", 1)[0] + "/tools"
                try:
                    response = await client.get(tools_url, headers=headers)
                    if response.status_code >= 400:
                        continue
                    payload = response.json()
                except Exception:
                    continue

                tools = payload.get("tools") if isinstance(payload, dict) else None
                if not isinstance(tools, list):
                    continue

                for tool in tools:
                    if isinstance(tool, dict):
                        discovered.append(tool)
        return discovered

    async def call_tool(self, server: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Invoke a tool through the MCP manager."""
        normalized_server = self._normalize_server(server)
        try:
            session = await self.mcp_manager.get_session(normalized_server)
            result = await session.call_tool(tool_name, arguments)
            return {
                "ok": True,
                "content": str(result.content).strip(),
                "server": normalized_server,
                "tool": tool_name
            }
        except Exception as exc:
            logger.warning(f"SSE tool call failed ({normalized_server}/{tool_name}): {exc}. Falling back to HTTP invoke.")

            fallback = await self._call_tool_via_http(normalized_server, tool_name, arguments)
            if fallback is not None:
                return fallback

            logger.error(f"Tool call failed ({normalized_server}/{tool_name}): {exc}")
            return {
                "ok": False,
                "content": f"Error calling {tool_name} on {server}: {exc}",
                "server": normalized_server,
                "tool": tool_name
            }

    async def _call_tool_via_http(self, server: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any] | None:
        server_urls: Dict[str, str] = getattr(self.mcp_manager, "_server_urls", {}) or {}
        internal_token: str = getattr(self.mcp_manager, "_internal_service_token", "") or ""
        sse_url = server_urls.get(server)
        if not sse_url:
            return None

        invoke_url = sse_url.rsplit("/sse", 1)[0] + "/invoke"
        headers = {"Authorization": f"Bearer {internal_token}"} if internal_token else {}
        payload = {"tool": tool_name, "arguments": arguments}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(invoke_url, headers=headers, json=payload)
                data = response.json()
        except Exception:
            return None

        if not isinstance(data, dict):
            return None

        if data.get("ok"):
            return {
                "ok": True,
                "content": str(data.get("result", "")).strip(),
                "server": server,
                "tool": tool_name,
            }

        return {
            "ok": False,
            "content": str(data.get("error", "Unknown tool invocation error")),
            "server": server,
            "tool": tool_name,
        }

    @staticmethod
    def _normalize_server(server: str) -> str:
        value = (server or "").strip()
        if value.startswith("mcp-"):
            return value[4:]
        return value
