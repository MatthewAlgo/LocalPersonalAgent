from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Callable


@dataclass(frozen=True)
class RunEvent:
    kind: str
    payload: dict[str, Any]
    critical: bool = False


class RunEventBatcher:
    def __init__(self, publish: Callable[[RunEvent], None], capacity: int = 32) -> None:
        self._publish = publish
        self._capacity = capacity
        self._buffer: RunEvent | None = None
        self._count = 0

    def record(self, event: RunEvent) -> None:
        if event.critical:
            self._flush_buffer()
            self._publish(event)
            self._count = 0
            return

        if self._buffer is None:
            self._buffer = event
            self._count = 1
            return

        self._buffer = replace(event, critical=False)
        self._count += 1

        if self._count >= self._capacity:
            self._flush_buffer()

    def flush(self) -> None:
        self._flush_buffer()

    def _flush_buffer(self) -> None:
        if self._buffer is None:
            return

        self._publish(self._buffer)
        self._buffer = None
        self._count = 0
