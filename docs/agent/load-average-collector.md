# Load Average Collector

## Overview

The load average collector retrieves Linux system load
and scheduler statistics using `/proc/loadavg`.

It uses only the Python standard library.

## Data sources

- `/proc/loadavg`
- `os.cpu_count()`

## Supported metrics

- 1-minute load average.
- 5-minute load average.
- 15-minute load average.
- Runnable tasks.
- Total scheduling entities.
- Most recently allocated PID.
- Logical CPU count.
- Normalized load averages.

## Load normalization

Normalized load is calculated as:

    normalized_load = load_average / logical_cpus

Normalized load represents system demand relative to the
nominal number of logical CPUs.

It must not be interpreted as CPU utilization.

Linux load averages include runnable tasks and tasks in
uninterruptible sleep.

## Design decisions

- Immutable and typed data models.
- Separation of filesystem access and parsing.
- Configurable CPU count for deterministic testing.
- Explicit validation of floating-point values.
- Calculated properties for normalized load.
- Separation of metric collection and diagnostic logic.

## Usage

```python
from tuxops.agent.collectors.load_average import collect_load_average

load = collect_load_average()

print(f"Load 1m: {load.load_1m}")
print(f"Load 5m: {load.load_5m}")
print(f"Load 15m: {load.load_15m}")
print(f"Normalized load: {load.normalized_load_1m:.4f}")
```

## Current limitations

- System-wide metrics only.
- CPU affinity restrictions are not considered.
- CPU quotas imposed by cgroups are not considered.
- No CPU Pressure Stall Information (PSI).
- Load average alone cannot identify the root cause
  of resource saturation.

## Testing

Unit and integration tests cover parsing, normalization,
invalid inputs, CPU detection failures, filesystem access,
and real Linux scheduler statistics.
