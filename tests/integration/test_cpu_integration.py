from tuxops.agent.collectors.cpu import (
    collect_cpu_usage,
    read_cpu_times,
)


def test_read_real_cpu_times() -> None:
    result = read_cpu_times()

    assert result.total > 0
    assert result.idle_total >= 0
    assert result.total >= result.idle_total


def test_collect_real_cpu_usage() -> None:
    result = collect_cpu_usage(interval=0.5)

    assert 0.0 <= result <= 100.0
