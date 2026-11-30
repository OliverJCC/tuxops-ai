# Process Collector

## Overview

The process collector monitors Linux process statistics,
resource utilization, and process-level activity using
native kernel interfaces.

It uses only the Python standard library.

## Data sources

- `/proc/[pid]/stat`
- `/proc/[pid]/io`
- `/proc/[pid]/fd/`
- `os.sysconf()`

## Supported metrics

- Process ID and parent process ID.
- Process name and execution state.
- Thread count.
- Process start time.
- User and system CPU time.
- Resident memory (RSS).
- Virtual memory (VSZ).
- Minor and major page faults.
- Process CPU utilization.
- Page fault rates.
- Cumulative process I/O statistics.
- Visible open file descriptor count.

## Process identity

Processes are identified using a combination of PID
and process start time:

    identity = (pid, start_time_ticks)

This reduces the risk of comparing unrelated processes
when Linux reuses process identifiers.

## CPU utilization

CPU utilization is calculated using two process
snapshots and elapsed monotonic time.

    cpu_seconds = cpu_ticks_delta / clock_ticks

    cpu_percent = cpu_seconds / elapsed_seconds * 100

A value of 100% represents the capacity of one logical
CPU. Multithreaded processes can exceed 100%.

## Process discovery

Process identifiers are discovered using a generator
that iterates over numeric entries in procfs.

Processes that disappear or cannot be accessed due
to insufficient permissions are skipped during
snapshot collection.

## Process ranking

Processes can be ranked using:

- CPU utilization.
- Resident memory.
- Major page fault rates.

The ranking function supports configurable result limits.

## Design decisions

- Immutable and typed data models.
- Native Linux interfaces without external dependencies.
- Generator-based process discovery.
- PID reuse detection.
- Dictionary-based snapshot comparisons.
- Monotonic-clock-based sampling.
- Explicit handling of expected process access errors.
- Separate collection of additional I/O and descriptor metrics.
- Data minimization to avoid collecting sensitive arguments.

## Usage

```python
from tuxops.agent.collectors.process import (
    collect_process_usage,
    top_processes,
)

processes = collect_process_usage(interval=1.0)

for item in top_processes(processes, "cpu", 10):
    print(
        item.process.pid,
        item.process.name,
        item.cpu_percent,
    )
```

## Current limitations

- Synchronous process sampling.
- Process snapshots are not atomic.
- Shared sampling duration for all processes.
- Short-lived processes may be missed.
- Full sorting is used for process ranking.
- No PSS memory accounting.
- No process-level I/O rate calculations.
- No process command-line collection.
- No logging of skipped processes.
- Additional process details may require permissions.
- Process visibility depends on the PID namespace.

## Testing

Unit and integration tests cover process parsing,
CPU calculations, memory statistics, PID reuse,
process discovery, disappearing processes, permission
errors, process ranking, I/O counters, file descriptors,
mocked sampling intervals, and real Linux processes.
