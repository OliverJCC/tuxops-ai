from pathlib import Path
from unittest.mock import patch

import pytest

from tuxops.agent.collectors.load_average import (
    collect_load_average,
    parse_loadavg,
)

VALID_LOADAVG = "8.00 4.00 2.00 3/150 5421\n"


def test_parse_loadavg() -> None:
    result = parse_loadavg(VALID_LOADAVG, 12)

    assert result.load_1m == 8.0
    assert result.load_5m == 4.0
    assert result.load_15m == 2.0
    assert result.runnable_tasks == 3
    assert result.total_tasks == 150
    assert result.last_pid == 5421
    assert result.logical_cpus == 12


def test_normalized_load() -> None:
    result = parse_loadavg(VALID_LOADAVG, 4)

    assert result.normalized_load_1m == pytest.approx(2.0)
    assert result.normalized_load_5m == pytest.approx(1.0)
    assert result.normalized_load_15m == pytest.approx(0.5)


@pytest.mark.parametrize(
    ("logical_cpus", "expected"),
    [
        (2, 4.0),
        (4, 2.0),
        (8, 1.0),
        (16, 0.5),
    ],
)
def test_load_normalization(
    logical_cpus: int,
    expected: float,
) -> None:
    result = parse_loadavg(VALID_LOADAVG, logical_cpus)

    assert result.normalized_load_1m == pytest.approx(expected)


@pytest.mark.parametrize("logical_cpus", [0, -1])
def test_invalid_cpu_count(logical_cpus: int) -> None:
    with pytest.raises(ValueError):
        parse_loadavg(VALID_LOADAVG, logical_cpus)


@pytest.mark.parametrize(
    "content",
    [
        "",
        "1.0 2.0",
        "1.0 2.0 3.0 2/100 10 extra",
        "-1.0 2.0 3.0 2/100 10",
        "nan 2.0 3.0 2/100 10",
        "inf 2.0 3.0 2/100 10",
        "invalid 2.0 3.0 2/100 10",
        "1.0 2.0 3.0 100 10",
        "1.0 2.0 3.0 1/2/3 10",
        "1.0 2.0 3.0 -1/100 10",
        "1.0 2.0 3.0 101/100 10",
        "1.0 2.0 3.0 0/0 10",
        "1.0 2.0 3.0 2/100 -1",
    ],
)
def test_invalid_loadavg(content: str) -> None:
    with pytest.raises(ValueError):
        parse_loadavg(content, 4)


def test_collect_load_average(tmp_path: Path) -> None:
    path = tmp_path / "loadavg"
    path.write_text(VALID_LOADAVG, encoding="utf-8")

    result = collect_load_average(path, logical_cpus=4)

    assert result.load_1m == 8.0
    assert result.logical_cpus == 4


def test_automatic_cpu_detection(tmp_path: Path) -> None:
    path = tmp_path / "loadavg"
    path.write_text(VALID_LOADAVG, encoding="utf-8")

    with patch(
        "tuxops.agent.collectors.load_average.os.cpu_count",
        return_value=8,
    ):
        result = collect_load_average(path)

    assert result.logical_cpus == 8
    assert result.normalized_load_1m == 1.0


def test_cpu_detection_failure(tmp_path: Path) -> None:
    with (
        patch(
            "tuxops.agent.collectors.load_average.os.cpu_count",
            return_value=None,
        ),
        pytest.raises(RuntimeError),
    ):
        collect_load_average(tmp_path / "loadavg")


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        collect_load_average(
            tmp_path / "nonexistent",
            logical_cpus=4,
        )
