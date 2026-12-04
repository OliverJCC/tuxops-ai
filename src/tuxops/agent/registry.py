import math
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from tuxops.agent.collectors.cgroups import (
    collect_cgroup_cpu_rates,
    collect_cgroup_info,
)
from tuxops.agent.collectors.cpu import collect_cpu_usage
from tuxops.agent.collectors.disk import collect_disk_info
from tuxops.agent.collectors.disk_io import (
    collect_disk_io_rates,
)
from tuxops.agent.collectors.load_average import (
    collect_load_average,
)
from tuxops.agent.collectors.memory import (
    collect_memory_info,
)
from tuxops.agent.collectors.network import (
    collect_interface_info,
    collect_network_rates,
)
from tuxops.agent.collectors.process import (
    collect_process_usage,
    top_processes,
)
from tuxops.agent.collectors.system import (
    collect_system_info,
)
from tuxops.agent.collectors.uptime import (
    collect_uptime_info,
)
from tuxops.agent.collectors.virtual_memory import (
    collect_vm_rates,
)
from tuxops.agent.orchestrator import CollectorSpec


@dataclass(frozen=True, slots=True)
class CollectorConfig:
    interval: float = 1.0
    disk_path: Path = Path("/")
    disk_device: str | None = None
    network_interface: str = "lo"
    process_limit: int = 10
    cgroup_path: str | None = None

    def __post_init__(self) -> None:
        if not math.isfinite(self.interval) or self.interval <= 0:
            raise ValueError("Interval must be finite and positive")

        if self.process_limit <= 0:
            raise ValueError("Process limit must be positive")

        if not self.network_interface.strip():
            raise ValueError("Network interface cannot be empty")

        if self.disk_device is not None and not self.disk_device.strip():
            raise ValueError("Disk device cannot be empty")


def collect_ranked_processes(
    interval: float,
    limit: int,
) -> dict[str, object]:
    """Collect process usage once and build resource rankings."""
    processes = collect_process_usage(interval)

    return {
        "observed_processes": len(processes),
        "top_cpu": top_processes(processes, "cpu", limit),
        "top_memory": top_processes(processes, "memory", limit),
        "top_major_faults": top_processes(processes, "major_faults", limit),
    }


def build_default_collectors(
    config: CollectorConfig,
) -> tuple[CollectorSpec, ...]:
    """Build the default Linux collector registry."""
    collectors = [
        CollectorSpec(
            "system",
            collect_system_info,
        ),
        CollectorSpec(
            "cpu",
            partial(
                collect_cpu_usage,
                interval=config.interval,
            ),
        ),
        CollectorSpec(
            "memory",
            collect_memory_info,
        ),
        CollectorSpec(
            "virtual_memory",
            partial(
                collect_vm_rates,
                interval=config.interval,
            ),
        ),
        CollectorSpec(
            "load_average",
            collect_load_average,
        ),
        CollectorSpec(
            "disk",
            partial(
                collect_disk_info,
                path=config.disk_path,
            ),
        ),
        CollectorSpec(
            "network",
            partial(
                collect_network_rates,
                config.network_interface,
                interval=config.interval,
            ),
        ),
        CollectorSpec(
            "network_info",
            partial(
                collect_interface_info,
                config.network_interface,
            ),
        ),
        CollectorSpec(
            "processes",
            partial(
                collect_ranked_processes,
                config.interval,
                config.process_limit,
            ),
        ),
        CollectorSpec(
            "uptime",
            collect_uptime_info,
        ),
        CollectorSpec(
            "cgroups",
            partial(
                collect_cgroup_info,
                config.cgroup_path,
            ),
        ),
        CollectorSpec(
            "cgroups_cpu",
            partial(
                collect_cgroup_cpu_rates,
                config.cgroup_path,
                interval=config.interval,
            ),
        ),
    ]

    if config.disk_device is not None:
        collectors.append(
            CollectorSpec(
                "disk_io",
                partial(
                    collect_disk_io_rates,
                    config.disk_device,
                    interval=config.interval,
                ),
            )
        )

    return tuple(collectors)
