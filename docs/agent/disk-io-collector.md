# Disk I/O Collector

## Overview

The disk I/O collector monitors Linux block device activity
and storage performance using kernel statistics.

It uses only the Python standard library.

## Data source

- `/proc/diskstats`

## Supported metrics

- Completed read and write operations.
- Merged read and write operations.
- Cumulative bytes read and written.
- Read and write throughput.
- Read and write operations per second (IOPS).
- Average read and write latency.
- Device busy time.
- Average I/O queue depth.
- Current I/O operations in progress.

## Calculations

Throughput is calculated using cumulative sector counters.
Linux disk statistics use 512-byte accounting sectors.

    throughput = sector_delta * 512 / elapsed_seconds

IOPS are calculated as:

    iops = operation_delta / elapsed_seconds

Average latency is calculated as:

    latency_ms = time_delta_ms / operation_delta

Device busy time is calculated as:

    busy_percent = io_time_delta_ms / elapsed_ms * 100

Average queue depth is calculated as:

    queue_depth = weighted_io_time_delta_ms / elapsed_ms

Latency measurements return None when no corresponding
operations are completed during the sampling interval.

## Design decisions

- Immutable and typed data models.
- Separation of cumulative counters and calculated rates.
- Dictionary-based device lookup.
- Monotonic clock for elapsed time measurements.
- Explicit device selection to avoid double counting.
- Device identity validation using major and minor numbers.
- Detection of decreasing counters.
- Handling of disappearing block devices.
- Configurable sampling intervals and filesystem paths.

## Usage

```python
from tuxops.agent.collectors.disk_io import (
    collect_disk_io_rates,
    read_diskstats,
)

devices = read_diskstats()

for name, stats in devices.items():
    print(name, stats.bytes_read, stats.bytes_written)

rates = collect_disk_io_rates("sdd", interval=1.0)

print(rates.read_iops)
print(rates.write_iops)
print(rates.busy_percent)
print(rates.average_queue_depth)
```

Replace "sdd" with an available block device.

## Current limitations

- Synchronous sampling.
- Explicit block device selection.
- No automatic recovery from counter resets.
- No persistent device identification.
- No discard or flush operation metrics.
- No latency percentile measurements.
- Busy time alone does not indicate device saturation.
- WSL2 statistics represent virtual block devices.

## Testing

Unit and integration tests cover parsing, sector conversion,
throughput, IOPS, latency calculations, queue depth, device
identity, counter resets, disappearing devices, mocked
sampling intervals, and real Linux kernel measurements.
