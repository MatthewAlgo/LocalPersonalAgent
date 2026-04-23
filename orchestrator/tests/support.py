from unittest.mock import MagicMock


def make_mock_response(status_code: int = 200, json_data: dict | None = None, text: str = ""):
    response = MagicMock()
    response.status_code = status_code
    response.text = text
    if json_data is not None:
        response.json.return_value = json_data
    else:
        response.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
    return response
