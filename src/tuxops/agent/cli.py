import argparse
import logging
import math
import signal
import sys
import time
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path
from threading import Event
from types import FrameType

from tuxops.agent.orchestrator import (
    MetricsOrchestrator,
    MetricsSnapshot,
)
from tuxops.agent.registry import (
    CollectorConfig,
    build_default_collectors,
)
from tuxops.agent.serialization import snapshot_to_json

logger = logging.getLogger(__name__)

EXIT_SUCCESS = 0
EXIT_FAILURE = 1
EXIT_INVALID_ARGUMENTS = 2
EXIT_PARTIAL = 3


def positive_float(value: str) -> float:
    """Parse a finite positive floating-point argument."""
    try:
        result = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Expected a numeric value") from exc

    if not math.isfinite(result) or result <= 0:
        raise argparse.ArgumentTypeError("Expected a finite positive value")

    return result


def positive_int(value: str) -> int:
    """Parse a positive integer argument."""
    try:
        result = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Expected an integer value") from exc

    if result <= 0:
        raise argparse.ArgumentTypeError("Expected a positive integer")

    return result


def add_collection_arguments(
    parser: argparse.ArgumentParser,
) -> None:
    """Register shared metrics collection arguments."""
    parser.add_argument(
        "--interval",
        type=positive_float,
        default=1.0,
        help="Sampling interval in seconds",
    )

    parser.add_argument(
        "--workers",
        type=positive_int,
        default=8,
        help="Maximum collector worker count",
    )

    parser.add_argument(
        "--timeout",
        type=positive_float,
        default=10.0,
        help="Soft collection time budget in seconds",
    )

    parser.add_argument(
        "--interface",
        default="lo",
        help="Network interface name",
    )

    parser.add_argument(
        "--disk-path",
        type=Path,
        default=Path("/"),
        help="Filesystem path to monitor",
    )

    parser.add_argument(
        "--disk-device",
        default=None,
        help="Optional block device name",
    )

    parser.add_argument(
        "--process-limit",
        type=positive_int,
        default=10,
        help="Maximum entries per process ranking",
    )

    parser.add_argument(
        "--cgroup",
        default=None,
        help="Optional cgroup v2 path",
    )

    parser.add_argument(
        "--log-level",
        choices=(
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL",
        ),
        default="INFO",
        help="Logging verbosity",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the TuxOps agent command-line interface."""
    parser = argparse.ArgumentParser(
        prog="tuxops-agent",
        description="Linux resource monitoring agent",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('tuxops-ai')}",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    collect_parser = subparsers.add_parser(
        "collect",
        help="Collect a single metrics snapshot",
    )

    add_collection_arguments(collect_parser)

    collect_parser.add_argument(
        "--pretty",
        action="store_true",
        help="Format JSON with indentation",
    )

    monitor_parser = subparsers.add_parser(
        "monitor",
        help="Collect metrics periodically",
    )

    add_collection_arguments(monitor_parser)

    monitor_parser.add_argument(
        "--period",
        type=positive_float,
        default=5.0,
        help="Target collection period in seconds",
    )

    monitor_parser.add_argument(
        "--count",
        type=positive_int,
        default=None,
        help="Maximum number of snapshots",
    )

    return parser


def configure_logging(level: str) -> None:
    """Configure operational logging on stderr."""
    logging.basicConfig(
        level=level,
        stream=sys.stderr,
        format=("%(asctime)s | %(levelname)s | %(threadName)s | %(name)s | %(message)s"),
    )


def create_orchestrator(
    args: argparse.Namespace,
) -> MetricsOrchestrator:
    """Build a configured metrics orchestrator."""
    config = CollectorConfig(
        interval=args.interval,
        disk_path=args.disk_path,
        disk_device=args.disk_device,
        network_interface=args.interface,
        process_limit=args.process_limit,
        cgroup_path=args.cgroup,
    )

    return MetricsOrchestrator(
        collectors=build_default_collectors(config),
        max_workers=args.workers,
        timeout=args.timeout,
    )


def snapshot_exit_code(
    snapshot: MetricsSnapshot,
) -> int:
    """Convert snapshot status to a process exit code."""
    if snapshot.status == "success":
        return EXIT_SUCCESS

    if snapshot.status == "partial":
        return EXIT_PARTIAL

    return EXIT_FAILURE


def run_collect(
    orchestrator: MetricsOrchestrator,
    pretty: bool = False,
) -> int:
    """Collect and emit a single metrics snapshot."""
    snapshot = orchestrator.collect()

    output = snapshot_to_json(
        snapshot,
        indent=2 if pretty else None,
    )

    print(output, flush=True)

    return snapshot_exit_code(snapshot)


def run_monitor(
    orchestrator: MetricsOrchestrator,
    period: float,
    stop_event: Event,
    count: int | None = None,
) -> int:
    """Collect metrics periodically until stopped."""
    if not math.isfinite(period) or period <= 0:
        raise ValueError("Monitor period must be finite and positive")

    if count is not None and count <= 0:
        raise ValueError("Snapshot count must be positive")

    emitted = 0

    logger.info(
        "Starting periodic monitoring: period=%.2fs",
        period,
    )

    while not stop_event.is_set():
        started = time.monotonic()

        snapshot = orchestrator.collect()

        print(
            snapshot_to_json(snapshot, indent=None),
            flush=True,
        )

        emitted += 1

        if snapshot.status != "success":
            logger.warning(
                "Snapshot completed with status=%s",
                snapshot.status,
            )

        if count is not None and emitted >= count:
            break

        elapsed = time.monotonic() - started

        remaining = max(0.0, period - elapsed)

        if elapsed > period:
            logger.warning(
                "Collection exceeded monitor period: elapsed=%.4fs period=%.4fs",
                elapsed,
                period,
            )

        stop_event.wait(remaining)

    logger.info(
        "Monitoring stopped: snapshots=%d",
        emitted,
    )

    return EXIT_SUCCESS


def main(
    argv: Sequence[str] | None = None,
) -> int:
    """Run the TuxOps agent CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    configure_logging(args.log_level)

    try:
        orchestrator = create_orchestrator(args)
    except ValueError as exc:
        logger.error(
            "Invalid configuration: %s",
            exc,
        )

        return EXIT_INVALID_ARGUMENTS

    try:
        if args.command == "collect":
            return run_collect(
                orchestrator,
                pretty=args.pretty,
            )

        stop_event = Event()

        def handle_stop(
            signum: int,
            frame: FrameType | None,
        ) -> None:
            stop_event.set()

        previous_sigint = signal.signal(
            signal.SIGINT,
            handle_stop,
        )

        previous_sigterm = signal.signal(
            signal.SIGTERM,
            handle_stop,
        )

        try:
            return run_monitor(
                orchestrator,
                period=args.period,
                stop_event=stop_event,
                count=args.count,
            )
        finally:
            signal.signal(
                signal.SIGINT,
                previous_sigint,
            )

            signal.signal(
                signal.SIGTERM,
                previous_sigterm,
            )

    except KeyboardInterrupt:
        return 130

    except BrokenPipeError:
        return EXIT_FAILURE

    except Exception:
        logger.exception("Agent execution failed")

        return EXIT_FAILURE


if __name__ == "__main__":
    raise SystemExit(main())
