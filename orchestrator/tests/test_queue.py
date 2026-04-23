import pytest

from src.queue import BoundedQueue, QueueCapacityError


def test_queue_rejects_over_capacity():
    queue = BoundedQueue(capacity=2)

    queue.put("one")
    queue.put("two")

    with pytest.raises(QueueCapacityError):
        queue.put("three")
