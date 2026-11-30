from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from tuxops.agent.collectors.disk_io import (
    DiskIOStats,
    calculate_disk_io_rates,
    collect_disk_io_rates,
    parse_diskstats,
    read_diskstats,
)

VALID_DISKSTATS = """\
8 0 sda 100 5 1000 200 50 2 500 100 0 150 300
8 48 sdd 200 8 2000 400 100 4 1000 200 1 300 600
"""


@pytest.fixture
def previous_stats() -> DiskIOStats:
    return parse_diskstats(VALID_DISKSTATS)["sdd"]


@pytest.fixture
def current_stats(previous_stats: DiskIOStats) -> DiskIOStats:
    return replace(
        previous_stats,
        reads_completed=300,
        writes_completed=150,
        sectors_read=4000,
        sectors_written=2000,
        read_time_ms=900,
        write_time_ms=400,
        io_time_ms=800,
        weighted_io_time_ms=2100,
        io_in_progress=2,
    )


def test_parse_diskstats() -> None:
    devices = parse_diskstats(VALID_DISKSTATS)

    assert set(devices) == {"sda", "sdd"}
    assert devices["sdd"].major == 8
    assert devices["sdd"].minor == 48
    assert devices["sdd"].reads_completed == 200
    assert devices["sdd"].writes_completed == 100


def test_byte_conversion(previous_stats: DiskIOStats) -> None:
    assert previous_stats.bytes_read == 2000 * 512
    assert previous_stats.bytes_written == 1000 * 512


def test_additional_kernel_fields() -> None:
    content = "8 0 sda 100 5 1000 200 50 2 500 100 0 150 300 0 0 0 0"

    result = parse_diskstats(content)

    assert result["sda"].reads_completed == 100


def test_empty_diskstats() -> None:
    assert parse_diskstats("") == {}


def test_read_diskstats(tmp_path: Path) -> None:
    path = tmp_path / "diskstats"
    path.write_text(VALID_DISKSTATS, encoding="utf-8")

    assert len(read_diskstats(path)) == 2


def test_missing_diskstats(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_diskstats(tmp_path / "nonexistent")


def test_calculate_throughput(
    previous_stats: DiskIOStats,
    current_stats: DiskIOStats,
) -> None:
    rates = calculate_disk_io_rates(previous_stats, current_stats, 2.0)

    assert rates.read_bytes_per_second == pytest.approx(512000)
    assert rates.write_bytes_per_second == pytest.approx(256000)


def test_calculate_iops(
    previous_stats: DiskIOStats,
    current_stats: DiskIOStats,
) -> None:
    rates = calculate_disk_io_rates(previous_stats, current_stats, 2.0)

    assert rates.read_iops == pytest.approx(50.0)
    assert rates.write_iops == pytest.approx(25.0)


def test_calculate_latency(
    previous_stats: DiskIOStats,
    current_stats: DiskIOStats,
) -> None:
    rates = calculate_disk_io_rates(previous_stats, current_stats, 2.0)

    assert rates.read_latency_ms == pytest.approx(5.0)
    assert rates.write_latency_ms == pytest.approx(4.0)


def test_calculate_busy_time(
    previous_stats: DiskIOStats,
    current_stats: DiskIOStats,
) -> None:
    rates = calculate_disk_io_rates(previous_stats, current_stats, 2.0)

    assert rates.busy_percent == pytest.approx(25.0)


def test_calculate_queue_depth(
    previous_stats: DiskIOStats,
    current_stats: DiskIOStats,
) -> None:
    rates = calculate_disk_io_rates(previous_stats, current_stats, 2.0)

    assert rates.average_queue_depth == pytest.approx(0.75)
    assert rates.io_in_progress == 2


def test_idle_device(previous_stats: DiskIOStats) -> None:
    rates = calculate_disk_io_rates(previous_stats, previous_stats, 1.0)

    assert rates.read_iops == 0.0
    assert rates.write_iops == 0.0
    assert rates.busy_percent == 0.0
    assert rates.read_latency_ms is None
    assert rates.write_latency_ms is None


def test_decreasing_io_gauge(
    previous_stats: DiskIOStats,
) -> None:
    current = replace(previous_stats, io_in_progress=0)

    rates = calculate_disk_io_rates(previous_stats, current, 1.0)

    assert rates.io_in_progress == 0


def test_different_devices(
    previous_stats: DiskIOStats,
) -> None:
    current = replace(previous_stats, device="sda")

    with pytest.raises(ValueError, match="different block devices"):
        calculate_disk_io_rates(previous_stats, current, 1.0)


@pytest.mark.parametrize(
    "elapsed",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_elapsed(
    previous_stats: DiskIOStats,
    elapsed: float,
) -> None:
    with pytest.raises(ValueError):
        calculate_disk_io_rates(previous_stats, previous_stats, elapsed)


def test_counter_reset(previous_stats: DiskIOStats) -> None:
    current = replace(previous_stats, reads_completed=0)

    with pytest.raises(ValueError, match="counters decreased"):
        calculate_disk_io_rates(previous_stats, current, 1.0)


@pytest.mark.parametrize(
    "content",
    [
        "invalid",
        "8 0 sda 100 5",
        "-1 0 sda 100 5 1000 200 50 2 500 100 0 150 300",
        "8 0 sda -1 5 1000 200 50 2 500 100 0 150 300",
        "8 0 sda abc 5 1000 200 50 2 500 100 0 150 300",
        VALID_DISKSTATS + VALID_DISKSTATS,
    ],
)
def test_invalid_diskstats(content: str) -> None:
    with pytest.raises(ValueError):
        parse_diskstats(content)


@pytest.mark.parametrize(
    "interval",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_sampling_interval(interval: float) -> None:
    with pytest.raises(ValueError):
        collect_disk_io_rates("sdd", interval)


def test_unknown_device() -> None:
    with (
        patch(
            "tuxops.agent.collectors.disk_io.read_diskstats",
            return_value={},
        ),
        pytest.raises(ValueError, match="Unknown block device"),
    ):
        collect_disk_io_rates("sdd")


def test_disappearing_device(
    previous_stats: DiskIOStats,
) -> None:
    with (
        patch(
            "tuxops.agent.collectors.disk_io.read_diskstats",
            side_effect=[{"sdd": previous_stats}, {}],
        ),
        patch("tuxops.agent.collectors.disk_io.time.sleep"),
        pytest.raises(ValueError, match="Block device disappeared"),
    ):
        collect_disk_io_rates("sdd")


def test_collect_disk_io_rates(
    previous_stats: DiskIOStats,
    current_stats: DiskIOStats,
) -> None:
    with (
        patch(
            "tuxops.agent.collectors.disk_io.read_diskstats",
            side_effect=[
                {"sdd": previous_stats},
                {"sdd": current_stats},
            ],
        ),
        patch(
            "tuxops.agent.collectors.disk_io.time.monotonic",
            side_effect=[10.0, 12.0],
        ),
        patch("tuxops.agent.collectors.disk_io.time.sleep") as mock_sleep,
    ):
        result = collect_disk_io_rates("sdd", 2.0)

    mock_sleep.assert_called_once_with(2.0)

    assert result.elapsed_seconds == 2.0
    assert result.read_iops == pytest.approx(50.0)
