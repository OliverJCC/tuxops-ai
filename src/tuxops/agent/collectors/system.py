import platform
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SystemInfo:
    hostname: str
    operating_system: str
    kernel_release: str
    architecture: str


def collect_system_info() -> SystemInfo:
    """Collect basic information about the current system."""
    return SystemInfo(
        hostname=platform.node(),
        operating_system=platform.system(),
        kernel_release=platform.release(),
        architecture=platform.machine(),
    )
