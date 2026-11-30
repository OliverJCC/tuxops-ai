# Disk Collector

## Overview

The disk collector monitors Linux filesystem capacity,
inode utilization, and mount information.

It uses only the Python standard library and Linux
kernel interfaces.

## Data sources

- `os.statvfs()`
- `/proc/self/mountinfo`

## Supported metrics

- Total filesystem capacity.
- Used filesystem capacity.
- Free and available storage.
- Reserved or unavailable free blocks.
- Filesystem utilization.
- User-visible storage utilization.
- Total, free, and available inodes.
- Inode utilization.
- Read-only filesystem status.
- Mount points and filesystem types.

## Calculations

All storage capacity measurements are normalized to bytes.

    used_bytes = total_bytes - free_bytes

    reserved_bytes = free_bytes - available_bytes

    usage_percent = used_bytes / total_bytes * 100

    user_usage_percent = (
        used_bytes / (used_bytes + available_bytes) * 100
    )

    inode_usage_percent = (
        used_inodes / total_inodes * 100
    )

Unavailable percentage calculations return None.

## Mount discovery

Mount information is retrieved from the current process
mount namespace using `/proc/self/mountinfo`.

Escaped filesystem paths are decoded before being
returned to the caller.

## Design decisions

- Immutable and typed data models.
- Direct filesystem statistics using os.statvfs().
- No subprocess dependency for metric collection.
- Separate capacity collection and mount discovery.
- Internal storage measurements expressed in bytes.
- Explicit handling of unavailable metrics.
- Validation of filesystem counters.

## Usage

```python
from pathlib import Path

from tuxops.agent.collectors.disk import (
    collect_disk_info,
    discover_mounts,
)

disk = collect_disk_info(Path("/"))

print(disk.usage_percent)
print(disk.inode_usage_percent)
print(disk.read_only)

for mount in discover_mounts():
    print(mount.mount_point, mount.filesystem)
```

## Current limitations

- Filesystem statistics are collected for explicit paths.
- No automatic filesystem filtering.
- No timeout handling for remote filesystems.
- No automatic recovery from filesystem access errors.
- Unusual filesystem counters may require additional support.
- WSL2 virtual disk capacity does not necessarily represent
  available physical storage on the Windows host.
- Device-level I/O activity is not yet monitored.

## Testing

Unit and integration tests cover filesystem calculations,
inode statistics, read-only flags, mount parsing,
escaped paths, dependency failures, and real Linux
filesystem measurements.
