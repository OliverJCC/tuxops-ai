from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from tuxops.agent.collectors.network import (
    NetworkStats,
    calculate_network_rates,
    collect_interface_info,
    collect_network_rates,
    parse_net_dev,
    read_net_dev,
)

VALID_NET_DEV = """\
Inter-| Receive | Transmit
 face |bytes packets errs drop fifo frame compressed multicast
    lo: 1000 10 0 0 0 0 0 0 1000 10 0 0 0 0 0 0
  eth0: 2000 20 2 3 0 0 0 0 3000 30 1 2 0 0 0 0
"""


@pytest.fixture
def previous_stats() -> NetworkStats:
    return parse_net_dev(VALID_NET_DEV)["eth0"]


@pytest.fixture
def current_stats(
    previous_stats: NetworkStats,
) -> NetworkStats:
    return replace(
        previous_stats,
        rx_bytes=6000,
        tx_bytes=9000,
        rx_packets=60,
        tx_packets=90,
        rx_errors=4,
        tx_errors=3,
        rx_dropped=7,
        tx_dropped=6,
    )


def test_parse_net_dev() -> None:
    interfaces = parse_net_dev(VALID_NET_DEV)

    assert set(interfaces) == {"lo", "eth0"}
    assert interfaces["eth0"].rx_bytes == 2000
    assert interfaces["eth0"].tx_bytes == 3000
    assert interfaces["eth0"].rx_packets == 20
    assert interfaces["eth0"].tx_packets == 30
    assert interfaces["eth0"].rx_errors == 2
    assert interfaces["eth0"].rx_dropped == 3
    assert interfaces["eth0"].tx_errors == 1
    assert interfaces["eth0"].tx_dropped == 2


def test_empty_net_dev() -> None:
    assert parse_net_dev("") == {}


def test_read_net_dev(tmp_path: Path) -> None:
    path = tmp_path / "dev"
    path.write_text(VALID_NET_DEV, encoding="utf-8")

    assert len(read_net_dev(path)) == 2


def test_missing_net_dev(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_net_dev(tmp_path / "missing")


@pytest.mark.parametrize(
    "content",
    [
        "invalid",
        "eth0: 100 20",
        ": 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16",
        "eth0: -1 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0",
        "eth0: abc 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0",
        VALID_NET_DEV + VALID_NET_DEV,
    ],
)
def test_invalid_net_dev(content: str) -> None:
    with pytest.raises(ValueError):
        parse_net_dev(content)


def test_network_throughput(
    previous_stats: NetworkStats,
    current_stats: NetworkStats,
) -> None:
    rates = calculate_network_rates(previous_stats, current_stats, 2.0)

    assert rates.rx_bytes_per_second == pytest.approx(2000)
    assert rates.tx_bytes_per_second == pytest.approx(3000)
    assert rates.rx_bits_per_second == pytest.approx(16000)
    assert rates.tx_bits_per_second == pytest.approx(24000)


def test_packet_rates(
    previous_stats: NetworkStats,
    current_stats: NetworkStats,
) -> None:
    rates = calculate_network_rates(previous_stats, current_stats, 2.0)

    assert rates.rx_packets_per_second == pytest.approx(20)
    assert rates.tx_packets_per_second == pytest.approx(30)


def test_error_and_drop_rates(
    previous_stats: NetworkStats,
    current_stats: NetworkStats,
) -> None:
    rates = calculate_network_rates(previous_stats, current_stats, 2.0)

    assert rates.rx_errors_per_second == 1.0
    assert rates.tx_errors_per_second == 1.0
    assert rates.rx_dropped_per_second == 2.0
    assert rates.tx_dropped_per_second == 2.0


def test_idle_interface(
    previous_stats: NetworkStats,
) -> None:
    rates = calculate_network_rates(previous_stats, previous_stats, 1.0)

    assert rates.rx_bytes_per_second == 0.0
    assert rates.tx_bytes_per_second == 0.0
    assert rates.rx_packets_per_second == 0.0


def test_different_interfaces(
    previous_stats: NetworkStats,
) -> None:
    current = replace(previous_stats, interface="lo")

    with pytest.raises(ValueError, match="different network interfaces"):
        calculate_network_rates(previous_stats, current, 1.0)


def test_counter_reset(
    previous_stats: NetworkStats,
) -> None:
    current = replace(previous_stats, rx_bytes=0)

    with pytest.raises(ValueError, match="counters decreased"):
        calculate_network_rates(previous_stats, current, 1.0)


@pytest.mark.parametrize(
    "elapsed",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_elapsed(
    previous_stats: NetworkStats,
    elapsed: float,
) -> None:
    with pytest.raises(ValueError):
        calculate_network_rates(previous_stats, previous_stats, elapsed)


@pytest.mark.parametrize(
    "interval",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_interval(interval: float) -> None:
    with pytest.raises(ValueError):
        collect_network_rates("eth0", interval)


def test_unknown_interface() -> None:
    with (
        patch(
            "tuxops.agent.collectors.network.read_net_dev",
            return_value={},
        ),
        pytest.raises(ValueError, match="Unknown network interface"),
    ):
        collect_network_rates("eth0")


def test_disappearing_interface(
    previous_stats: NetworkStats,
) -> None:
    with (
        patch(
            "tuxops.agent.collectors.network.read_net_dev",
            side_effect=[{"eth0": previous_stats}, {}],
        ),
        patch("tuxops.agent.collectors.network.time.sleep"),
        pytest.raises(ValueError, match="interface disappeared"),
    ):
        collect_network_rates("eth0")


def test_collect_network_rates(
    previous_stats: NetworkStats,
    current_stats: NetworkStats,
) -> None:
    with (
        patch(
            "tuxops.agent.collectors.network.read_net_dev",
            side_effect=[
                {"eth0": previous_stats},
                {"eth0": current_stats},
            ],
        ),
        patch(
            "tuxops.agent.collectors.network.time.monotonic",
            side_effect=[10.0, 12.0],
        ),
        patch("tuxops.agent.collectors.network.time.sleep") as mock_sleep,
    ):
        rates = collect_network_rates("eth0", 2.0)

    mock_sleep.assert_called_once_with(2.0)

    assert rates.elapsed_seconds == 2.0
    assert rates.rx_bytes_per_second == pytest.approx(2000)


@pytest.fixture
def fake_sysfs(tmp_path: Path) -> Path:
    interface = tmp_path / "eth0"
    interface.mkdir()

    fields = {
        "ifindex": "2",
        "mtu": "1500",
        "address": "02:00:00:00:00:01",
        "operstate": "up",
        "type": "1",
        "speed": "1000",
    }

    for name, value in fields.items():
        (interface / name).write_text(value + "\n", encoding="utf-8")

    return tmp_path


def test_collect_interface_info(
    fake_sysfs: Path,
) -> None:
    result = collect_interface_info("eth0", fake_sysfs)

    assert result.name == "eth0"
    assert result.ifindex == 2
    assert result.mtu == 1500
    assert result.mac_address == "02:00:00:00:00:01"
    assert result.operstate == "up"
    assert result.speed_mbps == 1000
    assert result.is_loopback is False


def test_unavailable_link_speed(
    fake_sysfs: Path,
) -> None:
    (fake_sysfs / "eth0" / "speed").unlink()

    result = collect_interface_info("eth0", fake_sysfs)

    assert result.speed_mbps is None


def test_unknown_link_speed(
    fake_sysfs: Path,
) -> None:
    (fake_sysfs / "eth0" / "speed").write_text("-1", encoding="utf-8")

    result = collect_interface_info("eth0", fake_sysfs)

    assert result.speed_mbps is None


def test_loopback_detection(
    fake_sysfs: Path,
) -> None:
    (fake_sysfs / "eth0" / "type").write_text("772", encoding="utf-8")

    result = collect_interface_info("eth0", fake_sysfs)

    assert result.is_loopback is True


@pytest.mark.parametrize(
    "interface",
    ["", ".", "..", "../eth0", "/eth0", "eth0\x00"],
)
def test_invalid_interface_name(
    interface: str,
) -> None:
    with pytest.raises(ValueError):
        collect_interface_info(interface)


def test_invalid_mtu(fake_sysfs: Path) -> None:
    (fake_sysfs / "eth0" / "mtu").write_text("0", encoding="utf-8")

    with pytest.raises(ValueError):
        collect_interface_info("eth0", fake_sysfs)
