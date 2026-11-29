from pathlib import Path

import pytest

from tuxops.agent.collectors.virtual_memory import (
    collect_memory_pressure,
    collect_vm_rates,
    read_vmstat,
)


def test_read_real_vmstat() -> None:
    result = read_vmstat()

    assert result.page_faults >= 0
    assert 0 <= result.major_page_faults <= result.page_faults
    assert result.minor_page_faults >= 0
    assert result.swap_in_pages >= 0
    assert result.swap_out_pages >= 0
    assert result.oom_kills >= 0


def test_collect_real_vm_rates() -> None:
    result = collect_vm_rates(0.5)

    assert result.elapsed_seconds > 0
    assert result.page_faults_per_second >= 0
    assert result.minor_faults_per_second >= 0
    assert result.major_faults_per_second >= 0


@pytest.mark.skipif(
    not Path("/proc/pressure/memory").is_file(),
    reason="Memory PSI is not available on this Linux kernel",
)
def test_collect_real_memory_pressure() -> None:
    result = collect_memory_pressure()

    assert 0 <= result.some.avg10 <= 100
    assert 0 <= result.full.avg10 <= 100
    assert result.some.total_microseconds >= 0
    assert result.full.total_microseconds >= 0
