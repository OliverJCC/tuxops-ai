import json

from tuxops.agent.orchestrator import (
    MetricsOrchestrator,
)
from tuxops.agent.registry import (
    CollectorConfig,
    build_default_collectors,
)
from tuxops.agent.serialization import (
    snapshot_to_json,
)


def test_real_unified_snapshot() -> None:
    config = CollectorConfig(
        interval=0.1,
        network_interface="lo",
        process_limit=3,
    )

    collectors = build_default_collectors(config)

    orchestrator = MetricsOrchestrator(
        collectors,
        max_workers=8,
        timeout=10.0,
    )

    snapshot = orchestrator.collect()

    assert snapshot.status in (
        "success",
        "partial",
    )

    assert snapshot.successful_collectors + snapshot.failed_collectors == len(collectors)

    names = {result.name for result in snapshot.results}

    assert "system" in names
    assert "cpu" in names
    assert "memory" in names
    assert "uptime" in names


def test_real_snapshot_json() -> None:
    config = CollectorConfig(
        interval=0.1,
        network_interface="lo",
        process_limit=3,
    )

    orchestrator = MetricsOrchestrator(
        build_default_collectors(config),
        max_workers=8,
    )

    snapshot = orchestrator.collect()

    data = json.loads(snapshot_to_json(snapshot))

    assert data["schema_version"] == 1
    assert "metrics" in data
    assert "errors" in data
    assert "system" in data["metrics"]
    assert "uptime" in data["metrics"]
