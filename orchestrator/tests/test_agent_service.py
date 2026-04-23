import json
from unittest.mock import AsyncMock, MagicMock

import pytest
from src.agent_service import AgentService
from .conftest import _make_mock_response

# ---- Fixtures -----------------------------------------------------------------

@pytest.fixture
def agent(mock_redis, mock_http_client, mock_tool_manager):
    return AgentService(
        redis_client=mock_redis,
        http_client=mock_http_client,
        tool_manager=mock_tool_manager,
        model_api_base="http://localhost:11434/v1",
        model_name="testing-model",
    )

# ---- _model_chat tests --------------------------------------------------------

@pytest.mark.anyio
async def test_model_chat_uses_openai_compatible_path(agent, mock_http_client):
    result = await agent._model_chat([{"role": "user", "content": "hello"}])
    assert result["content"] == "ok"
    assert result["reasoning"] == ""
    
    # Verify post was called with correct URL and payload
    args, kwargs = mock_http_client.post.call_args
    assert args[0] == "http://localhost:11434/v1/chat/completions"
    assert kwargs["json"]["model"] == "testing-model"
    assert kwargs["json"]["messages"][0]["content"] == "hello"


@pytest.mark.anyio
async def test_model_chat_raises_502_on_connection_error(agent, mock_http_client):
    mock_http_client.post.side_effect = Exception("conn error")
    with pytest.raises(Exception) as exc:
        await agent._model_chat([])
    assert "Unable to reach Model Provider" in str(exc.value)


@pytest.mark.anyio
async def test_model_chat_parses_openai_style_error(agent, mock_http_client):
    mock_http_client.post.return_value = _make_mock_response(
        status_code=400,
        json_data={"error": {"message": "invalid request"}}
    )
    with pytest.raises(Exception) as exc:
        await agent._model_chat([])
    assert "Model Provider Error: invalid request" in str(exc.value)


@pytest.mark.anyio
async def test_model_chat_parses_ollama_native_error(agent, mock_http_client):
    mock_http_client.post.return_value = _make_mock_response(
        status_code=400,
        json_data={"error": "ollama crashed"}
    )
    with pytest.raises(Exception) as exc:
        await agent._model_chat([])
    assert "Ollama Error: ollama crashed" in str(exc.value)


@pytest.mark.anyio
async def test_model_chat_raises_502_on_empty_choices(agent, mock_http_client):
    mock_http_client.post.return_value = _make_mock_response(
        json_data={"choices": []}
    )
    with pytest.raises(Exception) as exc:
        await agent._model_chat([])
    assert "Model returned no choices" in str(exc.value)


# ---- run_chat tests -----------------------------------------------------------

@pytest.mark.anyio
async def test_run_chat_direct_reply(agent, mock_http_client):
    """When model returns a final response (no tool call)."""
    mock_http_client.post.return_value = _make_mock_response(
        json_data={"choices": [{"message": {"content": '{"action":"final","content":"Hello!"}'}}]}
    )
    res = await agent.run_chat("hi", "thread-1", allow_tools=False)
    assert res["ok"] is True
    assert "Hello!" in res["reply"]


@pytest.mark.anyio
async def test_run_chat_tool_flow(agent, mock_tool_manager, mock_http_client):
    """First pass returns tool_call, second pass returns final answer."""
    first_response = _make_mock_response(
        json_data={"choices": [{"message": {"content": '{"action":"tool_call","server":"core","tool":"list_dir","arguments":{}}'}}]}
    )
    second_response = _make_mock_response(
        json_data={"choices": [{"message": {"content": "done"}}]}
    )
    # Use side_effect to return different responses on consecutive calls
    mock_http_client.post.side_effect = [first_response, second_response]

    res = await agent.run_chat("do something", "thread-2", allow_tools=True)
    assert res["ok"] is True
    assert "done" in res["reply"]
    assert res["tool_used"]["count"] == 1


@pytest.mark.anyio
async def test_run_chat_handles_tool_failure(agent, mock_tool_manager, mock_http_client):
    first_response = _make_mock_response(
        json_data={"choices": [{"message": {"content": '{"action":"tool_call","server":"core","tool":"list_dir","arguments":{}}'}}]}
    )
    second_response = _make_mock_response(
        json_data={"choices": [{"message": {"content": "done"}}]}
    )
    mock_http_client.post.side_effect = [first_response, second_response]
    mock_tool_manager.call_tool.return_value = {"ok": False, "content": "Tool call failed: timeout"}

    res = await agent.run_chat("do something", "thread-3", allow_tools=True)

    assert res["ok"] is True
    assert "done" in res["reply"]
    assert res["tool_used"]["result"] == "Tool call failed: timeout"


def test_append_and_get_history(agent, mock_redis):
    """History is stored as JSON in a Redis list."""
    import json
    agent._append_history("thread-1", "user", "test message")
    mock_redis.rpush.assert_called_once()
    call_args = mock_redis.rpush.call_args
    assert call_args[0][0] == "chat_history:anonymous:thread-1"
    
    # Check JSON encoding
    sent_json = call_args[0][1]
    data = json.loads(sent_json)
    assert data["role"] == "user"
    assert data["content"] == "test message"
