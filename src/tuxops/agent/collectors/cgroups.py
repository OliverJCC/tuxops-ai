import math
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CgroupCPUInfo:
    quota_usec: int | None
    period_usec: int
    usage_usec: int
    user_usec: int
    system_usec: int
    nr_periods: int | None
    nr_throttled: int | None
    throttled_usec: int | None

    @property
    def quota_cpus(self) -> float | None:
        if self.quota_usec is None:
            return None

        return self.quota_usec / self.period_usec


@dataclass(frozen=True, slots=True)
class CgroupMemoryInfo:
    current_bytes: int
    max_bytes: int | None
    high_bytes: int | None
    high_events: int
    max_events: int
    oom_events: int
    oom_kills: int

    @property
    def usage_percent(self) -> float | None:
        if self.max_bytes is None or self.max_bytes == 0:
            return None

        return self.current_bytes / self.max_bytes * 100


@dataclass(frozen=True, slots=True)
class CgroupPidsInfo:
    current: int
    maximum: int | None

    @property
    def usage_percent(self) -> float | None:
        if self.maximum is None or self.maximum == 0:
            return None

        return self.current / self.maximum * 100


@dataclass(frozen=True, slots=True)
class CgroupInfo:
    path: str
    cpu: CgroupCPUInfo | None
    memory: CgroupMemoryInfo | None
    pids: CgroupPidsInfo | None


@dataclass(frozen=True, slots=True)
class CgroupCPURates:
    cpu_percent: float
    quota_usage_percent: float | None
    throttled_periods_percent: float | None
    throttled_seconds_per_second: float | None
    elapsed_seconds: float


def parse_nonnegative_int(content: str) -> int:
    """Parse a non-negative integer."""
    value = int(content.strip())

    if value < 0:
        raise ValueError("Negative cgroup value")

    return value


def parse_limit(content: str) -> int | None:
    """Parse a cgroup limit or an unlimited value."""
    value = content.strip()

    if value == "max":
        return None

    return parse_nonnegative_int(value)


def parse_key_values(content: str) -> dict[str, int]:
    """Parse flat cgroup key-value statistics."""
    result: dict[str, int] = {}

    for line in content.splitlines():
        if not line.strip():
            continue

        fields = line.split()

        if len(fields) != 2:
            raise ValueError("Invalid cgroup statistic format")

        key, raw_value = fields

        if key in result:
            raise ValueError(f"Duplicate cgroup field: {key}")

        result[key] = parse_nonnegative_int(raw_value)

    return result


def parse_cpu_max(content: str) -> tuple[int | None, int]:
    """Parse cgroup v2 CPU quota and period."""
    fields = content.split()

    if len(fields) != 2:
        raise ValueError("Invalid cpu.max format")

    quota = parse_limit(fields[0])
    period = parse_nonnegative_int(fields[1])

    if period == 0:
        raise ValueError("CPU period must be positive")

    if quota == 0:
        raise ValueError("CPU quota must be positive")

    return quota, period


def parse_cgroup_path(content: str) -> str:
    """Extract the unified cgroup v2 path."""
    paths: list[str] = []

    for line in content.splitlines():
        fields = line.split(":", 2)

        if len(fields) != 3:
            continue

        hierarchy, controllers, path = fields

        if hierarchy == "0" and controllers == "":
            if not path.startswith("/"):
                raise ValueError("Invalid cgroup path")

            paths.append(path)

    if len(paths) != 1:
        raise ValueError("Expected exactly one cgroup v2 hierarchy")

    return paths[0]


def resolve_cgroup_path(
    cgroup_path: str,
    cgroup_root: Path = Path("/sys/fs/cgroup"),
) -> Path:
    """Resolve a cgroup path within the configured root."""
    if not cgroup_path.startswith("/"):
        raise ValueError("Cgroup path must be absolute")

    if ".." in Path(cgroup_path).parts:
        raise ValueError("Invalid cgroup path traversal")

    root = cgroup_root.resolve()

    candidate = (root / cgroup_path.lstrip("/")).resolve()

    if not candidate.is_relative_to(root):
        raise ValueError("Cgroup path escapes configured root")

    return candidate


def collect_cgroup_cpu(
    path: Path,
) -> CgroupCPUInfo | None:
    """Collect local CPU limits and accounting."""
    try:
        max_content = (path / "cpu.max").read_text(encoding="utf-8")

        stat_content = (path / "cpu.stat").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None

    quota, period = parse_cpu_max(max_content)
    stats = parse_key_values(stat_content)

    return CgroupCPUInfo(
        quota_usec=quota,
        period_usec=period,
        usage_usec=stats["usage_usec"],
        user_usec=stats["user_usec"],
        system_usec=stats["system_usec"],
        nr_periods=stats.get("nr_periods"),
        nr_throttled=stats.get("nr_throttled"),
        throttled_usec=stats.get("throttled_usec"),
    )


def collect_cgroup_memory(
    path: Path,
) -> CgroupMemoryInfo | None:
    """Collect local memory limits and accounting."""
    try:
        current = (path / "memory.current").read_text(encoding="utf-8")

        maximum = (path / "memory.max").read_text(encoding="utf-8")

        high = (path / "memory.high").read_text(encoding="utf-8")

        events = (path / "memory.events").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None

    stats = parse_key_values(events)

    return CgroupMemoryInfo(
        current_bytes=parse_nonnegative_int(current),
        max_bytes=parse_limit(maximum),
        high_bytes=parse_limit(high),
        high_events=stats["high"],
        max_events=stats["max"],
        oom_events=stats["oom"],
        oom_kills=stats["oom_kill"],
    )


def collect_cgroup_pids(
    path: Path,
) -> CgroupPidsInfo | None:
    """Collect task counts and local PID limits."""
    try:
        current = (path / "pids.current").read_text(encoding="utf-8")

        maximum = (path / "pids.max").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None

    return CgroupPidsInfo(
        current=parse_nonnegative_int(current),
        maximum=parse_limit(maximum),
    )


def collect_cgroup_info(
    cgroup_path: str | None = None,
    proc_root: Path = Path("/proc"),
    cgroup_root: Path = Path("/sys/fs/cgroup"),
) -> CgroupInfo:
    """Collect resource information for a cgroup v2 group."""
    if cgroup_path is None:
        content = (proc_root / "self/cgroup").read_text(encoding="utf-8")

        cgroup_path = parse_cgroup_path(content)

    path = resolve_cgroup_path(
        cgroup_path,
        cgroup_root,
    )

    if not path.is_dir():
        raise FileNotFoundError(f"Cgroup directory does not exist: {path}")

    return CgroupInfo(
        path=cgroup_path,
        cpu=collect_cgroup_cpu(path),
        memory=collect_cgroup_memory(path),
        pids=collect_cgroup_pids(path),
    )


def optional_delta(
    previous: int | None,
    current: int | None,
) -> int | None:
    """Calculate a delta when both counters are available."""
    if previous is None or current is None:
        return None

    delta = current - previous

    if delta < 0:
        raise ValueError("Cgroup counter decreased")

    return delta


def calculate_cgroup_cpu_rates(
    previous: CgroupCPUInfo,
    current: CgroupCPUInfo,
    elapsed: float,
) -> CgroupCPURates:
    """Calculate CPU usage and throttling rates."""
    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Elapsed time must be finite and positive")

    usage_delta = current.usage_usec - previous.usage_usec

    if usage_delta < 0:
        raise ValueError("Cgroup CPU counter decreased")

    cpu_percent = usage_delta / (elapsed * 1_000_000) * 100

    quota_usage = None

    quota_unchanged = (
        previous.quota_usec == current.quota_usec and previous.period_usec == current.period_usec
    )

    quota_cpus = current.quota_cpus

    if quota_unchanged and quota_cpus is not None:
        quota_usage = cpu_percent / quota_cpus

    periods = optional_delta(
        previous.nr_periods,
        current.nr_periods,
    )

    throttled = optional_delta(
        previous.nr_throttled,
        current.nr_throttled,
    )

    throttled_time = optional_delta(
        previous.throttled_usec,
        current.throttled_usec,
    )

    throttled_percent = None

    if periods is not None and periods > 0 and throttled is not None:
        throttled_percent = throttled / periods * 100

    throttled_seconds = throttled_time / 1_000_000 / elapsed if throttled_time is not None else None

    return CgroupCPURates(
        cpu_percent=cpu_percent,
        quota_usage_percent=quota_usage,
        throttled_periods_percent=throttled_percent,
        throttled_seconds_per_second=throttled_seconds,
        elapsed_seconds=elapsed,
    )


def collect_cgroup_cpu_rates(
    cgroup_path: str | None = None,
    interval: float = 1.0,
    proc_root: Path = Path("/proc"),
    cgroup_root: Path = Path("/sys/fs/cgroup"),
) -> CgroupCPURates:
    """Sample CPU activity for a selected cgroup."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("Invalid sampling interval")

    previous = collect_cgroup_info(
        cgroup_path,
        proc_root,
        cgroup_root,
    )

    if previous.cpu is None:
        raise RuntimeError("Cgroup CPU metrics unavailable")

    started = time.monotonic()

    time.sleep(interval)

    current = collect_cgroup_info(
        cgroup_path,
        proc_root,
        cgroup_root,
    )

    elapsed = time.monotonic() - started

    if previous.path != current.path:
        raise RuntimeError("Cgroup membership changed")

    if current.cpu is None:
        raise RuntimeError("Cgroup CPU metrics disappeared")

    return calculate_cgroup_cpu_rates(
        previous.cpu,
        current.cpu,
        elapsed,
    )
