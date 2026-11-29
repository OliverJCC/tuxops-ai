# Memory Collector

## Overview

The memory collector retrieves Linux RAM and swap statistics
from the kernel through `/proc/meminfo`.

It uses only the Python standard library and normalizes
memory measurements to bytes.

## Data source

The collector processes the following kernel fields:

- MemTotal
- MemFree
- MemAvailable
- Buffers
- Cached
- SwapTotal
- SwapFree

## Calculations

Memory utilization is calculated using available memory:

    used_bytes = total_bytes - available_bytes

    usage_percent = used_bytes / total_bytes * 100

Swap utilization is calculated as:

    swap_used_bytes = swap_total_bytes - swap_free_bytes

Systems without configured swap return 0% swap utilization.

## Design decisions

- Immutable and typed memory data models.
- Internal measurements expressed in bytes.
- MemAvailable-based memory utilization.
- Separation of filesystem access and parsing.
- Explicit validation of required fields and units.
- Configurable file paths for deterministic testing.

## Usage

```python
from tuxops.agent.collectors.memory import collect_memory_info

memory = collect_memory_info()

print(f"Memory usage: {memory.usage_percent:.2f}%")
print(f"Swap usage: {memory.swap_usage_percent:.2f}%")
```

## Current limitations

- Requires the expected fields from modern Linux kernels.
- Does not measure memory pressure directly.
- Does not measure page faults or swap activity.
- Does not account for individual cgroup memory limits.
- WSL2 measurements represent memory visible to Linux.

## Testing

Unit and integration tests cover data parsing, memory
calculations, swap utilization, missing fields, invalid
values, duplicate fields, and real Linux measurements.
