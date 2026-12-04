# Metrics Orchestrator

## Overview

The metrics orchestrator coordinates concurrent Linux
metrics collection, isolates collector failures, records
execution durations, and produces unified snapshots.

It uses only the Python standard library.

## Architecture

The orchestration layer consists of three modules:

- `orchestrator.py`: concurrent execution and failure handling.
- `registry.py`: collector configuration and registration.
- `serialization.py`: versioned JSON serialization.

## Collector contract

Collectors implement a structural callable protocol.

Each registered collector has a unique name and can
be invoked without arguments.

Configured functions are adapted using
`functools.partial`.

The orchestrator does not depend directly on specific
Linux collector implementations.

## Concurrent execution

Collectors execute concurrently using
`ThreadPoolExecutor`.

The worker count is configurable and defaults to eight.

Completed futures are processed using `as_completed`.

Successful results and errors are returned in their
original registration order.

## Failure handling

Collector exceptions are isolated and recorded without
discarding successful results from other collectors.

Snapshots expose three possible statuses:

- `success`: all collectors completed successfully.
- `partial`: some collectors failed.
- `failed`: all collectors failed.

Exceptions are also recorded through Python logging.

## Timeout semantics

The collection timeout is a soft time budget.

Collectors that exceed the budget are reported as
timed out and their results are excluded.

Pending futures are cancelled when possible.

Running threads cannot be forcibly interrupted.
Executor shutdown waits for active tasks to complete.

Consequently, total collection duration may exceed
the configured timeout.

## Default collector registry

The default registry supports:

- System information.
- CPU utilization.
- Memory and swap.
- Virtual memory activity.
- Load average.
- Filesystem usage.
- Network activity.
- Network interface metadata.
- Process resource rankings.
- System uptime and boot session information.
- Cgroup resource information.
- Cgroup CPU activity.
- Optional block device I/O monitoring.

## Serialization

Snapshots are serialized using a versioned JSON
representation.

Supported conversions include:

- Dataclasses to dictionaries.
- Datetimes to ISO 8601 strings.
- Timedeltas to seconds.
- Filesystem paths to strings.
- Tuples to arrays.

Non-finite floating-point values are rejected.

The initial schema version is 1.

## Observability

The orchestrator records:

- Collection start and completion timestamps.
- Total collection duration.
- Individual successful collector durations.
- Successful and failed collector counts.
- Collector exceptions and error messages.
- Collection timeout warnings.

## Design decisions

- Dependency injection through collector registration.
- Structural typing using Python Protocol.
- Thread-based concurrency for blocking collectors.
- Immutable result and configuration models.
- Monotonic clocks for duration measurements.
- Timezone-aware UTC timestamps.
- Deterministic result ordering.
- Partial failure isolation.
- Explicit soft timeout semantics.
- Separation of execution and serialization.

## Usage

```python
from tuxops.agent.orchestrator import MetricsOrchestrator
from tuxops.agent.registry import (
    CollectorConfig,
    build_default_collectors,
)
from tuxops.agent.serialization import snapshot_to_json

config = CollectorConfig(
    interval=1.0,
    disk_device="sdd",
    network_interface="eth0",
    process_limit=5,
)

orchestrator = MetricsOrchestrator(
    collectors=build_default_collectors(config),
    max_workers=8,
    timeout=10.0,
)

snapshot = orchestrator.collect()

print(snapshot_to_json(snapshot))
```

Device and interface names must match the target system.

## Current limitations

- Soft timeouts do not interrupt running threads.
- Executor shutdown may exceed the time budget.
- A permanently blocked collector can prevent completion.
- A new executor is created for each snapshot.
- Collector sampling windows are not strictly synchronized.
- Snapshots are not atomic.
- No continuous collection scheduler.
- No automatic counter baseline recovery.
- No automatic block device discovery.
- Not all auxiliary collector metrics are registered.
- Computed dataclass properties are not automatically
  included in JSON.
- No formal API schema validation yet.
- Error messages may require sanitization before
  external transmission.

## Testing

Unit and integration tests cover collector execution,
concurrency, worker limits, partial failures, total
failures, soft timeouts, deterministic ordering,
configuration validation, JSON serialization, and
real Linux metrics collection.
