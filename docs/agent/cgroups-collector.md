# Cgroups Collector

## Overview

The cgroups collector monitors Linux cgroup v2 resource
accounting, local resource limits, CPU throttling,
memory events, and task counts.

It uses only the Python standard library and native
Linux kernel interfaces.

## Data sources

- `/proc/self/cgroup`
- `/sys/fs/cgroup/`
- `cpu.max`
- `cpu.stat`
- `memory.current`
- `memory.max`
- `memory.high`
- `memory.events`
- `pids.current`
- `pids.max`

## Supported metrics

### CPU

- Local CPU quota and scheduling period.
- Equivalent CPU capacity.
- Cumulative CPU usage.
- User and system CPU time.
- CPU throttling counters.
- CPU utilization.
- Relative local quota utilization.
- Throttled period percentage.
- Accumulated throttling time rates.

### Memory

- Current memory consumption.
- Local maximum memory limit.
- Memory high threshold.
- Memory high and maximum limit events.
- OOM events and OOM kills.
- Relative local memory utilization.

### Tasks

- Current task count.
- Local task limit.
- Relative task utilization.

## Cgroup discovery

The current process cgroup is discovered through
`/proc/self/cgroup`.

Explicit cgroup paths are also supported.

Paths are resolved within the configured cgroup root
and validated against directory traversal and symbolic
link escapes.

## CPU calculations

CPU utilization is calculated using cumulative CPU
usage counters and monotonic elapsed time.

    cpu_percent = (
        usage_delta_usec / (elapsed_seconds * 1000000)
    ) * 100

A value of 100% represents one logical CPU.

Equivalent CPU quota:

    quota_cpus = quota_usec / period_usec

Relative quota utilization:

    quota_usage_percent = cpu_percent / quota_cpus

Throttled period percentage:

    throttled_periods_percent = (
        throttled_delta / periods_delta
    ) * 100

Quota utilization is unavailable when the local CPU
quota is unlimited or changes between snapshots.

## Missing and unlimited resources

An unavailable controller model is represented as None.

An available controller with an unlimited local
resource limit uses None for the corresponding limit.

Unavailable counters and non-calculable percentages
are also represented explicitly.

## Design decisions

- Exclusive support for cgroups v2.
- Immutable and typed data models.
- Separate CPU, memory, and task accounting models.
- Composition-based unified cgroup model.
- Reusable key-value and limit parsers.
- Read-only resource monitoring.
- Configurable procfs and cgroup filesystem roots.
- Basic path traversal and symbolic link validation.
- Monotonic-clock-based CPU sampling.
- Detection of decreasing counters.
- Detection of cgroup membership changes.
- Explicit handling of unavailable controllers.

## Usage

```python
from tuxops.agent.collectors.cgroups import (
    collect_cgroup_info,
    collect_cgroup_cpu_rates,
)

info = collect_cgroup_info()

print(info.path)
print(info.cpu)
print(info.memory)
print(info.pids)

if info.cpu is not None:
    rates = collect_cgroup_cpu_rates(interval=1.0)

    print(rates.cpu_percent)
    print(rates.quota_usage_percent)
    print(rates.throttled_periods_percent)
```

## Current limitations

- No cgroups v1 support.
- Synchronous CPU sampling.
- Conventional cgroup v2 mount layout required.
- Local limits only; inherited effective limits are
  not calculated.
- No cpuset, I/O, RDMA, or huge page monitoring.
- No per-cgroup pressure stall information.
- No persistent cgroup identity tracking.
- No automatic counter reset recovery.
- Non-atomic filesystem reads.
- Missing controller files may also indicate that
  a cgroup disappeared during collection.
- Path validation is not a complete security sandbox.
- No resource configuration or modification.

## Testing

Unit and integration tests cover cgroup path discovery,
resource parsing, unlimited limits, missing controllers,
CPU calculations, quota changes, throttling counters,
counter resets, path traversal, symbolic link escapes,
mocked sampling intervals, and real Linux cgroups.
