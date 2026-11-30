from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tuxops.agent.collectors.uptime import (
    collect_uptime_info,
    parse_boot_id,
    parse_boot_time,
    parse_uptime,
    same_boot_session,
)

VALID_BOOT_ID = "550e8400-e29b-41d4-a716-446655440000"

OTHER_BOOT_ID = "123e4567-e89b-12d3-a456-426614174000"

VALID_STAT = """\
cpu 100 0 50 800 20 0 10 0 0 0
intr 10000
ctxt 20000
btime 1700000000
processes 100
"""


def test_parse_uptime() -> None:
    uptime, idle = parse_uptime("7200.50 81000.25")

    assert uptime == 7200.50
    assert idle == 81000.25


def test_zero_uptime() -> None:
    assert parse_uptime("0.00 0.00") == (0.0, 0.0)


def test_idle_exceeds_uptime() -> None:
    uptime, idle = parse_uptime("10.00 100.00")

    assert idle > uptime


@pytest.mark.parametrize(
    "content",
    [
        "",
        "100",
        "100 200 300",
        "-1 100",
        "100 -1",
        "nan 100",
        "100 inf",
        "invalid 100",
    ],
)
def test_invalid_uptime(content: str) -> None:
    with pytest.raises(ValueError):
        parse_uptime(content)


def test_parse_boot_time() -> None:
    assert parse_boot_time(VALID_STAT) == 1700000000


@pytest.mark.parametrize(
    "content",
    [
        "",
        "cpu 100 200 300",
        "btime",
        "btime invalid",
        "btime -1",
        "btime 100 extra",
        "btime 100\nbtime 200\n",
        "btime 999999999999999999999",
    ],
)
def test_invalid_boot_time(content: str) -> None:
    with pytest.raises(ValueError):
        parse_boot_time(content)


def test_parse_boot_id() -> None:
    assert parse_boot_id(VALID_BOOT_ID) == VALID_BOOT_ID


def test_normalize_boot_id() -> None:
    content = VALID_BOOT_ID.upper() + "\n"

    assert parse_boot_id(content) == VALID_BOOT_ID


@pytest.mark.parametrize(
    "content",
    [
        "",
        "invalid",
        "1234",
        "00000000-0000-0000-0000-000000000000",
    ],
)
def test_invalid_boot_id(content: str) -> None:
    with pytest.raises(ValueError):
        parse_boot_id(content)


@pytest.fixture
def fake_proc(tmp_path: Path) -> Path:
    (tmp_path / "uptime").write_text(
        "7200.50 81000.25\n",
        encoding="utf-8",
    )

    (tmp_path / "stat").write_text(
        VALID_STAT,
        encoding="utf-8",
    )

    boot_id_path = tmp_path / "sys/kernel/random/boot_id"

    boot_id_path.parent.mkdir(parents=True)

    boot_id_path.write_text(
        VALID_BOOT_ID + "\n",
        encoding="utf-8",
    )

    return tmp_path


def test_collect_uptime_info(fake_proc: Path) -> None:
    result = collect_uptime_info(fake_proc)

    assert result.uptime_seconds == 7200.50
    assert result.idle_seconds == 81000.25
    assert result.boot_timestamp == 1700000000
    assert result.boot_id == VALID_BOOT_ID


def test_boot_time_conversion(fake_proc: Path) -> None:
    result = collect_uptime_info(fake_proc)

    expected = datetime(2023, 11, 14, 22, 13, 20, tzinfo=UTC)

    assert result.boot_time == expected


def test_uptime_duration(fake_proc: Path) -> None:
    result = collect_uptime_info(fake_proc)

    assert result.uptime_duration == timedelta(seconds=7200.50)


def test_collection_timestamp(fake_proc: Path) -> None:
    result = collect_uptime_info(fake_proc)

    assert result.collected_at.tzinfo == UTC


def test_same_boot_session(fake_proc: Path) -> None:
    previous = collect_uptime_info(fake_proc)

    current = replace(
        previous,
        uptime_seconds=7300.0,
    )

    assert same_boot_session(previous, current)


def test_different_boot_session(
    fake_proc: Path,
) -> None:
    previous = collect_uptime_info(fake_proc)

    current = replace(
        previous,
        boot_id=OTHER_BOOT_ID,
        uptime_seconds=5.0,
    )

    assert not same_boot_session(previous, current)


def test_boot_change_with_higher_uptime(
    fake_proc: Path,
) -> None:
    previous = collect_uptime_info(fake_proc)

    current = replace(
        previous,
        boot_id=OTHER_BOOT_ID,
        uptime_seconds=10000.0,
    )

    assert not same_boot_session(previous, current)


def test_missing_uptime_file(fake_proc: Path) -> None:
    (fake_proc / "uptime").unlink()

    with pytest.raises(FileNotFoundError):
        collect_uptime_info(fake_proc)


def test_missing_boot_id_file(fake_proc: Path) -> None:
    (fake_proc / "sys/kernel/random/boot_id").unlink()

    with pytest.raises(FileNotFoundError):
        collect_uptime_info(fake_proc)
