from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared import host_allowed, parse_allowlist  # noqa: E402
from shared.server_base import MCPServerBase  # noqa: E402


def _domain_allowed(url: str) -> bool:
    """Backward-compatible helper retained for legacy tests/importers."""
    return host_allowed(url, parse_allowlist(os.getenv("WEB_ALLOWLIST", "*")))


class UrlInput(BaseModel):
    url: str = Field(..., min_length=1)


class WebDomainService:
    def __init__(self, raw_allowlist: str) -> None:
        self.allowlist = parse_allowlist(raw_allowlist)

    def _validate_host(self, url: str) -> None:
        if not host_allowed(url, self.allowlist):
            raise ValueError("Domain is not allowed by WEB_ALLOWLIST")

    @staticmethod
    def _strip_text(html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text("\n")
        text = re.sub(r"\n\s*\n+", "\n\n", text)
        return text[:12000].strip()

    async def fetch_url(self, request: UrlInput) -> str:
        self._validate_host(request.url)
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            response = await client.get(request.url)
            response.raise_for_status()
            return self._strip_text(response.text)

    async def browser_fetch(self, request: UrlInput) -> str:
        self._validate_host(request.url)
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(request.url, wait_until="networkidle", timeout=45000)
            content = await page.content()
            await browser.close()
        return self._strip_text(content)

    async def surf_web(self, request: UrlInput) -> str:
        try:
            text = await self.fetch_url(request)
            if text:
                return text
        except Exception:
            pass
        return await self.browser_fetch(request)


def build_server() -> MCPServerBase:
    domain = WebDomainService(os.getenv("WEB_ALLOWLIST", "*"))
    server = MCPServerBase(server_name="mcp-web", port=8002)
    server.register_tool(name="fetch_url", description="Fetch a URL via HTTP and return cleaned text.", input_model=UrlInput, handler=domain.fetch_url)
    server.register_tool(name="browser_fetch", description="Fetch a URL with Playwright for JS-rendered pages.", input_model=UrlInput, handler=domain.browser_fetch)
    server.register_tool(name="surf_web", description="Try fast HTTP fetch first, then fall back to browser rendering.", input_model=UrlInput, handler=domain.surf_web)
    return server


if __name__ == "__main__":
    build_server().run()
