from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque, Generic, TypeVar


T = TypeVar("T")


class QueueCapacityError(RuntimeError):
    pass


@dataclass
class BoundedQueue(Generic[T]):
    capacity: int

    def __post_init__(self) -> None:
        if self.capacity < 1:
            raise ValueError("capacity must be at least 1")
        self._items: Deque[T] = deque()

    def put(self, item: T) -> None:
        if len(self._items) >= self.capacity:
            raise QueueCapacityError("queue is at capacity")
        self._items.append(item)

    def get(self) -> T:
        return self._items.popleft()

    def discard(self, item: T) -> bool:
        try:
            self._items.remove(item)
            return True
        except ValueError:
            return False

    def __len__(self) -> int:
        return len(self._items)
