from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class MemoryInfo:
    total_bytes: int
    free_bytes: int
    available_bytes: int
    buffers_bytes: int
    cached_bytes: int
    swap_total_bytes: int
    swap_free_bytes: int

    @property
    def used_bytes(self) -> int:
        return self.total_bytes - self.available_bytes

    @property
    def usage_percent(self) -> float:
        return self.used_bytes / self.total_bytes * 100

    @property
    def swap_used_bytes(self) -> int:
        return self.swap_total_bytes - self.swap_free_bytes

    @property
    def swap_usage_percent(self) -> float:
        if self.swap_total_bytes == 0:
            return 0.0

        return self.swap_used_bytes / self.swap_total_bytes * 100


REQUIRED_FIELDS = (
    "MemTotal",
    "MemFree",
    "MemAvailable",
    "Buffers",
    "Cached",
    "SwapTotal",
    "SwapFree",
)


def parse_meminfo(content: str) -> MemoryInfo:
    """Parse Linux memory statistics and normalize values to bytes."""
    values: dict[str, int] = {}

    for line in content.splitlines():
        key, separator, raw_value = line.partition(":")

        if not separator or key not in REQUIRED_FIELDS:
            continue

        if key in values:
            raise ValueError(f"Duplicate memory field: {key}")

        parts = raw_value.split()

        if len(parts) != 2 or parts[1] != "kB":
            raise ValueError(f"Invalid format for memory field: {key}")

        value = int(parts[0])

        if value < 0:
            raise ValueError(f"Negative memory value: {key}")

        values[key] = value * 1024

    missing = set(REQUIRED_FIELDS) - values.keys()

    if missing:
        fields = ", ".join(sorted(missing))
        raise ValueError(f"Missing memory fields: {fields}")

    if values["MemTotal"] <= 0:
        raise ValueError("Total memory must be positive")

    if values["MemAvailable"] > values["MemTotal"]:
        raise ValueError("Available memory exceeds total memory")

    if values["MemFree"] > values["MemTotal"]:
        raise ValueError("Free memory exceeds total memory")

    if values["SwapFree"] > values["SwapTotal"]:
        raise ValueError("Free swap exceeds total swap")

    return MemoryInfo(
        total_bytes=values["MemTotal"],
        free_bytes=values["MemFree"],
        available_bytes=values["MemAvailable"],
        buffers_bytes=values["Buffers"],
        cached_bytes=values["Cached"],
        swap_total_bytes=values["SwapTotal"],
        swap_free_bytes=values["SwapFree"],
    )


def collect_memory_info(
    path: Path = Path("/proc/meminfo"),
) -> MemoryInfo:
    """Collect current memory statistics from the Linux kernel."""
    content = path.read_text(encoding="utf-8")

    return parse_meminfo(content)
