import pytest

from tuxops.agent.registry import (
    CollectorConfig,
    build_default_collectors,
)


def test_default_registry() -> None:
    collectors = build_default_collectors(CollectorConfig())

    names = {collector.name for collector in collectors}

    assert "system" in names
    assert "cpu" in names
    assert "memory" in names
    assert "network" in names
    assert "processes" in names
    assert "uptime" in names
    assert "cgroups" in names

    assert "disk_io" not in names


def test_disk_io_registration() -> None:
    collectors = build_default_collectors(CollectorConfig(disk_device="sdd"))

    names = {collector.name for collector in collectors}

    assert "disk_io" in names


def test_unique_registry_names() -> None:
    collectors = build_default_collectors(CollectorConfig(disk_device="sdd"))

    names = [collector.name for collector in collectors]

    assert len(names) == len(set(names))


def test_registered_collectors_are_callable() -> None:
    collectors = build_default_collectors(CollectorConfig())

    assert all(callable(collector.collect) for collector in collectors)


@pytest.mark.parametrize(
    "interval",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_interval(interval: float) -> None:
    with pytest.raises(ValueError):
        CollectorConfig(interval=interval)


@pytest.mark.parametrize("limit", [0, -1])
def test_invalid_process_limit(limit: int) -> None:
    with pytest.raises(ValueError):
        CollectorConfig(process_limit=limit)


@pytest.mark.parametrize("interface", ["", " "])
def test_invalid_interface(interface: str) -> None:
    with pytest.raises(ValueError):
        CollectorConfig(network_interface=interface)


def test_invalid_disk_device() -> None:
    with pytest.raises(ValueError):
        CollectorConfig(disk_device="")
