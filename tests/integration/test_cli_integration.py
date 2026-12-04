import json
import subprocess
import sys
from pathlib import Path


def run_agent(
    *arguments: str,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "tuxops.agent.cli",
            *arguments,
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def test_cli_help() -> None:
    result = run_agent("--help")

    assert result.returncode == 0
    assert "collect" in result.stdout
    assert "monitor" in result.stdout


def test_cli_version() -> None:
    result = run_agent("--version")

    assert result.returncode == 0
    assert "tuxops-agent" in result.stdout


def test_cli_collect() -> None:
    result = run_agent(
        "collect",
        "--interval",
        "0.1",
        "--interface",
        "lo",
        "--process-limit",
        "3",
    )

    assert result.returncode in (0, 3)

    data = json.loads(result.stdout)

    assert data["schema_version"] == 1
    assert "cpu" in data["metrics"]
    assert "memory" in data["metrics"]


def test_cli_pretty_json() -> None:
    result = run_agent(
        "collect",
        "--interval",
        "0.1",
        "--pretty",
    )

    assert result.returncode in (0, 3)
    assert len(result.stdout.splitlines()) > 1

    json.loads(result.stdout)


def test_cli_invalid_argument() -> None:
    result = run_agent(
        "collect",
        "--workers",
        "0",
    )

    assert result.returncode == 2
    assert result.stdout == ""
    assert "error:" in result.stderr


def test_cli_partial_failure() -> None:
    result = run_agent(
        "collect",
        "--interval",
        "0.1",
        "--interface",
        "tuxops-invalid",
    )

    assert result.returncode == 3

    data = json.loads(result.stdout)

    assert data["status"] == "partial"
    assert "network" in data["errors"]
    assert "cpu" in data["metrics"]


def test_cli_monitor_ndjson() -> None:
    result = run_agent(
        "monitor",
        "--interval",
        "0.1",
        "--period",
        "0.2",
        "--count",
        "3",
        "--process-limit",
        "2",
    )

    assert result.returncode == 0

    lines = result.stdout.splitlines()

    assert len(lines) == 3

    for line in lines:
        data = json.loads(line)

        assert data["schema_version"] == 1


def test_cli_stream_separation() -> None:
    result = run_agent(
        "collect",
        "--interval",
        "0.1",
        "--log-level",
        "INFO",
    )

    assert result.returncode in (0, 3)

    json.loads(result.stdout)

    assert "Starting metrics collection" in (result.stderr)


def test_installed_entry_point() -> None:
    executable = Path(sys.executable).parent / "tuxops-agent"

    result = subprocess.run(
        [str(executable), "--help"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert result.returncode == 0
    assert "tuxops-agent" in result.stdout
