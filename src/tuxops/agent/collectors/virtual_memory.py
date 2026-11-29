import math
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class VirtualMemoryStats:
    page_faults: int
    major_page_faults: int
    swap_in_pages: int
    swap_out_pages: int
    oom_kills: int

    @property
    def minor_page_faults(self) -> int:
        return self.page_faults - self.major_page_faults


@dataclass(frozen=True, slots=True)
class VirtualMemoryRates:
    page_faults_per_second: float
    minor_faults_per_second: float
    major_faults_per_second: float
    swap_in_pages_per_second: float
    swap_out_pages_per_second: float
    oom_kills_delta: int
    elapsed_seconds: float


REQUIRED_FIELDS = (
    "pgfault",
    "pgmajfault",
    "pswpin",
    "pswpout",
    "oom_kill",
)


def parse_vmstat(content: str) -> VirtualMemoryStats:
    """Parse cumulative Linux virtual memory counters."""
    values: dict[str, int] = {}

    for line in content.splitlines():
        parts = line.split()

        if not parts or parts[0] not in REQUIRED_FIELDS:
            continue

        if len(parts) != 2:
            raise ValueError(f"Invalid vmstat field: {line}")

        key, raw_value = parts

        if key in values:
            raise ValueError(f"Duplicate vmstat field: {key}")

        value = int(raw_value)

        if value < 0:
            raise ValueError(f"Negative vmstat counter: {key}")

        values[key] = value

    missing = set(REQUIRED_FIELDS) - values.keys()

    if missing:
        fields = ", ".join(sorted(missing))
        raise ValueError(f"Missing vmstat fields: {fields}")

    if values["pgmajfault"] > values["pgfault"]:
        raise ValueError("Major page faults exceed total page faults")

    return VirtualMemoryStats(
        page_faults=values["pgfault"],
        major_page_faults=values["pgmajfault"],
        swap_in_pages=values["pswpin"],
        swap_out_pages=values["pswpout"],
        oom_kills=values["oom_kill"],
    )


def read_vmstat(
    path: Path = Path("/proc/vmstat"),
) -> VirtualMemoryStats:
    """Read virtual memory statistics from the Linux kernel."""
    return parse_vmstat(path.read_text(encoding="utf-8"))


def calculate_vm_rates(
    previous: VirtualMemoryStats,
    current: VirtualMemoryStats,
    elapsed: float,
) -> VirtualMemoryRates:
    """Calculate virtual memory activity between snapshots."""
    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Elapsed time must be finite and positive")

    faults_delta = current.page_faults - previous.page_faults

    major_delta = current.major_page_faults - previous.major_page_faults

    swap_in_delta = current.swap_in_pages - previous.swap_in_pages

    swap_out_delta = current.swap_out_pages - previous.swap_out_pages

    oom_delta = current.oom_kills - previous.oom_kills

    deltas = (
        faults_delta,
        major_delta,
        swap_in_delta,
        swap_out_delta,
        oom_delta,
    )

    if any(delta < 0 for delta in deltas):
        raise ValueError("Virtual memory counters decreased")

    if major_delta > faults_delta:
        raise ValueError("Inconsistent page fault counters")

    minor_delta = faults_delta - major_delta

    return VirtualMemoryRates(
        page_faults_per_second=faults_delta / elapsed,
        minor_faults_per_second=minor_delta / elapsed,
        major_faults_per_second=major_delta / elapsed,
        swap_in_pages_per_second=swap_in_delta / elapsed,
        swap_out_pages_per_second=swap_out_delta / elapsed,
        oom_kills_delta=oom_delta,
        elapsed_seconds=elapsed,
    )


def collect_vm_rates(
    interval: float = 1.0,
) -> VirtualMemoryRates:
    """Collect virtual memory activity over a sampling interval."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("Sampling interval must be finite and positive")

    previous = read_vmstat()
    started = time.monotonic()

    time.sleep(interval)

    current = read_vmstat()
    elapsed = time.monotonic() - started

    return calculate_vm_rates(previous, current, elapsed)


@dataclass(frozen=True, slots=True)
class PressureStats:
    avg10: float
    avg60: float
    avg300: float
    total_microseconds: int


@dataclass(frozen=True, slots=True)
class MemoryPressure:
    some: PressureStats
    full: PressureStats


def parse_memory_pressure(content: str) -> MemoryPressure:
    """Parse Linux memory pressure stall information."""
    result: dict[str, PressureStats] = {}

    for line in content.splitlines():
        parts = line.split()

        if not parts or parts[0] not in ("some", "full"):
            continue

        category = parts[0]

        if category in result:
            raise ValueError(f"Duplicate pressure category: {category}")

        values: dict[str, str] = {}

        for field in parts[1:]:
            key, separator, value = field.partition("=")

            if not separator or key in values:
                raise ValueError(f"Invalid pressure field: {field}")

            values[key] = value

        required = {"avg10", "avg60", "avg300", "total"}

        if not required.issubset(values):
            raise ValueError("Missing pressure fields")

        avg10 = float(values["avg10"])
        avg60 = float(values["avg60"])
        avg300 = float(values["avg300"])
        total = int(values["total"])

        averages = (avg10, avg60, avg300)

        if any(not 0 <= value <= 100 for value in averages):
            raise ValueError("Invalid pressure average")

        if total < 0:
            raise ValueError("Negative pressure counter")

        result[category] = PressureStats(
            avg10=avg10,
            avg60=avg60,
            avg300=avg300,
            total_microseconds=total,
        )

    if "some" not in result or "full" not in result:
        raise ValueError("Missing memory pressure categories")

    return MemoryPressure(
        some=result["some"],
        full=result["full"],
    )


def collect_memory_pressure(
    path: Path = Path("/proc/pressure/memory"),
) -> MemoryPressure:
    """Collect Linux memory pressure stall information."""
    return parse_memory_pressure(path.read_text(encoding="utf-8"))
