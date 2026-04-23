from src.utils import extract_json_candidate


def test_extract_json_candidate_parses_json_blob() -> None:
    data = extract_json_candidate('{"action":"final","content":"ok"}')
    assert data is not None
    assert data.get("action") == "final"


def test_extract_json_candidate_parses_embedded_json() -> None:
    raw = "prefix {\"action\":\"tool_call\",\"server\":\"core\",\"tool\":\"list_dir\",\"arguments\":{}} suffix"
    data = extract_json_candidate(raw)
    assert data is not None
    assert data.get("action") == "tool_call"
