from pathlib import Path

from tuxops.agent.collectors.disk import (
    collect_disk_info,
    discover_mounts,
)


def test_collect_real_root_filesystem() -> None:
    result = collect_disk_info(Path("/"))

    assert result.total_bytes > 0
    assert 0 <= result.available_bytes <= result.free_bytes
    assert result.free_bytes <= result.total_bytes
    assert result.usage_percent is not None
    assert 0 <= result.usage_percent <= 100


def test_collect_real_inode_statistics() -> None:
    result = collect_disk_info(Path("/"))

    assert result.total_inodes >= 0
    assert 0 <= result.free_inodes <= result.total_inodes

    if result.inode_usage_percent is not None:
        assert 0 <= result.inode_usage_percent <= 100


def test_discover_real_mounts() -> None:
    mounts = discover_mounts()

    assert mounts
    assert any(mount.mount_point == "/" for mount in mounts)


def test_collect_temporary_filesystem(tmp_path: Path) -> None:
    result = collect_disk_info(tmp_path)

    assert result.path == str(tmp_path)
    assert result.total_bytes > 0
