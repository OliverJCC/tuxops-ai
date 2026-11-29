from pathlib import Path

import pytest

from tuxops.agent.collectors.memory import (
    MemoryInfo,
    collect_memory_info,
    parse_meminfo,
)

VALID_MEMINFO = """\
MemTotal:       8192 kB
MemFree:        2048 kB
MemAvailable:   6144 kB
Buffers:         128 kB
Cached:         1024 kB
SwapTotal:      4096 kB
SwapFree:       3072 kB
HugePages_Total:   0
"""


@pytest.fixture
def memory_info() -> MemoryInfo:
    return parse_meminfo(VALID_MEMINFO)


def test_parse_memory_info(memory_info: MemoryInfo) -> None:
    assert memory_info.total_bytes == 8192 * 1024
    assert memory_info.free_bytes == 2048 * 1024
    assert memory_info.available_bytes == 6144 * 1024
    assert memory_info.buffers_bytes == 128 * 1024
    assert memory_info.cached_bytes == 1024 * 1024
    assert memory_info.swap_total_bytes == 4096 * 1024
    assert memory_info.swap_free_bytes == 3072 * 1024


def test_memory_usage(memory_info: MemoryInfo) -> None:
    assert memory_info.used_bytes == 2048 * 1024
    assert memory_info.usage_percent == pytest.approx(25.0)


def test_swap_usage(memory_info: MemoryInfo) -> None:
    assert memory_info.swap_used_bytes == 1024 * 1024
    assert memory_info.swap_usage_percent == pytest.approx(25.0)


def test_system_without_swap() -> None:
    content = VALID_MEMINFO.replace(
        "SwapTotal:      4096 kB",
        "SwapTotal:         0 kB",
    ).replace(
        "SwapFree:       3072 kB",
        "SwapFree:          0 kB",
    )

    result = parse_meminfo(content)

    assert result.swap_total_bytes == 0
    assert result.swap_used_bytes == 0
    assert result.swap_usage_percent == 0.0


def test_collect_memory_info(tmp_path: Path) -> None:
    path = tmp_path / "meminfo"
    path.write_text(VALID_MEMINFO, encoding="utf-8")

    result = collect_memory_info(path)

    assert result.usage_percent == pytest.approx(25.0)


def test_missing_required_field() -> None:
    content = VALID_MEMINFO.replace(
        "MemAvailable:   6144 kB\n",
        "",
    )

    with pytest.raises(ValueError, match="Missing memory fields"):
        parse_meminfo(content)


def test_duplicate_field() -> None:
    content = VALID_MEMINFO + "MemTotal: 8192 kB\n"

    with pytest.raises(ValueError, match="Duplicate memory field"):
        parse_meminfo(content)


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        ("8192 kB", "0 kB"),
        ("8192 kB", "-1 kB"),
        ("8192 kB", "8192 MB"),
        ("8192 kB", "invalid kB"),
        ("8192 kB", "8192"),
        ("6144 kB", "9000 kB"),
        ("2048 kB", "9000 kB"),
        ("3072 kB", "5000 kB"),
    ],
)
def test_invalid_memory_values(
    original: str,
    replacement: str,
) -> None:
    content = VALID_MEMINFO.replace(original, replacement, 1)

    with pytest.raises(ValueError):
        parse_meminfo(content)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        collect_memory_info(tmp_path / "nonexistent")
