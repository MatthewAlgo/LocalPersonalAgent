import json
import re
from typing import Any


def extract_json_candidate(raw_text: str) -> dict[str, Any] | list[dict[str, Any]] | None:
    """
    Tries to extract JSON actions from text. 
    Returns a single dict if one action found, a list of dicts if multiple found, or None.
    """
    text = raw_text.strip()
    if not text:
        return None
    
    # 1. Try whole text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2. Try to find all JSON objects using balanced braces (simple version)
    results = []
    stack = 0
    start = -1
    for i, char in enumerate(text):
        if char == '{':
            if stack == 0:
                start = i
            stack += 1
        elif char == '}':
            stack -= 1
            if stack == 0 and start != -1:
                candidate = text[start:i+1]
                try:
                    obj = json.loads(candidate)
                    if isinstance(obj, dict) and "action" in obj:
                        results.append(obj)
                except json.JSONDecodeError:
                    pass
                start = -1
    
    if len(results) == 1:
        return results[0]
    if len(results) > 1:
        return results
        
    # 3. Fallback to regex for specific formats if brace counting failed
    tool_call_match = re.search(r"\{\s*\"action\"\s*:\s*\"tool_call\".*\}", text, re.DOTALL)
    if tool_call_match:
        try:
            return json.loads(tool_call_match.group(0))
        except json.JSONDecodeError:
            pass

    return None
