import logging
import math
import time
from concurrent.futures import (
    ThreadPoolExecutor,
    as_completed,
)
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, Protocol

logger = logging.getLogger(__name__)


class Collector(Protocol):
    def __call__(self) -> object:
        """Collect and return resource information."""
        ...


@dataclass(frozen=True, slots=True)
class CollectorSpec:
    name: str
    collect: Collector


@dataclass(frozen=True, slots=True)
class CollectorResult:
    name: str
    data: object
    duration_seconds: float


@dataclass(frozen=True, slots=True)
class CollectorError:
    name: str
    error_type: str
    message: str


@dataclass(frozen=True, slots=True)
class MetricsSnapshot:
    started_at: datetime
    completed_at: datetime
    duration_seconds: float
    results: tuple[CollectorResult, ...]
    errors: tuple[CollectorError, ...]

    @property
    def status(
        self,
    ) -> Literal["success", "partial", "failed"]:
        if not self.errors:
            return "success"

        if self.results:
            return "partial"

        return "failed"

    @property
    def successful_collectors(self) -> int:
        return len(self.results)

    @property
    def failed_collectors(self) -> int:
        return len(self.errors)


def execute_collector(
    spec: CollectorSpec,
) -> CollectorResult:
    """Execute a collector and measure its duration."""
    started = time.monotonic()

    logger.debug(
        "Starting collector: %s",
        spec.name,
    )

    data = spec.collect()

    elapsed = time.monotonic() - started

    logger.debug(
        "Collector completed: %s in %.4fs",
        spec.name,
        elapsed,
    )

    return CollectorResult(
        name=spec.name,
        data=data,
        duration_seconds=elapsed,
    )


class MetricsOrchestrator:
    """Coordinate concurrent Linux metrics collection."""

    def __init__(
        self,
        collectors: tuple[CollectorSpec, ...],
        max_workers: int = 8,
        timeout: float = 10.0,
    ) -> None:
        if not collectors:
            raise ValueError("At least one collector is required")

        if max_workers <= 0:
            raise ValueError("Worker count must be positive")

        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Timeout must be finite and positive")

        names = [spec.name for spec in collectors]

        if any(not name.strip() for name in names):
            raise ValueError("Collector names cannot be empty")

        if len(names) != len(set(names)):
            raise ValueError("Collector names must be unique")

        self._collectors = collectors
        self._max_workers = max_workers
        self._timeout = timeout

    def collect(self) -> MetricsSnapshot:
        """Execute collectors and return a unified snapshot."""
        started_at = datetime.now(UTC)
        started = time.monotonic()

        results: dict[str, CollectorResult] = {}
        errors: dict[str, CollectorError] = {}

        logger.info(
            "Starting metrics collection: %d collectors, %d workers",
            len(self._collectors),
            self._max_workers,
        )

        with ThreadPoolExecutor(
            max_workers=self._max_workers,
            thread_name_prefix="tuxops-collector",
        ) as executor:
            futures = {
                executor.submit(
                    execute_collector,
                    spec,
                ): spec
                for spec in self._collectors
            }

            processed: set[str] = set()

            try:
                remaining = max(
                    0.0,
                    self._timeout - (time.monotonic() - started),
                )

                for future in as_completed(
                    futures,
                    timeout=remaining,
                ):
                    spec = futures[future]

                    processed.add(spec.name)

                    try:
                        result = future.result()
                    except Exception as exc:
                        logger.exception(
                            "Collector failed: %s",
                            spec.name,
                        )

                        errors[spec.name] = CollectorError(
                            name=spec.name,
                            error_type=type(exc).__name__,
                            message=str(exc),
                        )
                    else:
                        results[spec.name] = result

            except TimeoutError:
                for future, spec in futures.items():
                    if spec.name in processed:
                        continue

                    cancelled = future.cancel()

                    logger.warning(
                        "Collector exceeded collection budget: %s; cancelled=%s",
                        spec.name,
                        cancelled,
                    )

                    errors[spec.name] = CollectorError(
                        name=spec.name,
                        error_type="TimeoutError",
                        message=("Collector exceeded collection time budget"),
                    )

        elapsed = time.monotonic() - started

        snapshot = MetricsSnapshot(
            started_at=started_at,
            completed_at=datetime.now(UTC),
            duration_seconds=elapsed,
            results=tuple(results[spec.name] for spec in self._collectors if spec.name in results),
            errors=tuple(errors[spec.name] for spec in self._collectors if spec.name in errors),
        )

        logger.info(
            "Collection completed: status=%s success=%d failed=%d duration=%.4fs",
            snapshot.status,
            snapshot.successful_collectors,
            snapshot.failed_collectors,
            snapshot.duration_seconds,
        )

        return snapshot
