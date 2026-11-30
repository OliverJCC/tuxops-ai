# Network Collector

## Overview

The network collector monitors Linux network interface
activity and interface metadata using native kernel
interfaces.

It uses only the Python standard library.

## Data sources

- `/proc/net/dev`
- `/sys/class/net/`

## Supported metrics

- Cumulative received and transmitted bytes.
- Cumulative received and transmitted packets.
- Receive and transmit error counters.
- Receive and transmit dropped packet counters.
- Network throughput in bytes and bits per second.
- Packet rates.
- Error and drop rates.
- Interface index.
- MAC address.
- Maximum Transmission Unit (MTU).
- Operational state.
- Reported link speed.
- Loopback interface detection.

## Rate calculation

Network activity is calculated using two cumulative
counter snapshots and the actual elapsed sampling time.

    rate = (current_counter - previous_counter) / elapsed

Throughput is internally expressed in bytes per second.

Bit rates are calculated as:

    bits_per_second = bytes_per_second * 8

A monotonic clock is used for elapsed time measurements.

## Interface metadata

Interface metadata is collected separately from traffic
statistics using sysfs.

Unavailable or non-positive reported link speeds are
represented as None.

## Design decisions

- Immutable and typed data models.
- Separation of counters, rates, and interface metadata.
- Dictionary-based interface lookup.
- Monotonic-clock-based sampling.
- Explicit network interface selection.
- Detection of decreasing counters.
- Handling of disappearing interfaces.
- Configurable filesystem paths.
- Basic interface name validation.

## Usage

```python
from tuxops.agent.collectors.network import (
    read_net_dev,
    collect_network_rates,
    collect_interface_info,
)

interfaces = read_net_dev()

for name, stats in interfaces.items():
    print(name, stats)

rates = collect_network_rates("lo", interval=1.0)

print(rates.rx_bytes_per_second)
print(rates.tx_bytes_per_second)

info = collect_interface_info("lo")

print(info.mtu)
print(info.operstate)
print(info.speed_mbps)
```

## Current limitations

- Synchronous sampling.
- Explicit interface selection.
- No automatic recovery from counter resets.
- No persistent interface identity validation.
- No TCP retransmission metrics.
- No end-to-end latency or packet loss measurements.
- Reported link speed does not guarantee actual throughput.
- Interface visibility depends on the network namespace.
- WSL2 statistics may represent virtual interfaces.

## Testing

Unit and integration tests cover network counter parsing,
throughput calculations, packet rates, error rates,
counter resets, disappearing interfaces, interface
metadata, invalid interface names, mocked sampling,
and real Linux network interfaces.
