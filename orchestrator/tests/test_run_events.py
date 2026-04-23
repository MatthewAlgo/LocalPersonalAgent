from src.run_events import RunEvent, RunEventBatcher


def test_run_events_coalesce_non_critical_updates():
    published = []
    batcher = RunEventBatcher(published.append, capacity=4)

    batcher.record(RunEvent(kind="progress", payload={"step": 1}))
    batcher.record(RunEvent(kind="progress", payload={"step": 2}))
    batcher.flush()

    assert published == [RunEvent(kind="progress", payload={"step": 2}, critical=False)]


def test_run_events_preserve_milestones():
    published = []
    batcher = RunEventBatcher(published.append, capacity=4)

    batcher.record(RunEvent(kind="progress", payload={"step": 1}))
    batcher.record(RunEvent(kind="milestone", payload={"phase": "started"}, critical=True))
    batcher.record(RunEvent(kind="progress", payload={"step": 2}))
    batcher.flush()

    assert published == [
        RunEvent(kind="progress", payload={"step": 1}, critical=False),
        RunEvent(kind="milestone", payload={"phase": "started"}, critical=True),
        RunEvent(kind="progress", payload={"step": 2}, critical=False),
    ]
