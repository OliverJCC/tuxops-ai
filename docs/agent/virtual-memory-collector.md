# Virtual Memory Collector

## Overview

The virtual memory collector monitors Linux virtual memory
activity and memory pressure using kernel interfaces.

It uses only the Python standard library.

## Data sources

- `/proc/vmstat`
- `/proc/pressure/memory`

## Supported metrics

- Total page faults.
- Minor and major page faults.
- Swap-in and swap-out page counters.
- OOM kill events.
- Page fault rates per second.
- Swap activity rates per second.
- Memory Pressure Stall Information (PSI).

## Rate calculation

Activity rates are calculated using two cumulative counter
snapshots and the actual elapsed sampling time.

    rate = (current_counter - previous_counter) / elapsed

A monotonic clock is used to prevent wall-clock adjustments
from affecting duration measurements.

## Memory pressure

The collector supports both PSI categories:

- some: at least some tasks are stalled.
- full: all non-idle tasks are simultaneously stalled.

Pressure averages are available for 10, 60, and 300 seconds.
Cumulative stall time is expressed in microseconds.

## Design decisions

- Immutable and typed data models.
- Separation of cumulative counters and calculated rates.
- Composition of nested pressure data models.
- Monotonic clock for elapsed time measurements.
- Explicit validation of counters and sampling intervals.
- Configurable filesystem paths for testing.

## Usage

```python
from tuxops.agent.collectors.virtual_memory import (
    collect_memory_pressure,
    collect_vm_rates,
    read_vmstat,
)

print(read_vmstat())
print(collect_vm_rates(interval=1.0))
print(collect_memory_pressure())
```

## Current limitations

- System-wide metrics only.
- Synchronous sampling.
- No automatic recovery from counter resets.
- Memory PSI requires kernel support.
- No detailed page reclaim statistics.
- No per-process or cgroup-specific measurements.

## Testing

Unit and integration tests cover parsing, counter rates,
invalid inputs, counter resets, memory pressure validation,
and real Linux kernel measurements.
