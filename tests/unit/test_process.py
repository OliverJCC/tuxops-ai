from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from tuxops.agent.collectors.process import (
    ProcessStats,
    calculate_process_usage,
    calculate_snapshot_usage,
    collect_process_io,
    collect_process_snapshot,
    collect_process_usage,
    count_process_file_descriptors,
    iter_process_ids,
    parse_process_stat,
    read_process,
    top_processes,
)


def make_stat(
    pid: int = 1420,
    name: str = "python worker",
) -> str:
    fields = [
        "S",  # state
        "1200",  # ppid
        "1420",  # pgrp
        "1200",  # session
        "0",  # tty_nr
        "-1",  # tpgid
        "0",  # flags
        "100",  # minflt
        "0",  # cminflt
        "5",  # majflt
        "0",  # cmajflt
        "200",  # utime
        "100",  # stime
        "0",  # cutime
        "0",  # cstime
        "20",  # priority
        "0",  # nice
        "4",  # num_threads
        "0",  # itrealvalue
        "10000",  # starttime
        "10485760",  # vsize
        "1024",  # rss
    ]

    return f"{pid} ({name}) " + " ".join(fields)


@pytest.fixture
def previous_stats() -> ProcessStats:
    return parse_process_stat(
        make_stat(),
        page_size=4096,
    )


@pytest.fixture
def current_stats(
    previous_stats: ProcessStats,
) -> ProcessStats:
    return replace(
        previous_stats,
        user_ticks=350,
        system_ticks=150,
        minor_faults=300,
        major_faults=9,
    )


def test_parse_process_stat(
    previous_stats: ProcessStats,
) -> None:
    assert previous_stats.pid == 1420
    assert previous_stats.ppid == 1200
    assert previous_stats.name == "python worker"
    assert previous_stats.state == "S"
    assert previous_stats.threads == 4
    assert previous_stats.total_cpu_ticks == 300
    assert previous_stats.identity == (1420, 10000)
    assert previous_stats.virtual_memory_bytes == 10485760
    assert previous_stats.resident_memory_bytes == 4194304


@pytest.mark.parametrize(
    "name",
    [
        "python",
        "python worker",
        "python (worker)",
        "worker) main",
        "worker (main",
    ],
)
def test_process_names(name: str) -> None:
    result = parse_process_stat(
        make_stat(name=name),
        4096,
    )

    assert result.name == name


@pytest.mark.parametrize(
    "content",
    [
        "",
        "1420 python S 1200",
        "1420 (python) S 1200",
        make_stat(pid=-1),
        make_stat().replace(" S ", " SS ", 1),
    ],
)
def test_invalid_process_stat(content: str) -> None:
    with pytest.raises(ValueError):
        parse_process_stat(content, 4096)


def test_invalid_page_size() -> None:
    with pytest.raises(ValueError):
        parse_process_stat(make_stat(), 0)


def test_process_cpu_usage(
    previous_stats: ProcessStats,
    current_stats: ProcessStats,
) -> None:
    result = calculate_process_usage(
        previous_stats,
        current_stats,
        elapsed=2.0,
        clock_ticks=100,
    )

    assert result.cpu_percent == pytest.approx(100.0)
    assert result.minor_faults_per_second == 100.0
    assert result.major_faults_per_second == 2.0


def test_multicore_cpu_usage(
    previous_stats: ProcessStats,
) -> None:
    current = replace(
        previous_stats,
        user_ticks=500,
    )

    result = calculate_process_usage(
        previous_stats,
        current,
        1.0,
        100,
    )

    assert result.cpu_percent == 300.0


def test_idle_process(
    previous_stats: ProcessStats,
) -> None:
    result = calculate_process_usage(
        previous_stats,
        previous_stats,
        1.0,
        100,
    )

    assert result.cpu_percent == 0.0


def test_pid_reuse(
    previous_stats: ProcessStats,
) -> None:
    current = replace(
        previous_stats,
        start_time_ticks=20000,
    )

    with pytest.raises(ValueError, match="identity changed"):
        calculate_process_usage(
            previous_stats,
            current,
            1.0,
            100,
        )


def test_counter_reset(
    previous_stats: ProcessStats,
) -> None:
    current = replace(previous_stats, user_ticks=0)

    with pytest.raises(ValueError, match="counters decreased"):
        calculate_process_usage(
            previous_stats,
            current,
            1.0,
            100,
        )


@pytest.mark.parametrize(
    "elapsed",
    [0.0, -1.0, float("nan"), float("inf")],
)
def test_invalid_elapsed(
    previous_stats: ProcessStats,
    elapsed: float,
) -> None:
    with pytest.raises(ValueError):
        calculate_process_usage(
            previous_stats,
            previous_stats,
            elapsed,
            100,
        )


def test_invalid_clock_ticks(
    previous_stats: ProcessStats,
) -> None:
    with pytest.raises(ValueError):
        calculate_process_usage(
            previous_stats,
            previous_stats,
            1.0,
            0,
        )


def test_iter_process_ids(tmp_path: Path) -> None:
    for name in ("1", "1420", "meminfo", "sys"):
        (tmp_path / name).mkdir()

    assert set(iter_process_ids(tmp_path)) == {1, 1420}


@pytest.fixture
def fake_proc(tmp_path: Path) -> Path:
    process = tmp_path / "1420"
    process.mkdir()

    (process / "stat").write_text(
        make_stat(),
        encoding="utf-8",
    )

    (process / "io").write_text(
        "read_bytes: 4096\nwrite_bytes: 8192\nsyscr: 10\nsyscw: 20\n",
        encoding="utf-8",
    )

    fd = process / "fd"
    fd.mkdir()

    for number in range(4):
        (fd / str(number)).touch()

    return tmp_path


def test_read_process(fake_proc: Path) -> None:
    result = read_process(
        1420,
        fake_proc,
        page_size=4096,
    )

    assert result.pid == 1420
    assert result.name == "python worker"


def test_missing_process(fake_proc: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_process(9999, fake_proc)


def test_collect_process_snapshot(
    fake_proc: Path,
) -> None:
    result = collect_process_snapshot(fake_proc)

    assert set(result) == {1420}


def test_disappearing_process(fake_proc: Path) -> None:
    (fake_proc / "9999").mkdir()

    result = collect_process_snapshot(fake_proc)

    assert set(result) == {1420}


def test_process_permission_error(
    fake_proc: Path,
) -> None:
    with patch(
        "tuxops.agent.collectors.process.read_process",
        side_effect=PermissionError,
    ):
        result = collect_process_snapshot(fake_proc)

    assert result == {}


def test_snapshot_comparison(
    previous_stats: ProcessStats,
    current_stats: ProcessStats,
) -> None:
    exited = replace(previous_stats, pid=2000)
    created = replace(current_stats, pid=3000)

    previous = {
        1420: previous_stats,
        2000: exited,
    }

    current = {
        1420: current_stats,
        3000: created,
    }

    result = calculate_snapshot_usage(
        previous,
        current,
        2.0,
        100,
    )

    assert len(result) == 1
    assert result[0].process.pid == 1420


def test_snapshot_pid_reuse(
    previous_stats: ProcessStats,
) -> None:
    current = replace(
        previous_stats,
        start_time_ticks=20000,
    )

    result = calculate_snapshot_usage(
        {1420: previous_stats},
        {1420: current},
        1.0,
        100,
    )

    assert result == ()


def test_top_processes(
    previous_stats: ProcessStats,
    current_stats: ProcessStats,
) -> None:
    active = calculate_process_usage(
        previous_stats,
        current_stats,
        1.0,
        100,
    )

    idle = calculate_process_usage(
        previous_stats,
        previous_stats,
        1.0,
        100,
    )

    result = top_processes((idle, active), "cpu", 1)

    assert result == (active,)


def test_memory_ranking(
    previous_stats: ProcessStats,
) -> None:
    low = calculate_process_usage(
        previous_stats,
        previous_stats,
        1.0,
        100,
    )

    high = replace(
        low,
        process=replace(
            low.process,
            pid=2000,
            resident_memory_bytes=100000000,
        ),
    )

    result = top_processes((low, high), "memory", 1)

    assert result == (high,)


def test_invalid_top_limit() -> None:
    with pytest.raises(ValueError):
        top_processes((), limit=0)


def test_collect_process_io(fake_proc: Path) -> None:
    result = collect_process_io(1420, fake_proc)

    assert result.read_bytes == 4096
    assert result.write_bytes == 8192
    assert result.read_syscalls == 10
    assert result.write_syscalls == 20


def test_count_file_descriptors(
    fake_proc: Path,
) -> None:
    assert (
        count_process_file_descriptors(
            1420,
            fake_proc,
        )
        == 4
    )


def test_mocked_process_sampling(
    previous_stats: ProcessStats,
    current_stats: ProcessStats,
) -> None:
    with (
        patch(
            "tuxops.agent.collectors.process.collect_process_snapshot",
            side_effect=[
                {1420: previous_stats},
                {1420: current_stats},
            ],
        ),
        patch(
            "tuxops.agent.collectors.process.os.sysconf",
            return_value=100,
        ),
        patch(
            "tuxops.agent.collectors.process.time.monotonic",
            side_effect=[10.0, 12.0],
        ),
        patch("tuxops.agent.collectors.process.time.sleep") as mock_sleep,
    ):
        result = collect_process_usage(2.0)

    mock_sleep.assert_called_once_with(2.0)

    assert len(result) == 1
    assert result[0].cpu_percent == pytest.approx(100.0)
