import json
from dataclasses import asdict, is_dataclass
from datetime import datetime, timedelta
from pathlib import Path

from tuxops.agent.orchestrator import MetricsSnapshot


def json_default(value: object) -> object:
    """Convert supported Python objects to JSON values."""
    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, timedelta):
        return value.total_seconds()

    if isinstance(value, Path):
        return str(value)

    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)

    raise TypeError(f"Unsupported JSON type: {type(value).__name__}")


def snapshot_to_dict(
    snapshot: MetricsSnapshot,
) -> dict[str, object]:
    """Build a transport representation of a snapshot."""
    return {
        "schema_version": 1,
        "started_at": snapshot.started_at.isoformat(),
        "completed_at": snapshot.completed_at.isoformat(),
        "duration_seconds": snapshot.duration_seconds,
        "status": snapshot.status,
        "successful_collectors": (snapshot.successful_collectors),
        "failed_collectors": (snapshot.failed_collectors),
        "metrics": {result.name: result.data for result in snapshot.results},
        "collector_durations": {
            result.name: result.duration_seconds for result in snapshot.results
        },
        "errors": {
            error.name: {
                "type": error.error_type,
                "message": error.message,
            }
            for error in snapshot.errors
        },
    }


def snapshot_to_json(
    snapshot: MetricsSnapshot,
    indent: int | None = 2,
) -> str:
    """Serialize a metrics snapshot to strict JSON."""
    return json.dumps(
        snapshot_to_dict(snapshot),
        default=json_default,
        indent=indent,
        allow_nan=False,
    )
