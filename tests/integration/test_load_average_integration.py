from tuxops.agent.collectors.load_average import (
    collect_load_average,
)


def test_collect_real_load_average() -> None:
    result = collect_load_average()

    assert result.load_1m >= 0
    assert result.load_5m >= 0
    assert result.load_15m >= 0
    assert result.logical_cpus > 0


def test_real_task_statistics() -> None:
    result = collect_load_average()

    assert result.total_tasks > 0
    assert 0 <= result.runnable_tasks <= result.total_tasks
    assert result.last_pid >= 0


def test_real_normalized_load() -> None:
    result = collect_load_average()

    assert result.normalized_load_1m >= 0
    assert result.normalized_load_5m >= 0
    assert result.normalized_load_15m >= 0
