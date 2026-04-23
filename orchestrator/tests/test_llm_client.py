import pytest

from src.llm_client import LLMClient, ModelProviderConnectionError, ModelProviderResponseError, ModelProviderPayloadError
from tests.support import make_mock_response


@pytest.fixture
def llm_client(mock_http_client):
    return LLMClient(http_client=mock_http_client, model_api_base="http://localhost:11434/v1", model_name="testing-model")


def test_build_chat_url_is_explicit(llm_client):
    assert llm_client.chat_url == "http://localhost:11434/v1/chat/completions"


@pytest.mark.anyio
async def test_chat_raises_typed_connection_error(llm_client, mock_http_client):
    mock_http_client.post.side_effect = Exception("connection refused")
    with pytest.raises(ModelProviderConnectionError):
        await llm_client.chat([{"role": "user", "content": "hello"}])


@pytest.mark.anyio
async def test_chat_raises_typed_error_on_non_json_response(llm_client, mock_http_client):
    mock_http_client.post.return_value = make_mock_response(
        status_code=502,
        json_data=None,
        text="upstream says nope",
    )
    mock_http_client.post.return_value.json.side_effect = ValueError("not json")

    with pytest.raises(ModelProviderResponseError) as exc:
        await llm_client.chat([{"role": "user", "content": "hello"}])
    assert "upstream says nope" in str(exc.value)


@pytest.mark.anyio
async def test_chat_raises_typed_error_on_bad_model_payload(llm_client, mock_http_client):
    mock_http_client.post.return_value = make_mock_response(
        status_code=200,
        json_data={"choices": []},
    )
    with pytest.raises(ModelProviderPayloadError):
        await llm_client.chat([{"role": "user", "content": "hello"}])
