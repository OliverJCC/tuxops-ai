import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tuxops.agent.orchestrator import (
    CollectorError,
    CollectorResult,
    MetricsSnapshot,
)
from tuxops.agent.serialization import (
    json_default,
    snapshot_to_dict,
    snapshot_to_json,
)


@dataclass(frozen=True)
class ExampleMetrics:
    count: int
    timestamp: datetime


@pytest.fixture
def snapshot() -> MetricsSnapshot:
    timestamp = datetime(2026, 11, 30, tzinfo=UTC)

    return MetricsSnapshot(
        started_at=timestamp,
        completed_at=timestamp,
        duration_seconds=1.0,
        results=(
            CollectorResult(
                name="example",
                data=ExampleMetrics(
                    count=42,
                    timestamp=timestamp,
                ),
                duration_seconds=0.5,
            ),
        ),
        errors=(),
    )


def test_snapshot_dictionary(
    snapshot: MetricsSnapshot,
) -> None:
    result = snapshot_to_dict(snapshot)

    assert result["status"] == "success"
    assert result["schema_version"] == 1
    assert result["successful_collectors"] == 1
    assert result["failed_collectors"] == 0


def test_snapshot_json(
    snapshot: MetricsSnapshot,
) -> None:
    result = json.loads(snapshot_to_json(snapshot))

    assert result["metrics"]["example"]["count"] == 42

    assert result["metrics"]["example"]["timestamp"] == "2026-11-30T00:00:00+00:00"


def test_datetime_serialization() -> None:
    timestamp = datetime(2026, 11, 30, tzinfo=UTC)

    assert json_default(timestamp) == ("2026-11-30T00:00:00+00:00")


def test_timedelta_serialization() -> None:
    assert json_default(timedelta(seconds=90)) == 90.0


def test_path_serialization() -> None:
    assert json_default(Path("/proc")) == "/proc"


def test_unsupported_type() -> None:
    with pytest.raises(TypeError):
        json_default(object())


def test_error_serialization(
    snapshot: MetricsSnapshot,
) -> None:
    failed = MetricsSnapshot(
        started_at=snapshot.started_at,
        completed_at=snapshot.completed_at,
        duration_seconds=1.0,
        results=(),
        errors=(
            CollectorError(
                "network",
                "RuntimeError",
                "Simulated error",
            ),
        ),
    )

    result = json.loads(snapshot_to_json(failed))

    assert result["status"] == "failed"

    assert result["errors"]["network"] == {
        "type": "RuntimeError",
        "message": "Simulated error",
    }


def test_reject_nan(
    snapshot: MetricsSnapshot,
) -> None:
    invalid = MetricsSnapshot(
        started_at=snapshot.started_at,
        completed_at=snapshot.completed_at,
        duration_seconds=1.0,
        results=(
            CollectorResult(
                "invalid",
                float("nan"),
                0.1,
            ),
        ),
        errors=(),
    )

    with pytest.raises(ValueError):
        snapshot_to_json(invalid)
