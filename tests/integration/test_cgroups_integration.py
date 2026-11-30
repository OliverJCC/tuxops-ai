from pathlib import Path

import pytest

from tuxops.agent.collectors.cgroups import (
    collect_cgroup_cpu_rates,
    collect_cgroup_info,
    parse_cgroup_path,
)


@pytest.fixture
def cgroup_v2() -> None:
    if not Path("/sys/fs/cgroup/cgroup.controllers").exists():
        pytest.skip("Cgroup v2 is unavailable")


def test_real_cgroup_path(cgroup_v2: None) -> None:
    content = Path("/proc/self/cgroup").read_text(encoding="utf-8")

    assert parse_cgroup_path(content).startswith("/")


def test_collect_real_cgroup_info(
    cgroup_v2: None,
) -> None:
    result = collect_cgroup_info()

    assert result.path.startswith("/")

    if result.cpu is not None:
        assert result.cpu.usage_usec >= 0
        assert result.cpu.period_usec > 0

    if result.memory is not None:
        assert result.memory.current_bytes >= 0
        assert result.memory.oom_kills >= 0

    if result.pids is not None:
        assert result.pids.current >= 0


def test_real_cgroup_cpu_rates(
    cgroup_v2: None,
) -> None:
    info = collect_cgroup_info()

    if info.cpu is None:
        pytest.skip("CPU controller metrics unavailable")

    result = collect_cgroup_cpu_rates(interval=0.5)

    assert result.cpu_percent >= 0
    assert result.elapsed_seconds > 0

    if result.quota_usage_percent is not None:
        assert result.quota_usage_percent >= 0
