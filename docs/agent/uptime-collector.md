# Uptime Collector

## Overview

The uptime collector monitors Linux system uptime,
accumulated CPU idle time, and kernel boot session
information.

It uses only the Python standard library.

## Data sources

- `/proc/uptime`
- `/proc/stat`
- `/proc/sys/kernel/random/boot_id`

## Supported metrics

- System uptime in seconds.
- Accumulated CPU idle time.
- Unix boot timestamp.
- UTC boot time.
- Kernel boot session identifier.
- UTC collection timestamp.

## Boot session identification

The Linux boot ID identifies a kernel boot session.

Snapshots from different boot sessions must not be
used together to calculate cumulative counter rates.

Matching boot IDs are necessary but do not guarantee
that individual resource counters remain comparable.

## Time representation

System uptime is represented in seconds.

Boot timestamps are represented using Unix timestamps
and converted to timezone-aware UTC datetime objects.

Collection timestamps are recorded in UTC.

Accumulated CPU idle time may exceed system uptime
because it includes multiple logical processors.

## Design decisions

- Immutable and typed data models.
- Separate parsing and collection responsibilities.
- Explicit validation of uptime counters.
- UUID validation and normalization.
- Timezone-aware UTC timestamps.
- Exception chaining for invalid timestamp conversion.
- Configurable procfs root for deterministic testing.
- Centralized boot session comparison.

## Usage

```python
from tuxops.agent.collectors.uptime import (
    collect_uptime_info,
    same_boot_session,
)

previous = collect_uptime_info()
current = collect_uptime_info()

print(current.uptime_duration)
print(current.boot_time.isoformat())
print(current.boot_id)

print(same_boot_session(previous, current))
```

## Current limitations

- System-wide kernel uptime only.
- No service-level uptime monitoring.
- No persistent boot session history.
- No automatic counter baseline recovery.
- Procfs reads are not atomic.
- System uptime does not represent service availability.
- Boot ID identifies a kernel session, not a permanent
  agent or machine identity.

## Testing

Unit and integration tests cover uptime parsing,
timestamp conversion, UUID validation, invalid inputs,
missing files, UTC timestamps, boot session comparisons,
simulated reboot detection, and real Linux measurements.
