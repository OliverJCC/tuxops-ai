import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID


@dataclass(frozen=True, slots=True)
class UptimeInfo:
    uptime_seconds: float
    idle_seconds: float
    boot_timestamp: int
    boot_id: str
    collected_at: datetime

    @property
    def boot_time(self) -> datetime:
        return datetime.fromtimestamp(
            self.boot_timestamp,
            tz=UTC,
        )

    @property
    def uptime_duration(self) -> timedelta:
        return timedelta(seconds=self.uptime_seconds)


def parse_uptime(content: str) -> tuple[float, float]:
    """Parse Linux uptime and accumulated CPU idle time."""
    fields = content.split()

    if len(fields) != 2:
        raise ValueError("Invalid uptime format")

    uptime, idle = (float(value) for value in fields)

    if any(not math.isfinite(value) or value < 0 for value in (uptime, idle)):
        raise ValueError("Invalid uptime counters")

    return uptime, idle


def parse_boot_time(content: str) -> int:
    """Parse the Linux boot timestamp from procfs."""
    boot_timestamp: int | None = None

    for line in content.splitlines():
        fields = line.split()

        if not fields or fields[0] != "btime":
            continue

        if len(fields) != 2:
            raise ValueError("Invalid boot time format")

        if boot_timestamp is not None:
            raise ValueError("Duplicate boot timestamp")

        boot_timestamp = int(fields[1])

        if boot_timestamp < 0:
            raise ValueError("Negative boot timestamp")

        try:
            datetime.fromtimestamp(
                boot_timestamp,
                tz=UTC,
            )
        except (OverflowError, OSError, ValueError) as exc:
            raise ValueError("Boot timestamp is out of range") from exc

    if boot_timestamp is None:
        raise ValueError("Missing boot timestamp")

    return boot_timestamp


def parse_boot_id(content: str) -> str:
    """Validate and normalize a Linux boot identifier."""
    value = content.strip()

    try:
        identifier = UUID(value)
    except ValueError as exc:
        raise ValueError("Invalid boot ID") from exc

    if identifier.int == 0:
        raise ValueError("Boot ID cannot be nil")

    return str(identifier)


def collect_uptime_info(
    proc_root: Path = Path("/proc"),
) -> UptimeInfo:
    """Collect Linux uptime and boot session information."""
    uptime_content = (proc_root / "uptime").read_text(encoding="utf-8")

    stat_content = (proc_root / "stat").read_text(encoding="utf-8")

    boot_id_content = (proc_root / "sys/kernel/random/boot_id").read_text(encoding="utf-8")

    uptime, idle = parse_uptime(uptime_content)

    return UptimeInfo(
        uptime_seconds=uptime,
        idle_seconds=idle,
        boot_timestamp=parse_boot_time(stat_content),
        boot_id=parse_boot_id(boot_id_content),
        collected_at=datetime.now(UTC),
    )


def same_boot_session(
    previous: UptimeInfo,
    current: UptimeInfo,
) -> bool:
    """Determine whether snapshots share a boot session."""
    return previous.boot_id == current.boot_id
