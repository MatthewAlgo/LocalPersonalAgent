import pytest


def test_health_check_returns_ok(orchestrator_client):
    response = orchestrator_client.get("/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["service"] == "orchestrator"


def test_chat_unauthorized_if_no_key(orchestrator_client):
    response = orchestrator_client.post("/chat", json={"message": "hello", "thread_id": "1"})
    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid or missing X-API-Key"


def test_chat_unauthorized_if_wrong_key(orchestrator_client):
    response = orchestrator_client.post(
        "/chat",
        headers={"X-API-Key": "wrong-key"},
        json={"message": "hello", "thread_id": "1"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid or missing X-API-Key"


def test_chat_authorized_happy_path(orchestrator_client, ollama_mock, mock_mcp_manager):
    ollama_mock.enqueue(
        json_data={"choices": [{"message": {"content": '{"action":"final","content":"Hello!"}'}}]}
    )

    response = orchestrator_client.post(
        "/chat",
        headers={"X-API-Key": "dev-key-123"},
        json={"message": "hello", "thread_id": "thread-1", "allow_tools": False},
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["reply"] == "Hello!"
    assert response.json()["tool_used"] is None
    assert mock_mcp_manager.get_tool_catalog.called is False


def test_chat_rejects_bad_model_response(orchestrator_client, ollama_mock):
    ollama_mock.enqueue(status_code=400, json_data={"error": {"message": "Model failed to load."}})

    response = orchestrator_client.post(
        "/chat",
        headers={"X-API-Key": "dev-key-123"},
        json={"message": "hello", "thread_id": "thread-2", "allow_tools": False},
    )

    assert response.status_code == 502
    assert "Model Provider Error: Model failed to load." in response.json()["detail"]


def test_chat_tool_timeout_falls_back_cleanly(orchestrator_client, ollama_mock, mock_tool_manager):
    ollama_mock.enqueue(
        json_data={"choices": [{"message": {"content": '{"action":"tool_call","server":"core","tool":"list_dir","arguments":{}}'}}]}
    )
    ollama_mock.enqueue(
        json_data={"choices": [{"message": {"content": '{"action":"final","content":"done"}'}}]}
    )
    mock_tool_manager.call_tool.return_value = {"ok": False, "content": "Tool call failed: timeout"}

    response = orchestrator_client.post(
        "/chat",
        headers={"X-API-Key": "dev-key-123"},
        json={"message": "do something", "thread_id": "thread-3", "allow_tools": True},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["reply"] == "done"
    assert body["tool_used"]["tool"] == "list_dir"
    assert body["tool_used"]["result"] == "Tool call failed: timeout"
