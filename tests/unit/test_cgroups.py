from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from tuxops.agent.collectors.cgroups import (
    CgroupCPUInfo,
    calculate_cgroup_cpu_rates,
    collect_cgroup_cpu,
    collect_cgroup_cpu_rates,
    collect_cgroup_info,
    collect_cgroup_memory,
    collect_cgroup_pids,
    optional_delta,
    parse_cgroup_path,
    parse_cpu_max,
    parse_key_values,
    parse_limit,
    parse_nonnegative_int,
    resolve_cgroup_path,
)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("0", 0),
        ("100", 100),
        ("1024\n", 1024),
    ],
)
def test_parse_nonnegative_int(
    content: str,
    expected: int,
) -> None:
    assert parse_nonnegative_int(content) == expected


@pytest.mark.parametrize("content", ["", "-1", "invalid"])
def test_invalid_nonnegative_int(content: str) -> None:
    with pytest.raises(ValueError):
        parse_nonnegative_int(content)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("max", None),
        ("max\n", None),
        ("1024", 1024),
        ("0", 0),
    ],
)
def test_parse_limit(
    content: str,
    expected: int | None,
) -> None:
    assert parse_limit(content) == expected


def test_parse_key_values() -> None:
    assert parse_key_values("usage_usec 100\nuser_usec 80\n") == {
        "usage_usec": 100,
        "user_usec": 80,
    }


@pytest.mark.parametrize(
    "content",
    [
        "usage_usec",
        "usage_usec invalid",
        "usage_usec -1",
        "usage_usec 10\nusage_usec 20",
        "usage_usec 10 extra",
    ],
)
def test_invalid_key_values(content: str) -> None:
    with pytest.raises(ValueError):
        parse_key_values(content)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("max 100000", (None, 100000)),
        ("50000 100000", (50000, 100000)),
        ("200000 100000", (200000, 100000)),
    ],
)
def test_parse_cpu_max(
    content: str,
    expected: tuple[int | None, int],
) -> None:
    assert parse_cpu_max(content) == expected


@pytest.mark.parametrize(
    "content",
    [
        "",
        "100000",
        "max 0",
        "0 100000",
        "-1 100000",
        "max -1",
        "max invalid",
    ],
)
def test_invalid_cpu_max(content: str) -> None:
    with pytest.raises(ValueError):
        parse_cpu_max(content)


def test_parse_cgroup_path() -> None:
    content = "0::/user.slice/session.scope\n"

    assert parse_cgroup_path(content) == ("/user.slice/session.scope")


def test_root_cgroup() -> None:
    assert parse_cgroup_path("0::/\n") == "/"


@pytest.mark.parametrize(
    "content",
    [
        "",
        "2:cpu:/test",
        "0::relative/path",
        "0::/first\n0::/second",
    ],
)
def test_invalid_cgroup_path(content: str) -> None:
    with pytest.raises(ValueError):
        parse_cgroup_path(content)


def test_resolve_cgroup_path(tmp_path: Path) -> None:
    assert (
        resolve_cgroup_path(
            "/user.slice/session.scope",
            tmp_path,
        )
        == tmp_path / "user.slice/session.scope"
    )


@pytest.mark.parametrize(
    "path",
    [
        "../etc",
        "/../../etc",
        "relative/path",
    ],
)
def test_invalid_resolved_path(
    tmp_path: Path,
    path: str,
) -> None:
    with pytest.raises(ValueError):
        resolve_cgroup_path(path, tmp_path)


def test_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()

    outside = tmp_path / "outside"
    outside.mkdir()

    (root / "escape").symlink_to(
        outside,
        target_is_directory=True,
    )

    with pytest.raises(ValueError):
        resolve_cgroup_path("/escape", root)


@pytest.fixture
def fake_cgroup(tmp_path: Path) -> Path:
    group = tmp_path / "test.scope"
    group.mkdir()

    files = {
        "cpu.max": "50000 100000",
        "cpu.stat": (
            "usage_usec 1000000\n"
            "user_usec 800000\n"
            "system_usec 200000\n"
            "nr_periods 10\n"
            "nr_throttled 2\n"
            "throttled_usec 50000\n"
        ),
        "memory.current": "536870912",
        "memory.max": "1073741824",
        "memory.high": "max",
        "memory.events": ("low 0\nhigh 5\nmax 2\noom 1\noom_kill 1\n"),
        "pids.current": "20",
        "pids.max": "100",
    }

    for name, content in files.items():
        (group / name).write_text(
            content,
            encoding="utf-8",
        )

    return group


def test_collect_cgroup_cpu(fake_cgroup: Path) -> None:
    result = collect_cgroup_cpu(fake_cgroup)

    assert result is not None
    assert result.quota_cpus == 0.5
    assert result.usage_usec == 1000000
    assert result.nr_throttled == 2


def test_unlimited_cpu(fake_cgroup: Path) -> None:
    (fake_cgroup / "cpu.max").write_text(
        "max 100000",
        encoding="utf-8",
    )

    result = collect_cgroup_cpu(fake_cgroup)

    assert result is not None
    assert result.quota_cpus is None


def test_optional_cpu_stats(fake_cgroup: Path) -> None:
    (fake_cgroup / "cpu.stat").write_text(
        "usage_usec 100\nuser_usec 80\nsystem_usec 20\n",
        encoding="utf-8",
    )

    result = collect_cgroup_cpu(fake_cgroup)

    assert result is not None
    assert result.nr_throttled is None


def test_collect_cgroup_memory(
    fake_cgroup: Path,
) -> None:
    result = collect_cgroup_memory(fake_cgroup)

    assert result is not None
    assert result.usage_percent == 50.0
    assert result.high_bytes is None
    assert result.oom_events == 1
    assert result.oom_kills == 1


def test_unlimited_memory(fake_cgroup: Path) -> None:
    (fake_cgroup / "memory.max").write_text(
        "max",
        encoding="utf-8",
    )

    result = collect_cgroup_memory(fake_cgroup)

    assert result is not None
    assert result.usage_percent is None


def test_collect_cgroup_pids(fake_cgroup: Path) -> None:
    result = collect_cgroup_pids(fake_cgroup)

    assert result is not None
    assert result.current == 20
    assert result.maximum == 100
    assert result.usage_percent == 20.0


def test_unlimited_pids(fake_cgroup: Path) -> None:
    (fake_cgroup / "pids.max").write_text(
        "max",
        encoding="utf-8",
    )

    result = collect_cgroup_pids(fake_cgroup)

    assert result is not None
    assert result.usage_percent is None


def test_unavailable_controllers(tmp_path: Path) -> None:
    assert collect_cgroup_cpu(tmp_path) is None
    assert collect_cgroup_memory(tmp_path) is None
    assert collect_cgroup_pids(tmp_path) is None


def test_collect_cgroup_info(fake_cgroup: Path) -> None:
    result = collect_cgroup_info(
        "/test.scope",
        cgroup_root=fake_cgroup.parent,
    )

    assert result.cpu is not None
    assert result.memory is not None
    assert result.pids is not None


def test_automatic_cgroup_discovery(
    fake_cgroup: Path,
    tmp_path: Path,
) -> None:
    proc_root = tmp_path / "proc"

    (proc_root / "self").mkdir(parents=True)

    (proc_root / "self/cgroup").write_text(
        "0::/test.scope\n",
        encoding="utf-8",
    )

    result = collect_cgroup_info(
        proc_root=proc_root,
        cgroup_root=fake_cgroup.parent,
    )

    assert result.path == "/test.scope"


def test_missing_cgroup(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        collect_cgroup_info(
            "/missing",
            cgroup_root=tmp_path,
        )


@pytest.fixture
def previous_cpu(fake_cgroup: Path) -> CgroupCPUInfo:
    result = collect_cgroup_cpu(fake_cgroup)

    assert result is not None

    return result


@pytest.fixture
def current_cpu(
    previous_cpu: CgroupCPUInfo,
) -> CgroupCPUInfo:
    return replace(
        previous_cpu,
        usage_usec=1500000,
        nr_periods=20,
        nr_throttled=10,
        throttled_usec=550000,
    )


def test_calculate_cpu_rates(
    previous_cpu: CgroupCPUInfo,
    current_cpu: CgroupCPUInfo,
) -> None:
    result = calculate_cgroup_cpu_rates(
        previous_cpu,
        current_cpu,
        1.0,
    )

    assert result.cpu_percent == 50.0
    assert result.quota_usage_percent == 100.0
    assert result.throttled_periods_percent == 80.0
    assert result.throttled_seconds_per_second == 0.5


def test_cpu_quota_changed(
    previous_cpu: CgroupCPUInfo,
    current_cpu: CgroupCPUInfo,
) -> None:
    current = replace(
        current_cpu,
        quota_usec=100000,
    )

    result = calculate_cgroup_cpu_rates(
        previous_cpu,
        current,
        1.0,
    )

    assert result.quota_usage_percent is None


def test_missing_throttling_counters(
    previous_cpu: CgroupCPUInfo,
    current_cpu: CgroupCPUInfo,
) -> None:
    current = replace(
        current_cpu,
        nr_periods=None,
        nr_throttled=None,
        throttled_usec=None,
    )

    result = calculate_cgroup_cpu_rates(
        previous_cpu,
        current,
        1.0,
    )

    assert result.throttled_periods_percent is None
    assert result.throttled_seconds_per_second is None


def test_cpu_counter_reset(
    previous_cpu: CgroupCPUInfo,
) -> None:
    current = replace(previous_cpu, usage_usec=0)

    with pytest.raises(ValueError):
        calculate_cgroup_cpu_rates(
            previous_cpu,
            current,
            1.0,
        )


@pytest.mark.parametrize(
    "elapsed",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_elapsed(
    previous_cpu: CgroupCPUInfo,
    elapsed: float,
) -> None:
    with pytest.raises(ValueError):
        calculate_cgroup_cpu_rates(
            previous_cpu,
            previous_cpu,
            elapsed,
        )


def test_optional_delta() -> None:
    assert optional_delta(10, 20) == 10
    assert optional_delta(None, 20) is None
    assert optional_delta(10, None) is None


def test_negative_optional_delta() -> None:
    with pytest.raises(ValueError):
        optional_delta(20, 10)


def test_mocked_sampling(
    fake_cgroup: Path,
    current_cpu: CgroupCPUInfo,
) -> None:
    previous = collect_cgroup_info(
        "/test.scope",
        cgroup_root=fake_cgroup.parent,
    )

    current = replace(previous, cpu=current_cpu)

    with (
        patch(
            "tuxops.agent.collectors.cgroups.collect_cgroup_info",
            side_effect=[previous, current],
        ),
        patch(
            "tuxops.agent.collectors.cgroups.time.monotonic",
            side_effect=[10.0, 11.0],
        ),
        patch("tuxops.agent.collectors.cgroups.time.sleep") as mock_sleep,
    ):
        result = collect_cgroup_cpu_rates(interval=1.0)

    mock_sleep.assert_called_once_with(1.0)

    assert result.cpu_percent == 50.0
