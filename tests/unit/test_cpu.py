from pathlib import Path

import pytest

from tuxops.agent.collectors.cpu import (
    CpuTimes,
    calculate_cpu_usage,
    collect_cpu_usage,
    parse_cpu_times,
    read_cpu_times,
)


def test_parse_cpu_times() -> None:
    line = "cpu 100 0 50 800 20 5 10 0 7 2"

    result = parse_cpu_times(line)

    assert result.user == 100
    assert result.system == 50
    assert result.idle == 800
    assert result.iowait == 20
    assert result.total == 985
    assert result.idle_total == 820


@pytest.mark.parametrize(
    "line",
    [
        "",
        "cpu0 100 0 50 800 20 5 10 0",
        "cpu 100 0 50",
        "cpu abc 0 50 800 20 5 10 0",
        "cpu -100 0 50 800 20 5 10 0",
    ],
)
def test_parse_invalid_cpu_times(line: str) -> None:
    with pytest.raises(ValueError):
        parse_cpu_times(line)


def test_read_cpu_times(tmp_path: Path) -> None:
    path = tmp_path / "stat"

    path.write_text(
        "cpu 100 0 50 800 20 5 10 0 0 0\n",
        encoding="utf-8",
    )

    result = read_cpu_times(path)

    assert result.user == 100
    assert result.idle == 800


def test_calculate_cpu_usage() -> None:
    previous = CpuTimes(150, 0, 50, 800, 0, 0, 0, 0)
    current = CpuTimes(180, 0, 70, 950, 0, 0, 0, 0)

    result = calculate_cpu_usage(previous, current)

    assert result == pytest.approx(25.0)


def test_calculate_idle_cpu() -> None:
    previous = CpuTimes(100, 0, 0, 800, 0, 0, 0, 0)
    current = CpuTimes(100, 0, 0, 900, 0, 0, 0, 0)

    assert calculate_cpu_usage(previous, current) == 0.0


def test_calculate_fully_busy_cpu() -> None:
    previous = CpuTimes(100, 0, 0, 800, 0, 0, 0, 0)
    current = CpuTimes(200, 0, 0, 800, 0, 0, 0, 0)

    assert calculate_cpu_usage(previous, current) == 100.0


def test_calculate_invalid_interval() -> None:
    snapshot = CpuTimes(100, 0, 0, 800, 0, 0, 0, 0)

    with pytest.raises(ValueError):
        calculate_cpu_usage(snapshot, snapshot)


def test_calculate_inconsistent_counters() -> None:
    previous = CpuTimes(100, 0, 0, 800, 0, 0, 0, 0)
    current = CpuTimes(90, 0, 0, 900, 0, 0, 0, 0)

    with pytest.raises(ValueError):
        calculate_cpu_usage(previous, current)


@pytest.mark.parametrize("interval", [0.0, -1.0, float("nan"), float("inf")])
def test_invalid_sampling_interval(interval: float) -> None:
    with pytest.raises(ValueError):
        collect_cpu_usage(interval)
