from tuxops.agent.collectors.memory import collect_memory_info


def test_collect_real_memory_info() -> None:
    result = collect_memory_info()

    assert result.total_bytes > 0
    assert 0 <= result.free_bytes <= result.total_bytes
    assert 0 <= result.available_bytes <= result.total_bytes
    assert 0 <= result.used_bytes <= result.total_bytes
    assert 0.0 <= result.usage_percent <= 100.0


def test_collect_real_swap_info() -> None:
    result = collect_memory_info()

    assert result.swap_total_bytes >= 0
    assert 0 <= result.swap_free_bytes <= result.swap_total_bytes
    assert 0 <= result.swap_used_bytes <= result.swap_total_bytes
    assert 0.0 <= result.swap_usage_percent <= 100.0
