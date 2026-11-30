import math
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class NetworkStats:
    interface: str
    rx_bytes: int
    rx_packets: int
    rx_errors: int
    rx_dropped: int
    tx_bytes: int
    tx_packets: int
    tx_errors: int
    tx_dropped: int


@dataclass(frozen=True, slots=True)
class NetworkRates:
    interface: str
    rx_bytes_per_second: float
    tx_bytes_per_second: float
    rx_packets_per_second: float
    tx_packets_per_second: float
    rx_errors_per_second: float
    tx_errors_per_second: float
    rx_dropped_per_second: float
    tx_dropped_per_second: float
    elapsed_seconds: float

    @property
    def rx_bits_per_second(self) -> float:
        return self.rx_bytes_per_second * 8

    @property
    def tx_bits_per_second(self) -> float:
        return self.tx_bytes_per_second * 8


@dataclass(frozen=True, slots=True)
class InterfaceInfo:
    name: str
    ifindex: int
    mac_address: str
    mtu: int
    operstate: str
    speed_mbps: int | None
    is_loopback: bool


def parse_net_dev(content: str) -> dict[str, NetworkStats]:
    """Parse Linux network interface counters."""
    interfaces: dict[str, NetworkStats] = {}

    for line in content.splitlines():
        if not line.strip() or "|" in line:
            continue

        name, separator, raw_counters = line.rpartition(":")

        if not separator:
            raise ValueError("Invalid network statistics format")

        interface = name.strip()

        if not interface:
            raise ValueError("Missing network interface name")

        if interface in interfaces:
            raise ValueError(f"Duplicate network interface: {interface}")

        fields = raw_counters.split()

        if len(fields) != 16:
            raise ValueError(f"Invalid network counters: {interface}")

        counters = [int(value) for value in fields]

        if any(value < 0 for value in counters):
            raise ValueError(f"Negative network counter: {interface}")

        interfaces[interface] = NetworkStats(
            interface=interface,
            rx_bytes=counters[0],
            rx_packets=counters[1],
            rx_errors=counters[2],
            rx_dropped=counters[3],
            tx_bytes=counters[8],
            tx_packets=counters[9],
            tx_errors=counters[10],
            tx_dropped=counters[11],
        )

    return interfaces


def read_net_dev(
    path: Path = Path("/proc/net/dev"),
) -> dict[str, NetworkStats]:
    """Read network counters from the Linux kernel."""
    return parse_net_dev(path.read_text(encoding="utf-8"))


def calculate_network_rates(
    previous: NetworkStats,
    current: NetworkStats,
    elapsed: float,
) -> NetworkRates:
    """Calculate network activity between two snapshots."""
    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Elapsed time must be finite and positive")

    if previous.interface != current.interface:
        raise ValueError("Cannot compare different network interfaces")

    rx_bytes = current.rx_bytes - previous.rx_bytes
    tx_bytes = current.tx_bytes - previous.tx_bytes

    rx_packets = current.rx_packets - previous.rx_packets
    tx_packets = current.tx_packets - previous.tx_packets

    rx_errors = current.rx_errors - previous.rx_errors
    tx_errors = current.tx_errors - previous.tx_errors

    rx_dropped = current.rx_dropped - previous.rx_dropped
    tx_dropped = current.tx_dropped - previous.tx_dropped

    deltas = (
        rx_bytes,
        tx_bytes,
        rx_packets,
        tx_packets,
        rx_errors,
        tx_errors,
        rx_dropped,
        tx_dropped,
    )

    if any(delta < 0 for delta in deltas):
        raise ValueError("Network counters decreased")

    return NetworkRates(
        interface=current.interface,
        rx_bytes_per_second=rx_bytes / elapsed,
        tx_bytes_per_second=tx_bytes / elapsed,
        rx_packets_per_second=rx_packets / elapsed,
        tx_packets_per_second=tx_packets / elapsed,
        rx_errors_per_second=rx_errors / elapsed,
        tx_errors_per_second=tx_errors / elapsed,
        rx_dropped_per_second=rx_dropped / elapsed,
        tx_dropped_per_second=tx_dropped / elapsed,
        elapsed_seconds=elapsed,
    )


def collect_network_rates(
    interface: str,
    interval: float = 1.0,
    path: Path = Path("/proc/net/dev"),
) -> NetworkRates:
    """Collect activity for a selected network interface."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("Sampling interval must be finite and positive")

    previous = read_net_dev(path)

    if interface not in previous:
        raise ValueError(f"Unknown network interface: {interface}")

    started = time.monotonic()

    time.sleep(interval)

    current = read_net_dev(path)
    elapsed = time.monotonic() - started

    if interface not in current:
        raise ValueError(f"Network interface disappeared: {interface}")

    return calculate_network_rates(
        previous[interface],
        current[interface],
        elapsed,
    )


def collect_interface_info(
    interface: str,
    sysfs_root: Path = Path("/sys/class/net"),
) -> InterfaceInfo:
    """Collect Linux network interface metadata."""
    if not interface or interface in (".", "..") or "/" in interface or "\x00" in interface:
        raise ValueError("Invalid network interface name")

    base = sysfs_root / interface

    def read_field(field: str) -> str:
        return (base / field).read_text(encoding="utf-8").strip()

    ifindex = int(read_field("ifindex"))
    mtu = int(read_field("mtu"))
    mac_address = read_field("address")
    operstate = read_field("operstate")
    hardware_type = int(read_field("type"))

    if ifindex <= 0 or mtu <= 0:
        raise ValueError("Invalid interface metadata")

    try:
        speed = int(read_field("speed"))
    except OSError:
        speed = None

    if speed is not None and speed <= 0:
        speed = None

    return InterfaceInfo(
        name=interface,
        ifindex=ifindex,
        mac_address=mac_address,
        mtu=mtu,
        operstate=operstate,
        speed_mbps=speed,
        is_loopback=hardware_type == 772,
    )
