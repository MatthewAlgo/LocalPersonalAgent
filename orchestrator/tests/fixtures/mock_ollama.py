from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class MockOllama:
    requests: list[dict[str, Any]] = field(default_factory=list)
    _responses: list[tuple[int, dict[str, Any]]] = field(default_factory=list)

    def enqueue(self, *, status_code: int = 200, json_data: dict[str, Any] | None = None) -> None:
        if json_data is None:
            json_data = {"choices": [{"message": {"content": "ok"}}]}
        self._responses.append((status_code, json_data))

    def transport(self) -> httpx.MockTransport:
        def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content.decode() or "{}")
            self.requests.append(payload)
            status_code, json_data = self._responses.pop(0) if self._responses else (
                200,
                {"choices": [{"message": {"content": "ok"}}]},
            )
            return httpx.Response(status_code, json=json_data)

        return httpx.MockTransport(handler)
