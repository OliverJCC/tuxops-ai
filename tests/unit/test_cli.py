import argparse
import json
from datetime import UTC, datetime
from threading import Event
from unittest.mock import patch

import pytest

from tuxops.agent.cli import (
    EXIT_FAILURE,
    EXIT_PARTIAL,
    EXIT_SUCCESS,
    build_parser,
    main,
    positive_float,
    positive_int,
    run_collect,
    run_monitor,
    snapshot_exit_code,
)
from tuxops.agent.orchestrator import (
    CollectorError,
    CollectorResult,
    CollectorSpec,
    MetricsOrchestrator,
    MetricsSnapshot,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1", 1.0),
        ("0.5", 0.5),
        ("10.25", 10.25),
    ],
)
def test_positive_float(
    value: str,
    expected: float,
) -> None:
    assert positive_float(value) == expected


@pytest.mark.parametrize(
    "value",
    ["0", "-1", "nan", "inf", "invalid"],
)
def test_invalid_float(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        positive_float(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("1", 1), ("8", 8), ("100", 100)],
)
def test_positive_int(
    value: str,
    expected: int,
) -> None:
    assert positive_int(value) == expected


@pytest.mark.parametrize(
    "value",
    ["0", "-1", "1.5", "invalid"],
)
def test_invalid_int(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        positive_int(value)


def test_collect_defaults() -> None:
    args = build_parser().parse_args(["collect"])

    assert args.command == "collect"
    assert args.interval == 1.0
    assert args.workers == 8
    assert args.interface == "lo"
    assert args.disk_device is None
    assert args.pretty is False


def test_collect_custom_arguments() -> None:
    args = build_parser().parse_args(
        [
            "collect",
            "--workers",
            "4",
            "--interval",
            "0.5",
            "--interface",
            "eth0",
            "--disk-device",
            "sdd",
            "--pretty",
        ]
    )

    assert args.workers == 4
    assert args.interval == 0.5
    assert args.interface == "eth0"
    assert args.disk_device == "sdd"
    assert args.pretty is True


def test_monitor_defaults() -> None:
    args = build_parser().parse_args(["monitor"])

    assert args.command == "monitor"
    assert args.period == 5.0
    assert args.count is None


def test_monitor_count() -> None:
    args = build_parser().parse_args(["monitor", "--count", "3"])

    assert args.count == 3


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["invalid"],
        ["collect", "--workers", "0"],
        ["collect", "--interval", "nan"],
        ["monitor", "--period", "-1"],
        ["monitor", "--count", "0"],
        ["collect", "--log-level", "UNKNOWN"],
        ["monitor", "--pretty"],
    ],
)
def test_invalid_arguments(
    arguments: list[str],
) -> None:
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(arguments)

    assert exc.value.code == 2


def test_help(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["--help"])

    assert exc.value.code == 0
    assert "collect" in capsys.readouterr().out


def test_version(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["--version"])

    assert exc.value.code == 0
    assert "tuxops-agent" in capsys.readouterr().out


@pytest.fixture
def orchestrator() -> MetricsOrchestrator:
    return MetricsOrchestrator((CollectorSpec("example", lambda: 42),))


def test_run_collect(
    orchestrator: MetricsOrchestrator,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = run_collect(orchestrator)

    output = capsys.readouterr().out

    data = json.loads(output)

    assert code == EXIT_SUCCESS
    assert data["status"] == "success"
    assert data["metrics"]["example"] == 42
    assert len(output.splitlines()) == 1


def test_pretty_output(
    orchestrator: MetricsOrchestrator,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = run_collect(
        orchestrator,
        pretty=True,
    )

    output = capsys.readouterr().out

    assert code == EXIT_SUCCESS
    assert len(output.splitlines()) > 1
    assert json.loads(output)["status"] == "success"


@pytest.mark.parametrize(
    ("successes", "failures", "expected"),
    [
        (1, 0, EXIT_SUCCESS),
        (1, 1, EXIT_PARTIAL),
        (0, 1, EXIT_FAILURE),
    ],
)
def test_snapshot_exit_codes(
    successes: int,
    failures: int,
    expected: int,
) -> None:
    timestamp = datetime.now(UTC)

    snapshot = MetricsSnapshot(
        started_at=timestamp,
        completed_at=timestamp,
        duration_seconds=1.0,
        results=tuple(
            CollectorResult(
                str(index),
                42,
                0.1,
            )
            for index in range(successes)
        ),
        errors=tuple(
            CollectorError(
                f"error-{index}",
                "RuntimeError",
                "Simulated failure",
            )
            for index in range(failures)
        ),
    )

    assert snapshot_exit_code(snapshot) == expected


def test_monitor_multiple_snapshots(
    orchestrator: MetricsOrchestrator,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = run_monitor(
        orchestrator,
        period=0.01,
        stop_event=Event(),
        count=3,
    )

    output = capsys.readouterr().out

    lines = output.splitlines()

    assert code == EXIT_SUCCESS
    assert len(lines) == 3

    for line in lines:
        assert json.loads(line)["status"] == "success"


def test_monitor_already_stopped(
    orchestrator: MetricsOrchestrator,
    capsys: pytest.CaptureFixture[str],
) -> None:
    event = Event()
    event.set()

    code = run_monitor(
        orchestrator,
        period=1.0,
        stop_event=event,
    )

    assert code == EXIT_SUCCESS
    assert capsys.readouterr().out == ""


def test_monitor_stop_during_collection(
    capsys: pytest.CaptureFixture[str],
) -> None:
    event = Event()

    def collector() -> int:
        event.set()
        return 42

    orchestrator = MetricsOrchestrator((CollectorSpec("example", collector),))

    code = run_monitor(
        orchestrator,
        period=60.0,
        stop_event=event,
    )

    assert code == EXIT_SUCCESS

    lines = capsys.readouterr().out.splitlines()

    assert len(lines) == 1


@pytest.mark.parametrize(
    "period",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_monitor_period(
    orchestrator: MetricsOrchestrator,
    period: float,
) -> None:
    with pytest.raises(ValueError):
        run_monitor(
            orchestrator,
            period=period,
            stop_event=Event(),
        )


def test_invalid_monitor_count(
    orchestrator: MetricsOrchestrator,
) -> None:
    with pytest.raises(ValueError):
        run_monitor(
            orchestrator,
            period=1.0,
            stop_event=Event(),
            count=0,
        )


def test_main_collect(
    orchestrator: MetricsOrchestrator,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with patch(
        "tuxops.agent.cli.create_orchestrator",
        return_value=orchestrator,
    ):
        code = main(["collect"])

    assert code == EXIT_SUCCESS

    data = json.loads(capsys.readouterr().out)

    assert data["metrics"]["example"] == 42


def test_main_monitor(
    orchestrator: MetricsOrchestrator,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with patch(
        "tuxops.agent.cli.create_orchestrator",
        return_value=orchestrator,
    ):
        code = main(
            [
                "monitor",
                "--period",
                "0.01",
                "--count",
                "2",
            ]
        )

    assert code == EXIT_SUCCESS

    assert len(capsys.readouterr().out.splitlines()) == 2


def test_invalid_configuration() -> None:
    code = main(["collect", "--interface", ""])

    assert code == 2


def test_main_execution_failure(
    orchestrator: MetricsOrchestrator,
) -> None:
    with (
        patch(
            "tuxops.agent.cli.create_orchestrator",
            return_value=orchestrator,
        ),
        patch(
            "tuxops.agent.cli.run_collect",
            side_effect=RuntimeError("Failure"),
        ),
    ):
        code = main(["collect"])

    assert code == EXIT_FAILURE
