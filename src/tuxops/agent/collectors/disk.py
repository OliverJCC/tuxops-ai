import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class MountInfo:
    mount_id: int
    parent_id: int
    device: str
    root: str
    mount_point: str
    filesystem: str
    source: str
    options: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DiskInfo:
    path: str
    total_bytes: int
    free_bytes: int
    available_bytes: int
    total_inodes: int
    free_inodes: int
    available_inodes: int
    read_only: bool

    @property
    def used_bytes(self) -> int:
        return self.total_bytes - self.free_bytes

    @property
    def reserved_bytes(self) -> int:
        return self.free_bytes - self.available_bytes

    @property
    def usage_percent(self) -> float | None:
        if self.total_bytes == 0:
            return None

        return self.used_bytes / self.total_bytes * 100

    @property
    def user_usage_percent(self) -> float | None:
        capacity = self.used_bytes + self.available_bytes

        if capacity == 0:
            return None

        return self.used_bytes / capacity * 100

    @property
    def used_inodes(self) -> int:
        return self.total_inodes - self.free_inodes

    @property
    def inode_usage_percent(self) -> float | None:
        if self.total_inodes == 0:
            return None

        return self.used_inodes / self.total_inodes * 100


def parse_disk_stats(
    stats: os.statvfs_result,
    path: Path,
) -> DiskInfo:
    """Normalize filesystem statistics to bytes and inode counts."""
    if stats.f_frsize <= 0:
        raise ValueError("Invalid filesystem fragment size")

    if not 0 <= stats.f_bavail <= stats.f_bfree <= stats.f_blocks:
        raise ValueError("Inconsistent filesystem block counters")

    if not 0 <= stats.f_favail <= stats.f_ffree <= stats.f_files:
        raise ValueError("Inconsistent filesystem inode counters")

    return DiskInfo(
        path=str(path),
        total_bytes=stats.f_blocks * stats.f_frsize,
        free_bytes=stats.f_bfree * stats.f_frsize,
        available_bytes=stats.f_bavail * stats.f_frsize,
        total_inodes=stats.f_files,
        free_inodes=stats.f_ffree,
        available_inodes=stats.f_favail,
        read_only=bool(stats.f_flag & os.ST_RDONLY),
    )


def collect_disk_info(
    path: Path = Path("/"),
) -> DiskInfo:
    """Collect filesystem capacity and inode statistics."""
    stats = os.statvfs(path)

    return parse_disk_stats(stats, path)


MOUNT_ESCAPE_PATTERN = re.compile(r"\\(040|011|012|134)")


def decode_mount_field(value: str) -> str:
    """Decode escaped characters in Linux mount fields."""
    return MOUNT_ESCAPE_PATTERN.sub(
        lambda match: chr(int(match.group(1), 8)),
        value,
    )


def parse_mountinfo(content: str) -> tuple[MountInfo, ...]:
    """Parse Linux mount namespace information."""
    mounts: list[MountInfo] = []

    for line in content.splitlines():
        if not line.strip():
            continue

        before, separator, after = line.partition(" - ")

        if not separator:
            raise ValueError("Missing mountinfo separator")

        fields = before.split()
        filesystem_fields = after.split()

        if len(fields) < 6 or len(filesystem_fields) != 3:
            raise ValueError("Invalid mountinfo format")

        mount_id = int(fields[0])
        parent_id = int(fields[1])

        if mount_id <= 0 or parent_id < 0:
            raise ValueError("Invalid mount identifiers")

        mounts.append(
            MountInfo(
                mount_id=mount_id,
                parent_id=parent_id,
                device=fields[2],
                root=decode_mount_field(fields[3]),
                mount_point=decode_mount_field(fields[4]),
                options=tuple(fields[5].split(",")),
                filesystem=filesystem_fields[0],
                source=decode_mount_field(filesystem_fields[1]),
            )
        )

    return tuple(mounts)


def discover_mounts(
    path: Path = Path("/proc/self/mountinfo"),
) -> tuple[MountInfo, ...]:
    """Discover filesystems visible in the current mount namespace."""
    return parse_mountinfo(path.read_text(encoding="utf-8"))
