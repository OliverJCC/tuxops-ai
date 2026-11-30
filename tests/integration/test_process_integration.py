import os

from tuxops.agent.collectors.process import (
    collect_process_io,
    collect_process_snapshot,
    collect_process_usage,
    count_process_file_descriptors,
    read_process,
    top_processes,
)


def test_read_current_process() -> None:
    pid = os.getpid()

    result = read_process(pid)

    assert result.pid == pid
    assert result.threads > 0
    assert result.virtual_memory_bytes > 0
    assert result.resident_memory_bytes > 0
    assert result.total_cpu_ticks >= 0


def test_real_process_snapshot() -> None:
    processes = collect_process_snapshot()

    assert processes
    assert os.getpid() in processes


def test_real_process_usage() -> None:
    result = collect_process_usage(0.5)

    assert result

    for item in result:
        assert item.cpu_percent >= 0
        assert item.major_faults_per_second >= 0
        assert item.minor_faults_per_second >= 0


def test_real_process_io() -> None:
    result = collect_process_io(os.getpid())

    assert result.read_bytes >= 0
    assert result.write_bytes >= 0
    assert result.read_syscalls >= 0
    assert result.write_syscalls >= 0


def test_real_file_descriptors() -> None:
    result = count_process_file_descriptors(os.getpid())

    assert result > 0


def test_real_process_ranking() -> None:
    processes = collect_process_usage(0.1)

    result = top_processes(processes, "cpu", 5)

    assert len(result) <= 5

    values = [item.cpu_percent for item in result]

    assert values == sorted(values, reverse=True)
