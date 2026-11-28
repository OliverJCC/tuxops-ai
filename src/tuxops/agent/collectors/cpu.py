import math
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CpuTimes:
    user: int
    nice: int
    system: int
    idle: int
    iowait: int
    irq: int
    softirq: int
    steal: int

    @property
    def total(self) -> int:
        return (
            self.user
            + self.nice
            + self.system
            + self.idle
            + self.iowait
            + self.irq
            + self.softirq
            + self.steal
        )

    @property
    def idle_total(self) -> int:
        return self.idle + self.iowait


def parse_cpu_times(line: str) -> CpuTimes:
    """Parse the aggregate CPU line from /proc/stat."""
    fields = line.split()

    if len(fields) < 9 or fields[0] != "cpu":
        raise ValueError("Invalid aggregate CPU statistics")

    values = [int(value) for value in fields[1:9]]

    if any(value < 0 for value in values):
        raise ValueError("CPU counters cannot be negative")

    return CpuTimes(*values)


def read_cpu_times(
    path: Path = Path("/proc/stat"),
) -> CpuTimes:
    """Read aggregate CPU counters from the Linux kernel."""
    with path.open("r", encoding="utf-8") as file:
        line = file.readline()

    return parse_cpu_times(line)


def calculate_cpu_usage(
    previous: CpuTimes,
    current: CpuTimes,
) -> float:
    """Calculate CPU utilization between two snapshots."""
    total_delta = current.total - previous.total
    idle_delta = current.idle_total - previous.idle_total

    if total_delta <= 0:
        raise ValueError("Invalid CPU sampling interval")

    if not 0 <= idle_delta <= total_delta:
        raise ValueError("Inconsistent CPU counters")

    return (total_delta - idle_delta) / total_delta * 100


def collect_cpu_usage(interval: float = 1.0) -> float:
    """Collect CPU utilization over a sampling interval."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("Sampling interval must be finite and positive")

    previous = read_cpu_times()

    time.sleep(interval)

    current = read_cpu_times()

    return calculate_cpu_usage(previous, current)
