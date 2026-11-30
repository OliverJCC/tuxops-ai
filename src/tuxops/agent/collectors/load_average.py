import math
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class LoadAverageInfo:
    load_1m: float
    load_5m: float
    load_15m: float
    runnable_tasks: int
    total_tasks: int
    last_pid: int
    logical_cpus: int

    @property
    def normalized_load_1m(self) -> float:
        return self.load_1m / self.logical_cpus

    @property
    def normalized_load_5m(self) -> float:
        return self.load_5m / self.logical_cpus

    @property
    def normalized_load_15m(self) -> float:
        return self.load_15m / self.logical_cpus


def parse_loadavg(
    content: str,
    logical_cpus: int,
) -> LoadAverageInfo:
    """Parse Linux load average statistics."""
    if logical_cpus <= 0:
        raise ValueError("Logical CPU count must be positive")

    fields = content.split()

    if len(fields) != 5:
        raise ValueError("Invalid load average format")

    load_1m, load_5m, load_15m = (float(value) for value in fields[:3])

    loads = (load_1m, load_5m, load_15m)

    if any(not math.isfinite(value) or value < 0 for value in loads):
        raise ValueError("Invalid load average value")

    tasks = fields[3].split("/")

    if len(tasks) != 2:
        raise ValueError("Invalid task statistics")

    runnable_tasks, total_tasks = (int(value) for value in tasks)

    if total_tasks <= 0:
        raise ValueError("Total tasks must be positive")

    if not 0 <= runnable_tasks <= total_tasks:
        raise ValueError("Invalid runnable task count")

    last_pid = int(fields[4])

    if last_pid < 0:
        raise ValueError("Invalid PID")

    return LoadAverageInfo(
        load_1m=load_1m,
        load_5m=load_5m,
        load_15m=load_15m,
        runnable_tasks=runnable_tasks,
        total_tasks=total_tasks,
        last_pid=last_pid,
        logical_cpus=logical_cpus,
    )


def collect_load_average(
    path: Path = Path("/proc/loadavg"),
    logical_cpus: int | None = None,
) -> LoadAverageInfo:
    """Collect Linux load average statistics."""
    if logical_cpus is None:
        logical_cpus = os.cpu_count()

    if logical_cpus is None:
        raise RuntimeError("Unable to determine logical CPU count")

    content = path.read_text(encoding="utf-8")

    return parse_loadavg(content, logical_cpus)
