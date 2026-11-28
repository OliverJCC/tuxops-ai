from tuxops.agent.collectors.system import collect_system_info


def test_collect_real_linux_system_info() -> None:
    result = collect_system_info()

    assert result.hostname
    assert result.operating_system == "Linux"
    assert result.kernel_release
    assert result.architecture
