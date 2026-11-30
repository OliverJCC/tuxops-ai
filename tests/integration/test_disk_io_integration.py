import pytest

from tuxops.agent.collectors.disk_io import (
    collect_disk_io_rates,
    read_diskstats,
)


def test_read_real_diskstats() -> None:
    devices = read_diskstats()

    assert devices

    for name, stats in devices.items():
        assert name == stats.device
        assert stats.bytes_read >= 0
        assert stats.bytes_written >= 0
        assert stats.io_in_progress >= 0


def test_collect_real_disk_io_rates() -> None:
    devices = read_diskstats()

    if not devices:
        pytest.skip("No block devices available")

    device = next(iter(devices))

    rates = collect_disk_io_rates(
        device,
        interval=0.5,
    )

    assert rates.device == device
    assert rates.elapsed_seconds > 0
    assert rates.read_iops >= 0
    assert rates.write_iops >= 0
    assert rates.read_bytes_per_second >= 0
    assert rates.write_bytes_per_second >= 0
    assert rates.busy_percent >= 0
    assert rates.average_queue_depth >= 0
