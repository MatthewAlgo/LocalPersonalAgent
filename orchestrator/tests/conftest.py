from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import httpx
from fastapi.testclient import TestClient

from .fixtures.mock_ollama import MockOllama


@pytest.fixture
def ollama_mock() -> MockOllama:
    return MockOllama()


@pytest.fixture
def ollama_client(ollama_mock: MockOllama) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=ollama_mock.transport(), base_url="http://ollama.test")


@pytest.fixture
def mock_redis():
    mock = MagicMock()
    mock.lrange.return_value = []
    return mock


def _make_mock_response(status_code: int = 200, json_data: dict = None, text: str = ""):
    """Create a properly configured mock HTTP response that is NOT itself a coroutine."""
    response = MagicMock()
    response.status_code = status_code
    response.text = text
    if json_data is not None:
        response.json.return_value = json_data
    else:
        response.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
    return response


@pytest.fixture
def mock_http_client():
    mock = AsyncMock()
    # post() is awaited, so its return_value should NOT be a coroutine — use MagicMock
    mock.post.return_value = _make_mock_response(
        status_code=200,
        json_data={"choices": [{"message": {"content": "ok"}}]},
    )
    return mock


@pytest.fixture
def mock_mcp_manager():
    mock = AsyncMock()
    return mock


@pytest.fixture
def mock_tool_manager():
    mock = AsyncMock()
    mock.get_tools.return_value = [
        {"server": "core", "name": "list_dir", "description": "List directory contents"}
    ]
    mock.call_tool.return_value = {"ok": True, "content": "tool executed", "server": "core", "tool": "list_dir"}
    return mock


@pytest.fixture
def orchestrator_app(mock_redis, mock_mcp_manager, mock_tool_manager, ollama_client, monkeypatch):
    from contextlib import asynccontextmanager
    from src import main

    monkeypatch.setattr(main, "redis_client", mock_redis)
    monkeypatch.setattr(main, "mcp_manager", mock_mcp_manager)
    monkeypatch.setattr(main, "tool_manager", mock_tool_manager)

    # Pre-set app state so tests don't need real services
    main.app.state.http_client = ollama_client
    main.app.state.model_status = {"ready": True, "detail": "mocked"}

    # Replace the lifespan with a no-op so TestClient doesn't try to connect to real services
    @asynccontextmanager
    async def _noop_lifespan(app):
        yield

    monkeypatch.setattr(main.app.router, "lifespan_context", _noop_lifespan)

    yield main.app


@pytest.fixture
def orchestrator_client(orchestrator_app):
    client = TestClient(orchestrator_app)
    try:
        yield client
    finally:
        client.close()
