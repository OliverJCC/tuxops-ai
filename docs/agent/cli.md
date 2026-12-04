# Agent CLI

## Overview

The TuxOps agent provides a command-line interface
for Linux resource monitoring.

It integrates the collector registry, concurrent metrics
orchestrator, and JSON serialization layer.

The CLI uses only the Python standard library.

## Entry point

The executable is registered through the console script
entry point defined in pyproject.toml.

    tuxops-agent = "tuxops.agent.cli:main"

## Commands

### collect

Collects a single unified metrics snapshot and exits.

```bash
tuxops-agent collect --interval 1 --pretty
```

### monitor

Collects metrics periodically and emits one JSON
document per line using NDJSON.

```bash
tuxops-agent monitor --interval 1 --period 5
```

A finite number of snapshots can also be configured.

```bash
tuxops-agent monitor --period 2 --count 5
```

## Configuration

Shared collection options:

- `--interval`: sampling interval in seconds.
- `--workers`: maximum collector worker count.
- `--timeout`: soft collection time budget.
- `--interface`: network interface name.
- `--disk-path`: filesystem path to monitor.
- `--disk-device`: optional block device name.
- `--process-limit`: maximum process ranking entries.
- `--cgroup`: optional cgroup v2 path.
- `--log-level`: operational logging verbosity.

The collect command additionally supports `--pretty`.

The monitor command additionally supports `--period`
and `--count`.

## Output streams

During metrics collection:

- stdout contains JSON or NDJSON metrics.
- stderr contains operational logs and errors.

This allows independent redirection and integration
with standard Linux command-line tools.

```bash
tuxops-agent collect > metrics.json 2> agent.log
```

```bash
tuxops-agent collect | jq '.metrics.cpu'
```

## Exit codes

- 0: successful collection or normal monitor termination.
- 1: complete collection failure or operational error.
- 2: invalid arguments or configuration.
- 3: partially successful single collection.
- 130: interrupted execution through KeyboardInterrupt.

The monitor command continues collecting after partial
or failed snapshots and returns zero on normal termination.

## Periodic scheduling

The monitor uses a monotonic clock to measure each
collection cycle.

The waiting duration is calculated as:

    wait = max(0, period - collection_duration)

Collection cycles do not overlap.

If collection exceeds the configured period, a warning
is logged and the next cycle can begin immediately.

## Graceful shutdown

The monitor installs handlers for SIGINT and SIGTERM.

A threading Event communicates termination requests
and interrupts waiting periods between collections.

Active collection operations are allowed to complete.

Previous signal handlers are restored on termination.

## Design decisions

- Argument parsing using argparse.
- Standard Python console script entry point.
- Installed package metadata for version reporting.
- Shared configuration with the collector registry.
- Separate stdout and stderr streams.
- Versioned JSON and NDJSON output.
- Explicit output flushing.
- Configurable exit codes.
- Monotonic-clock-based periodic scheduling.
- Non-overlapping collection cycles.
- Graceful shutdown using signal handlers.
- No additional runtime dependencies.

## Current limitations

- Soft timeouts cannot interrupt blocked collectors.
- Graceful shutdown depends on active operations ending.
- No external configuration file support.
- No automatic retry or backoff policy.
- No HTTP transport.
- No persistent local metric storage.
- No automatic block device discovery.
- No systemd service installation yet.
- Monitoring continues after failed snapshots.

## Testing

Unit and integration tests cover argument validation,
command defaults, exit codes, single collection,
JSON formatting, NDJSON streaming, periodic monitoring,
stop events, subprocess execution, stream separation,
and installed console script execution.
