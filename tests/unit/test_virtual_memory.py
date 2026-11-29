from pathlib import Path

import pytest

from tuxops.agent.collectors.virtual_memory import (
    VirtualMemoryStats,
    calculate_vm_rates,
    collect_memory_pressure,
    collect_vm_rates,
    parse_memory_pressure,
    parse_vmstat,
    read_vmstat,
)

VALID_VMSTAT = """\
pgfault 10000
pgmajfault 100
pswpin 20
pswpout 40
oom_kill 0
nr_free_pages 123456
"""


VALID_PRESSURE = """\
some avg10=2.50 avg60=1.20 avg300=0.50 total=10000
full avg10=0.50 avg60=0.20 avg300=0.10 total=2000
"""


def test_parse_vmstat() -> None:
    result = parse_vmstat(VALID_VMSTAT)

    assert result.page_faults == 10000
    assert result.major_page_faults == 100
    assert result.minor_page_faults == 9900
    assert result.swap_in_pages == 20
    assert result.swap_out_pages == 40
    assert result.oom_kills == 0


def test_read_vmstat(tmp_path: Path) -> None:
    path = tmp_path / "vmstat"
    path.write_text(VALID_VMSTAT, encoding="utf-8")

    assert read_vmstat(path).page_faults == 10000


def test_calculate_vm_rates() -> None:
    previous = VirtualMemoryStats(1000, 10, 20, 30, 0)
    current = VirtualMemoryStats(1200, 20, 30, 50, 1)

    result = calculate_vm_rates(previous, current, 2.0)

    assert result.page_faults_per_second == pytest.approx(100.0)
    assert result.minor_faults_per_second == pytest.approx(95.0)
    assert result.major_faults_per_second == pytest.approx(5.0)
    assert result.swap_in_pages_per_second == pytest.approx(5.0)
    assert result.swap_out_pages_per_second == pytest.approx(10.0)
    assert result.oom_kills_delta == 1
    assert result.elapsed_seconds == 2.0


def test_no_counter_activity() -> None:
    snapshot = VirtualMemoryStats(1000, 10, 20, 30, 0)

    result = calculate_vm_rates(snapshot, snapshot, 1.0)

    assert result.page_faults_per_second == 0.0
    assert result.major_faults_per_second == 0.0
    assert result.oom_kills_delta == 0


@pytest.mark.parametrize(
    "content",
    [
        "",
        VALID_VMSTAT.replace("pgfault 10000\n", ""),
        VALID_VMSTAT.replace("pgfault 10000", "pgfault -1"),
        VALID_VMSTAT.replace("pgfault 10000", "pgfault invalid"),
        VALID_VMSTAT.replace("pgfault 10000", "pgfault 10000 2"),
        VALID_VMSTAT.replace("pgmajfault 100", "pgmajfault 20000"),
        VALID_VMSTAT + "pgfault 10000\n",
    ],
)
def test_invalid_vmstat(content: str) -> None:
    with pytest.raises(ValueError):
        parse_vmstat(content)


@pytest.mark.parametrize(
    "elapsed",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_elapsed(elapsed: float) -> None:
    snapshot = VirtualMemoryStats(1000, 10, 20, 30, 0)

    with pytest.raises(ValueError):
        calculate_vm_rates(snapshot, snapshot, elapsed)


def test_decreasing_counters() -> None:
    previous = VirtualMemoryStats(1000, 10, 20, 30, 0)
    current = VirtualMemoryStats(500, 10, 20, 30, 0)

    with pytest.raises(ValueError):
        calculate_vm_rates(previous, current, 1.0)


def test_inconsistent_page_faults() -> None:
    previous = VirtualMemoryStats(1000, 10, 20, 30, 0)
    current = VirtualMemoryStats(1010, 30, 20, 30, 0)

    with pytest.raises(ValueError):
        calculate_vm_rates(previous, current, 1.0)


@pytest.mark.parametrize("interval", [0.0, -1.0])
def test_invalid_sampling_interval(interval: float) -> None:
    with pytest.raises(ValueError):
        collect_vm_rates(interval)


def test_parse_memory_pressure() -> None:
    result = parse_memory_pressure(VALID_PRESSURE)

    assert result.some.avg10 == pytest.approx(2.5)
    assert result.some.avg60 == pytest.approx(1.2)
    assert result.some.total_microseconds == 10000
    assert result.full.avg10 == pytest.approx(0.5)
    assert result.full.total_microseconds == 2000


def test_collect_memory_pressure(tmp_path: Path) -> None:
    path = tmp_path / "memory"
    path.write_text(VALID_PRESSURE, encoding="utf-8")

    result = collect_memory_pressure(path)

    assert result.some.avg10 == pytest.approx(2.5)


@pytest.mark.parametrize(
    "content",
    [
        "",
        VALID_PRESSURE.replace("avg10=2.50", "avg10=-1"),
        VALID_PRESSURE.replace("avg10=2.50", "avg10=101"),
        VALID_PRESSURE.replace("avg10=2.50", "avg10=nan"),
        VALID_PRESSURE.replace("total=10000", "total=-1"),
        VALID_PRESSURE.replace("avg10=2.50", ""),
        VALID_PRESSURE.replace("avg10=2.50", "avg10"),
        VALID_PRESSURE + VALID_PRESSURE,
    ],
)
def test_invalid_memory_pressure(content: str) -> None:
    with pytest.raises(ValueError):
        parse_memory_pressure(content)
