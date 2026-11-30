import math
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass(frozen=True, slots=True)
class ProcessStats:
    pid: int
    name: str
    state: str
    ppid: int
    minor_faults: int
    major_faults: int
    user_ticks: int
    system_ticks: int
    threads: int
    start_time_ticks: int
    virtual_memory_bytes: int
    resident_memory_bytes: int

    @property
    def total_cpu_ticks(self) -> int:
        return self.user_ticks + self.system_ticks

    @property
    def identity(self) -> tuple[int, int]:
        return self.pid, self.start_time_ticks


@dataclass(frozen=True, slots=True)
class ProcessUsage:
    process: ProcessStats
    cpu_percent: float
    minor_faults_per_second: float
    major_faults_per_second: float
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class ProcessIO:
    read_bytes: int
    write_bytes: int
    read_syscalls: int
    write_syscalls: int


def parse_process_stat(
    content: str,
    page_size: int,
) -> ProcessStats:
    """Parse Linux process statistics."""
    if page_size <= 0:
        raise ValueError("Page size must be positive")

    opening = content.find("(")
    closing = content.rfind(")")

    if opening < 1 or closing <= opening:
        raise ValueError("Invalid process name format")

    pid = int(content[:opening].strip())
    name = content[opening + 1 : closing]

    fields = content[closing + 1 :].split()

    if len(fields) < 22:
        raise ValueError("Incomplete process statistics")

    state = fields[0]
    ppid = int(fields[1])

    minor_faults = int(fields[7])
    major_faults = int(fields[9])

    user_ticks = int(fields[11])
    system_ticks = int(fields[12])

    threads = int(fields[17])
    start_time_ticks = int(fields[19])

    virtual_memory = int(fields[20])
    resident_pages = int(fields[21])

    counters = (
        ppid,
        minor_faults,
        major_faults,
        user_ticks,
        system_ticks,
        start_time_ticks,
        virtual_memory,
        resident_pages,
    )

    if pid <= 0 or threads <= 0:
        raise ValueError("Invalid process identifiers or threads")

    if len(state) != 1:
        raise ValueError("Invalid process state")

    if any(value < 0 for value in counters):
        raise ValueError("Negative process statistic")

    return ProcessStats(
        pid=pid,
        name=name,
        state=state,
        ppid=ppid,
        minor_faults=minor_faults,
        major_faults=major_faults,
        user_ticks=user_ticks,
        system_ticks=system_ticks,
        threads=threads,
        start_time_ticks=start_time_ticks,
        virtual_memory_bytes=virtual_memory,
        resident_memory_bytes=resident_pages * page_size,
    )


def read_process(
    pid: int,
    proc_root: Path = Path("/proc"),
    page_size: int | None = None,
) -> ProcessStats:
    """Read statistics for a single Linux process."""
    if pid <= 0:
        raise ValueError("PID must be positive")

    if page_size is None:
        page_size = os.sysconf("SC_PAGE_SIZE")

    path = proc_root / str(pid) / "stat"

    content = path.read_text(
        encoding="utf-8",
        errors="replace",
    )

    result = parse_process_stat(content, page_size)

    if result.pid != pid:
        raise ValueError("Unexpected process PID")

    return result


def iter_process_ids(
    proc_root: Path = Path("/proc"),
) -> Iterator[int]:
    """Yield visible Linux process identifiers."""
    for entry in proc_root.iterdir():
        if entry.name.isascii() and entry.name.isdecimal():
            pid = int(entry.name)

            if pid > 0:
                yield pid


def collect_process_snapshot(
    proc_root: Path = Path("/proc"),
) -> dict[int, ProcessStats]:
    """Collect statistics for accessible Linux processes."""
    processes: dict[int, ProcessStats] = {}

    page_size = os.sysconf("SC_PAGE_SIZE")

    for pid in iter_process_ids(proc_root):
        try:
            process = read_process(
                pid,
                proc_root,
                page_size,
            )
        except (
            FileNotFoundError,
            ProcessLookupError,
            PermissionError,
        ):
            continue

        processes[pid] = process

    return processes


def calculate_process_usage(
    previous: ProcessStats,
    current: ProcessStats,
    elapsed: float,
    clock_ticks: int,
) -> ProcessUsage:
    """Calculate process resource activity between snapshots."""
    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Elapsed time must be finite and positive")

    if clock_ticks <= 0:
        raise ValueError("Clock ticks must be positive")

    if previous.identity != current.identity:
        raise ValueError("Process identity changed")

    user_delta = current.user_ticks - previous.user_ticks

    system_delta = current.system_ticks - previous.system_ticks

    minor_delta = current.minor_faults - previous.minor_faults

    major_delta = current.major_faults - previous.major_faults

    deltas = (
        user_delta,
        system_delta,
        minor_delta,
        major_delta,
    )

    if any(delta < 0 for delta in deltas):
        raise ValueError("Process counters decreased")

    cpu_seconds = (user_delta + system_delta) / clock_ticks

    return ProcessUsage(
        process=current,
        cpu_percent=cpu_seconds / elapsed * 100,
        minor_faults_per_second=minor_delta / elapsed,
        major_faults_per_second=major_delta / elapsed,
        elapsed_seconds=elapsed,
    )


def calculate_snapshot_usage(
    previous: dict[int, ProcessStats],
    current: dict[int, ProcessStats],
    elapsed: float,
    clock_ticks: int,
) -> tuple[ProcessUsage, ...]:
    """Calculate usage for processes present in both snapshots."""
    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Elapsed time must be finite and positive")

    if clock_ticks <= 0:
        raise ValueError("Clock ticks must be positive")

    usage: list[ProcessUsage] = []

    for pid in previous.keys() & current.keys():
        old = previous[pid]
        new = current[pid]

        if old.identity != new.identity:
            continue

        usage.append(
            calculate_process_usage(
                old,
                new,
                elapsed,
                clock_ticks,
            )
        )

    return tuple(usage)


def collect_process_usage(
    interval: float = 1.0,
    proc_root: Path = Path("/proc"),
) -> tuple[ProcessUsage, ...]:
    """Collect resource usage for visible Linux processes."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("Sampling interval must be finite and positive")

    clock_ticks = os.sysconf("SC_CLK_TCK")

    previous = collect_process_snapshot(proc_root)
    started = time.monotonic()

    time.sleep(interval)

    current = collect_process_snapshot(proc_root)
    elapsed = time.monotonic() - started

    return calculate_snapshot_usage(
        previous,
        current,
        elapsed,
        clock_ticks,
    )


def top_processes(
    processes: tuple[ProcessUsage, ...],
    metric: Literal["cpu", "memory", "major_faults"] = "cpu",
    limit: int = 10,
) -> tuple[ProcessUsage, ...]:
    """Return processes ranked by a selected resource metric."""
    if limit <= 0:
        raise ValueError("Process limit must be positive")

    def sort_key(item: ProcessUsage) -> float:
        if metric == "cpu":
            return item.cpu_percent

        if metric == "memory":
            return float(item.process.resident_memory_bytes)

        if metric == "major_faults":
            return item.major_faults_per_second

        raise ValueError("Unsupported process ranking metric")

    if metric not in ("cpu", "memory", "major_faults"):
        raise ValueError("Unsupported process ranking metric")

    ranked = sorted(
        processes,
        key=sort_key,
        reverse=True,
    )

    return tuple(ranked[:limit])


def collect_process_io(
    pid: int,
    proc_root: Path = Path("/proc"),
) -> ProcessIO:
    """Collect process-level I/O accounting statistics."""
    if pid <= 0:
        raise ValueError("PID must be positive")

    path = proc_root / str(pid) / "io"

    content = path.read_text(encoding="utf-8")

    required = {
        "read_bytes",
        "write_bytes",
        "syscr",
        "syscw",
    }

    values: dict[str, int] = {}

    for line in content.splitlines():
        key, separator, raw_value = line.partition(":")

        if not separator or key not in required:
            continue

        if key in values:
            raise ValueError(f"Duplicate process I/O field: {key}")

        value = int(raw_value.strip())

        if value < 0:
            raise ValueError("Negative process I/O counter")

        values[key] = value

    if required - values.keys():
        raise ValueError("Missing process I/O fields")

    return ProcessIO(
        read_bytes=values["read_bytes"],
        write_bytes=values["write_bytes"],
        read_syscalls=values["syscr"],
        write_syscalls=values["syscw"],
    )


def count_process_file_descriptors(
    pid: int,
    proc_root: Path = Path("/proc"),
) -> int:
    """Count visible open file descriptors for a process."""
    if pid <= 0:
        raise ValueError("PID must be positive")

    path = proc_root / str(pid) / "fd"

    return sum(1 for entry in path.iterdir() if entry.name.isdecimal())
