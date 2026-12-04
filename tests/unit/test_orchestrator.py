import time
from datetime import UTC
from threading import Barrier, Event, Lock

import pytest

from tuxops.agent.orchestrator import (
    CollectorSpec,
    MetricsOrchestrator,
    execute_collector,
)


def successful_collector() -> int:
    return 42


def failing_collector() -> object:
    raise RuntimeError("Simulated failure")


def test_execute_collector() -> None:
    spec = CollectorSpec(
        "example",
        successful_collector,
    )

    result = execute_collector(spec)

    assert result.name == "example"
    assert result.data == 42
    assert result.duration_seconds >= 0


def test_successful_snapshot() -> None:
    orchestrator = MetricsOrchestrator(
        (
            CollectorSpec("first", lambda: 10),
            CollectorSpec("second", lambda: 20),
        )
    )

    snapshot = orchestrator.collect()

    assert snapshot.status == "success"
    assert snapshot.successful_collectors == 2
    assert snapshot.failed_collectors == 0
    assert snapshot.errors == ()


def test_partial_failure() -> None:
    orchestrator = MetricsOrchestrator(
        (
            CollectorSpec(
                "healthy",
                successful_collector,
            ),
            CollectorSpec(
                "broken",
                failing_collector,
            ),
        )
    )

    snapshot = orchestrator.collect()

    assert snapshot.status == "partial"
    assert snapshot.successful_collectors == 1
    assert snapshot.failed_collectors == 1

    error = snapshot.errors[0]

    assert error.name == "broken"
    assert error.error_type == "RuntimeError"
    assert error.message == "Simulated failure"


def test_all_collectors_fail() -> None:
    orchestrator = MetricsOrchestrator(
        (
            CollectorSpec(
                "first",
                failing_collector,
            ),
            CollectorSpec(
                "second",
                failing_collector,
            ),
        )
    )

    snapshot = orchestrator.collect()

    assert snapshot.status == "failed"
    assert snapshot.successful_collectors == 0
    assert snapshot.failed_collectors == 2


def test_empty_registry() -> None:
    with pytest.raises(ValueError):
        MetricsOrchestrator(())


def test_duplicate_names() -> None:
    with pytest.raises(ValueError, match="unique"):
        MetricsOrchestrator(
            (
                CollectorSpec("cpu", lambda: 1),
                CollectorSpec("cpu", lambda: 2),
            )
        )


@pytest.mark.parametrize("name", ["", " ", "\t"])
def test_empty_collector_name(name: str) -> None:
    with pytest.raises(ValueError):
        MetricsOrchestrator((CollectorSpec(name, lambda: 1),))


@pytest.mark.parametrize("workers", [0, -1])
def test_invalid_worker_count(workers: int) -> None:
    with pytest.raises(ValueError):
        MetricsOrchestrator(
            (CollectorSpec("cpu", lambda: 1),),
            max_workers=workers,
        )


@pytest.mark.parametrize(
    "timeout",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_timeout(timeout: float) -> None:
    with pytest.raises(ValueError):
        MetricsOrchestrator(
            (CollectorSpec("cpu", lambda: 1),),
            timeout=timeout,
        )


def test_utc_timestamps() -> None:
    orchestrator = MetricsOrchestrator((CollectorSpec("cpu", lambda: 1),))

    snapshot = orchestrator.collect()

    assert snapshot.started_at.tzinfo == UTC
    assert snapshot.completed_at.tzinfo == UTC
    assert snapshot.duration_seconds >= 0


def test_result_order() -> None:
    orchestrator = MetricsOrchestrator(
        (
            CollectorSpec("third", lambda: 3),
            CollectorSpec("first", lambda: 1),
            CollectorSpec("second", lambda: 2),
        ),
        max_workers=3,
    )

    snapshot = orchestrator.collect()

    assert [result.name for result in snapshot.results] == ["third", "first", "second"]


def test_concurrent_execution() -> None:
    barrier = Barrier(3)

    def synchronized_collector() -> int:
        barrier.wait(timeout=3)
        return 1

    orchestrator = MetricsOrchestrator(
        tuple(
            CollectorSpec(
                f"collector-{index}",
                synchronized_collector,
            )
            for index in range(3)
        ),
        max_workers=3,
        timeout=5.0,
    )

    snapshot = orchestrator.collect()

    assert snapshot.status == "success"
    assert snapshot.successful_collectors == 3


def test_worker_limit() -> None:
    lock = Lock()

    active = 0
    maximum_active = 0

    def collector() -> int:
        nonlocal active, maximum_active

        with lock:
            active += 1
            maximum_active = max(
                maximum_active,
                active,
            )

        try:
            time.sleep(0.02)
            return 1
        finally:
            with lock:
                active -= 1

    orchestrator = MetricsOrchestrator(
        tuple(
            CollectorSpec(
                f"collector-{index}",
                collector,
            )
            for index in range(6)
        ),
        max_workers=2,
    )

    snapshot = orchestrator.collect()

    assert snapshot.status == "success"
    assert 1 <= maximum_active <= 2


def test_soft_timeout() -> None:
    finished = Event()

    def slow_collector() -> int:
        time.sleep(0.15)
        finished.set()
        return 42

    orchestrator = MetricsOrchestrator(
        (
            CollectorSpec(
                "slow",
                slow_collector,
            ),
        ),
        timeout=0.02,
    )

    snapshot = orchestrator.collect()

    assert snapshot.status == "failed"
    assert snapshot.errors[0].error_type == ("TimeoutError")

    assert finished.is_set()


def test_repeated_collection() -> None:
    orchestrator = MetricsOrchestrator((CollectorSpec("test", lambda: 10),))

    first = orchestrator.collect()
    second = orchestrator.collect()

    assert first.status == "success"
    assert second.status == "success"
    assert first.results[0].data == (second.results[0].data)
