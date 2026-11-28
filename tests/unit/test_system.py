from unittest.mock import patch

from tuxops.agent.collectors.system import SystemInfo, collect_system_info


def test_collect_system_info() -> None:
    with (
        patch("tuxops.agent.collectors.system.platform.node", return_value="test-server"),
        patch("tuxops.agent.collectors.system.platform.system", return_value="Linux"),
        patch("tuxops.agent.collectors.system.platform.release", return_value="6.8.0"),
        patch("tuxops.agent.collectors.system.platform.machine", return_value="x86_64"),
    ):
        result = collect_system_info()

    expected = SystemInfo(
        hostname="test-server",
        operating_system="Linux",
        kernel_release="6.8.0",
        architecture="x86_64",
    )

    assert result == expected
