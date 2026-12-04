# TuxOps AI
[![CI](https://github.com/OliverJCC/tuxops-ai/actions/workflows/ci.yaml/badge.svg)](https://github.com/OliverJCC/tuxops-ai/actions/workflows/ci.yaml)

An open-source Linux infrastructure monitoring and AI-powered troubleshooting platform.

## Overview

TuxOps AI aims to combine Linux system monitoring, distributed systems, and artificial intelligence to help administrators investigate infrastructure problems using real system data and technical documentation.

The project is currently under active development.

## Current Features

- Linux system information collection.
- Immutable, typed data models.
- Unit and integration testing.
- Reproducible Python dependency management.
- Static type checking and automated code quality checks.
- Aggregate CPU utilization monitoring using `/proc/stat`.
- Configurable CPU sampling intervals.
- CPU counter validation and error handling.
- Linux RAM and swap monitoring using `/proc/meminfo`.
- Available-memory-based utilization calculations.
- Memory metric normalization to bytes.
- Validation of memory statistics and required kernel fields.
- Virtual memory activity monitoring using `/proc/vmstat`.
- Minor and major page fault rate calculations.
- Swap activity and OOM kill event monitoring.
- Memory Pressure Stall Information (PSI).
- Monotonic-clock-based metric sampling.
- Linux system load monitoring using `/proc/loadavg`.
- 1, 5, and 15-minute load averages.
- Scheduler task statistics and logical CPU detection.
- CPU-normalized load calculations.
- Linux filesystem capacity monitoring using `os.statvfs()`.
- Free, available, and reserved storage calculations.
- Inode utilization monitoring.
- Read-only filesystem detection.
- Mount discovery using `/proc/self/mountinfo`.
- Mount namespace-aware filesystem discovery.
- Block device performance monitoring using `/proc/diskstats`.
- Read and write throughput and IOPS calculations.
- Average read and write latency measurements.
- Device busy time and I/O queue depth monitoring.
- Block device identity and counter validation.
- Linux network interface monitoring using `/proc/net/dev`.
- Receive and transmit throughput calculations.
- Packet, error, and dropped packet rate monitoring.
- Interface metadata collection using sysfs.
- MTU, MAC address, and reported link speed detection.
- Loopback interface identification.
- Network counter validation and disappearance detection.
- Linux process monitoring using native procfs interfaces.
- Per-process CPU utilization and page fault rates.
- Resident and virtual memory statistics.
- Process discovery and configurable resource rankings.
- PID reuse detection using process start time.
- Process-level I/O and file descriptor monitoring.
- Handling of disappearing and inaccessible processes.
- Linux system uptime and accumulated CPU idle monitoring.
- Kernel boot timestamp and boot session identification.
- Timezone-aware UTC collection timestamps.
- Boot ID validation and normalization.
- Boot session comparison for counter continuity checks.
- Linux cgroups v2 resource monitoring.
- Cgroup CPU quotas, utilization, and throttling.
- Cgroup memory usage, local limits, and OOM events.
- Cgroup task counts and local PID limits.
- Automatic current cgroup discovery.
- Explicit cgroup selection and path validation.
- Handling of unavailable controllers and unlimited limits.
- Concurrent Linux metrics collection using ThreadPoolExecutor.
- Configurable collector registry and dependency injection.
- Structural collector contracts using Python Protocol.
- Unified metrics snapshots with partial failure isolation.
- Configurable worker counts and soft collection timeouts.
- Collector-level execution duration and logging.
- Versioned JSON serialization.
- Configurable process resource rankings.
- Linux monitoring command-line interface.
- Single and periodic metrics collection.
- Configurable sampling intervals and worker counts.
- JSON and NDJSON output.
- Separate metrics and operational logging streams.
- Explicit process exit codes.
- Graceful shutdown support for SIGINT and SIGTERM.
- Python console script entry point.



## Roadmap

- [ ] CPU, memory, disk, network, and process monitoring.
- [ ] Linux systemd service and Debian packaging.
- [ ] REST API and persistent storage.
- [ ] Asynchronous event processing and alerting.
- [ ] Web-based monitoring dashboard.
- [ ] LLM integration and retrieval-augmented generation (RAG).
- [ ] Model Context Protocol (MCP) diagnostic tools.
- [ ] AI-powered incident investigation agents.
- [ ] Infrastructure observability and CI/CD.

## Technology Stack

Current: Python 3.12, uv, setuptools, Ruff, mypy, pytest, and Git.

Planned: FastAPI, PostgreSQL, Redis, Docker, React, Qdrant, LangGraph, and MCP.

## Getting Started

### Prerequisites

- Linux or WSL2.
- Git.
- uv.

### Installation

```bash
git clone git@github.com:OliverJCC/tuxops-ai.git
cd tuxops-ai
uv sync --locked
```

### Run the system collector

```bash
uv run python -c "from tuxops.agent.collectors.system import collect_system_info; print(collect_system_info())"
```

### Run quality checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -v
```

## Agent CLI

Install the development environment:

```bash
uv sync --dev
```

Display available commands:

```bash
uv run tuxops-agent --help
```

Collect a single snapshot:

```bash
uv run tuxops-agent collect --pretty
```

Collect metrics periodically:

```bash
uv run tuxops-agent monitor --interval 1 --period 5
```

Collect network and block device metrics:

```bash
uv run tuxops-agent collect \
    --interface eth0 \
    --disk-device sdd \
    --workers 8
```

Network interface and block device names must match
the target Linux system.

## Performance

A local benchmark on Ubuntu WSL2 measured the median
collection duration across three runs per worker
configuration using 13 registered collectors and
a one-second sampling interval.

| Workers | Median duration | Speedup |
|---------|-----------------|---------|
| 1       | 6.0125 s        | 1.00x   |
| 2       | 3.0086 s        | 2.00x   |
| 4       | 2.0087 s        | 2.99x   |
| 8       | 1.0193 s        | 5.90x   |
| 16      | 1.0196 s        | 5.90x   |

Concurrent collection with eight workers reduced
collection latency by approximately 83%.

Results are environment- and workload-dependent.

## Quality Assurance

The Linux monitoring agent currently includes
449 passing automated tests.

Development quality checks:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -q
```

Continuous integration is configured using GitHub Actions.


## Architecture Decisions

Architecture Decision Records (ADRs) are available in [docs/decisions](docs/decisions/).

## License

MIT License.

