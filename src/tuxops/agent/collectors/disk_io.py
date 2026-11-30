import math
import time
from dataclasses import dataclass
from pathlib import Path

SECTOR_SIZE_BYTES = 512


@dataclass(frozen=True, slots=True)
class DiskIOStats:
    major: int
    minor: int
    device: str
    reads_completed: int
    reads_merged: int
    sectors_read: int
    read_time_ms: int
    writes_completed: int
    writes_merged: int
    sectors_written: int
    write_time_ms: int
    io_in_progress: int
    io_time_ms: int
    weighted_io_time_ms: int

    @property
    def bytes_read(self) -> int:
        return self.sectors_read * SECTOR_SIZE_BYTES

    @property
    def bytes_written(self) -> int:
        return self.sectors_written * SECTOR_SIZE_BYTES


@dataclass(frozen=True, slots=True)
class DiskIORates:
    device: str
    read_bytes_per_second: float
    write_bytes_per_second: float
    read_iops: float
    write_iops: float
    read_latency_ms: float | None
    write_latency_ms: float | None
    busy_percent: float
    average_queue_depth: float
    io_in_progress: int
    elapsed_seconds: float


def parse_diskstats(content: str) -> dict[str, DiskIOStats]:
    """Parse cumulative Linux block device statistics."""
    devices: dict[str, DiskIOStats] = {}

    for line in content.splitlines():
        if not line.strip():
            continue

        fields = line.split()

        if len(fields) < 14:
            raise ValueError("Invalid diskstats format")

        major = int(fields[0])
        minor = int(fields[1])
        device = fields[2]

        if major < 0 or minor < 0:
            raise ValueError("Invalid device identifiers")

        if device in devices:
            raise ValueError(f"Duplicate block device: {device}")

        counters = [int(value) for value in fields[3:14]]

        if any(value < 0 for value in counters):
            raise ValueError(f"Negative disk counter: {device}")

        devices[device] = DiskIOStats(
            major,
            minor,
            device,
            *counters,
        )

    return devices


def read_diskstats(
    path: Path = Path("/proc/diskstats"),
) -> dict[str, DiskIOStats]:
    """Read block device counters from the Linux kernel."""
    return parse_diskstats(path.read_text(encoding="utf-8"))


def calculate_disk_io_rates(
    previous: DiskIOStats,
    current: DiskIOStats,
    elapsed: float,
) -> DiskIORates:
    """Calculate block device activity between snapshots."""
    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Elapsed time must be finite and positive")

    previous_identity = (
        previous.major,
        previous.minor,
        previous.device,
    )

    current_identity = (
        current.major,
        current.minor,
        current.device,
    )

    if previous_identity != current_identity:
        raise ValueError("Cannot compare different block devices")

    reads = current.reads_completed - previous.reads_completed
    writes = current.writes_completed - previous.writes_completed

    read_bytes = current.bytes_read - previous.bytes_read
    write_bytes = current.bytes_written - previous.bytes_written

    read_time = current.read_time_ms - previous.read_time_ms
    write_time = current.write_time_ms - previous.write_time_ms

    io_time = current.io_time_ms - previous.io_time_ms

    weighted_time = current.weighted_io_time_ms - previous.weighted_io_time_ms

    deltas = (
        reads,
        writes,
        read_bytes,
        write_bytes,
        read_time,
        write_time,
        io_time,
        weighted_time,
    )

    if any(delta < 0 for delta in deltas):
        raise ValueError("Disk I/O counters decreased")

    elapsed_ms = elapsed * 1000

    busy_percent = io_time / elapsed_ms * 100

    return DiskIORates(
        device=current.device,
        read_bytes_per_second=read_bytes / elapsed,
        write_bytes_per_second=write_bytes / elapsed,
        read_iops=reads / elapsed,
        write_iops=writes / elapsed,
        read_latency_ms=read_time / reads if reads else None,
        write_latency_ms=write_time / writes if writes else None,
        busy_percent=busy_percent,
        average_queue_depth=weighted_time / elapsed_ms,
        io_in_progress=current.io_in_progress,
        elapsed_seconds=elapsed,
    )


def collect_disk_io_rates(
    device: str,
    interval: float = 1.0,
    path: Path = Path("/proc/diskstats"),
) -> DiskIORates:
    """Collect I/O activity for a selected block device."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("Sampling interval must be finite and positive")

    previous = read_diskstats(path)

    if device not in previous:
        raise ValueError(f"Unknown block device: {device}")

    started = time.monotonic()

    time.sleep(interval)

    current = read_diskstats(path)

    elapsed = time.monotonic() - started

    if device not in current:
        raise ValueError(f"Block device disappeared: {device}")

    return calculate_disk_io_rates(
        previous[device],
        current[device],
        elapsed,
    )
