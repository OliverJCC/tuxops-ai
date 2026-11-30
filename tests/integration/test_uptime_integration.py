import time
from datetime import UTC
from uuid import UUID

from tuxops.agent.collectors.uptime import (
    collect_uptime_info,
    same_boot_session,
)


def test_collect_real_uptime() -> None:
    result = collect_uptime_info()

    assert result.uptime_seconds > 0
    assert result.idle_seconds >= 0
    assert result.boot_timestamp > 0


def test_real_boot_id() -> None:
    result = collect_uptime_info()

    assert UUID(result.boot_id).int != 0


def test_real_utc_timestamps() -> None:
    result = collect_uptime_info()

    assert result.boot_time.tzinfo == UTC
    assert result.collected_at.tzinfo == UTC


def test_uptime_progression() -> None:
    previous = collect_uptime_info()

    time.sleep(0.1)

    current = collect_uptime_info()

    assert same_boot_session(previous, current)
    assert current.uptime_seconds >= previous.uptime_seconds
