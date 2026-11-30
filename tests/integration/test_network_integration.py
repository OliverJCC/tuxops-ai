from tuxops.agent.collectors.network import (
    collect_interface_info,
    collect_network_rates,
    read_net_dev,
)


def test_read_real_network_interfaces() -> None:
    interfaces = read_net_dev()

    assert interfaces
    assert "lo" in interfaces

    for name, stats in interfaces.items():
        assert name == stats.interface
        assert stats.rx_bytes >= 0
        assert stats.tx_bytes >= 0
        assert stats.rx_packets >= 0
        assert stats.tx_packets >= 0


def test_collect_real_network_rates() -> None:
    rates = collect_network_rates("lo", interval=0.5)

    assert rates.interface == "lo"
    assert rates.elapsed_seconds > 0
    assert rates.rx_bytes_per_second >= 0
    assert rates.tx_bytes_per_second >= 0
    assert rates.rx_packets_per_second >= 0
    assert rates.tx_packets_per_second >= 0


def test_collect_real_loopback_info() -> None:
    result = collect_interface_info("lo")

    assert result.name == "lo"
    assert result.ifindex > 0
    assert result.mtu > 0
    assert result.is_loopback is True
