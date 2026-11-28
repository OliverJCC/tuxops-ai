# CPU Collector

## Overview

The CPU collector measures aggregate Linux CPU utilization
using kernel counters exposed through `/proc/stat`.

It uses only the Python standard library and does not require
external monitoring dependencies.

## Data source

The aggregate `cpu` line in `/proc/stat` contains cumulative
CPU time counters expressed in USER_HZ units.

The collector processes the following counters:

- user
- nice
- system
- idle
- iowait
- irq
- softirq
- steal

Guest counters are excluded from the total because they are
already included in user and nice.

## Calculation

CPU utilization is calculated using two snapshots:

    total_delta = current.total - previous.total
    idle_delta = current.idle_total - previous.idle_total

    utilization = (total_delta - idle_delta) / total_delta * 100

Idle time includes idle and iowait.

## Design decisions

- Immutable data models using frozen dataclasses.
- Separation of filesystem access, parsing, and calculations.
- Configurable file paths for deterministic testing.
- Explicit validation of sampling intervals and counters.
- Synchronous sampling for the initial implementation.

## Usage

```python
from tuxops.agent.collectors.cpu import collect_cpu_usage

usage = collect_cpu_usage(interval=1.0)
print(f"CPU usage: {usage:.2f}%")
```

## Current limitations

- Aggregate CPU utilization only.
- No per-CPU measurements.
- No automatic recovery from inconsistent samples.
- Blocking sampling interval.
- Steal time is included in non-idle time.
- WSL2 measurements represent resources visible to Linux.

## Testing

The collector includes unit and integration tests covering
parsing, invalid inputs, filesystem access, boundary
conditions, and real Linux CPU measurements.
