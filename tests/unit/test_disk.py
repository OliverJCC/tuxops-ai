import os
from pathlib import Path
from unittest.mock import patch

import pytest

from tuxops.agent.collectors.disk import (
    collect_disk_info,
    decode_mount_field,
    discover_mounts,
    parse_disk_stats,
    parse_mountinfo,
)

VALID_MOUNTINFO = (
    "36 25 8:48 / / rw,relatime shared:1 - ext4 /dev/sdd rw\n"
    "37 36 0:20 / /run rw - tmpfs tmpfs rw\n"
)


@pytest.fixture
def filesystem_stats() -> os.statvfs_result:
    return os.statvfs_result(
        (
            4096,  # f_bsize
            4096,  # f_frsize
            1000,  # f_blocks
            400,  # f_bfree
            350,  # f_bavail
            200,  # f_files
            150,  # f_ffree
            150,  # f_favail
            0,  # f_flag
            255,  # f_namemax
        )
    )


def test_parse_disk_stats(
    filesystem_stats: os.statvfs_result,
) -> None:
    result = parse_disk_stats(filesystem_stats, Path("/"))

    assert result.total_bytes == 1000 * 4096
    assert result.free_bytes == 400 * 4096
    assert result.available_bytes == 350 * 4096
    assert result.used_bytes == 600 * 4096
    assert result.reserved_bytes == 50 * 4096


def test_disk_usage(
    filesystem_stats: os.statvfs_result,
) -> None:
    result = parse_disk_stats(filesystem_stats, Path("/"))

    assert result.usage_percent == pytest.approx(60.0)
    assert result.user_usage_percent == pytest.approx(600 / 950 * 100)


def test_inode_usage(
    filesystem_stats: os.statvfs_result,
) -> None:
    result = parse_disk_stats(filesystem_stats, Path("/"))

    assert result.total_inodes == 200
    assert result.used_inodes == 50
    assert result.inode_usage_percent == pytest.approx(25.0)


def test_read_only_filesystem(
    filesystem_stats: os.statvfs_result,
) -> None:
    values = list(filesystem_stats)
    values[8] = os.ST_RDONLY

    result = parse_disk_stats(
        os.statvfs_result(values),
        Path("/"),
    )

    assert result.read_only is True


def test_filesystem_without_capacity() -> None:
    stats = os.statvfs_result((4096, 4096, 0, 0, 0, 0, 0, 0, 0, 255))

    result = parse_disk_stats(stats, Path("/proc"))

    assert result.usage_percent is None
    assert result.user_usage_percent is None
    assert result.inode_usage_percent is None


@pytest.mark.parametrize(
    ("index", "value"),
    [
        (1, 0),
        (2, -1),
        (3, 2000),
        (4, 500),
        (4, -1),
        (5, -1),
        (6, 300),
        (7, 200),
    ],
)
def test_invalid_disk_stats(
    filesystem_stats: os.statvfs_result,
    index: int,
    value: int,
) -> None:
    values = list(filesystem_stats)
    values[index] = value

    with pytest.raises(ValueError):
        parse_disk_stats(
            os.statvfs_result(values),
            Path("/"),
        )


def test_collect_disk_info(
    filesystem_stats: os.statvfs_result,
) -> None:
    with patch(
        "tuxops.agent.collectors.disk.os.statvfs",
        return_value=filesystem_stats,
    ) as mock_statvfs:
        result = collect_disk_info(Path("/test"))

    mock_statvfs.assert_called_once_with(Path("/test"))
    assert result.path == "/test"


def test_collect_disk_missing_path() -> None:
    with (
        patch(
            "tuxops.agent.collectors.disk.os.statvfs",
            side_effect=FileNotFoundError,
        ),
        pytest.raises(FileNotFoundError),
    ):
        collect_disk_info(Path("/nonexistent"))


def test_collect_disk_permission_error() -> None:
    with (
        patch(
            "tuxops.agent.collectors.disk.os.statvfs",
            side_effect=PermissionError,
        ),
        pytest.raises(PermissionError),
    ):
        collect_disk_info(Path("/restricted"))


def test_parse_mountinfo() -> None:
    mounts = parse_mountinfo(VALID_MOUNTINFO)

    assert len(mounts) == 2
    assert mounts[0].mount_id == 36
    assert mounts[0].mount_point == "/"
    assert mounts[0].filesystem == "ext4"
    assert mounts[0].source == "/dev/sdd"
    assert mounts[0].options == ("rw", "relatime")
    assert mounts[1].filesystem == "tmpfs"


@pytest.mark.parametrize(
    ("encoded", "decoded"),
    [
        (r"/mnt/my\040disk", "/mnt/my disk"),
        (r"/mnt/a\011b", "/mnt/a\tb"),
        (r"/mnt/a\012b", "/mnt/a\nb"),
        (r"/mnt/a\134b", "/mnt/a\\b"),
        (r"/mnt/\134040", r"/mnt/\040"),
    ],
)
def test_decode_mount_field(
    encoded: str,
    decoded: str,
) -> None:
    assert decode_mount_field(encoded) == decoded


def test_mount_with_escaped_path() -> None:
    content = r"36 25 8:48 / /mnt/my\040disk rw - ext4 /dev/sdd rw"

    mounts = parse_mountinfo(content)

    assert mounts[0].mount_point == "/mnt/my disk"


@pytest.mark.parametrize(
    "content",
    [
        "invalid mount",
        "36 25 - ext4 /dev/sdd rw",
        "36 25 8:48 / / rw - ext4",
        "invalid 25 8:48 / / rw - ext4 /dev/sdd rw",
        "-1 25 8:48 / / rw - ext4 /dev/sdd rw",
    ],
)
def test_invalid_mountinfo(content: str) -> None:
    with pytest.raises(ValueError):
        parse_mountinfo(content)


def test_empty_mountinfo() -> None:
    assert parse_mountinfo("") == ()


def test_discover_mounts(tmp_path: Path) -> None:
    path = tmp_path / "mountinfo"
    path.write_text(VALID_MOUNTINFO, encoding="utf-8")

    assert len(discover_mounts(path)) == 2
