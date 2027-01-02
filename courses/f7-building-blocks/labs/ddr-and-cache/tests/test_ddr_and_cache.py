# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 11: stale caches, and how much of a DDR bus is left after the DRAM's own rules."""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("F7_SRC", "work"))]

import ddr_model  # noqa: E402
import driver  # noqa: E402
from soc import Cpu, Ddr, Dma, wrong_runs  # noqa: E402

BUF, N = 0x4000, 4096


def system() -> tuple[Cpu, Dma]:
    ddr = Ddr(1 << 18)
    return Cpu(ddr), Dma(ddr)


def data(seed: int, n: int = N) -> bytes:
    return random.Random(seed).randbytes(n)


def other_work(cpu: Cpu) -> None:
    """Touch enough other memory to push everything out of the cache."""
    for at in range(0x10000, 0x10000 + 64 * 1024, 64):
        cpu.read(at, 1)


def explain(got: bytes, want: bytes) -> str:
    runs = wrong_runs(got, want)
    return f"{sum(n for _, n in runs)} of {len(want)} bytes are wrong, in runs of {sorted({n for _, n in runs})[:4]} bytes"


def test_send_what_the_cpu_wrote() -> None:
    cpu, dma = system()
    cpu.write(BUF, data(1))
    got = driver.send(cpu, dma, BUF, N)
    assert got == data(1), "the DMA sent old memory. " + explain(got, data(1))


def test_receive_twice_into_one_buffer() -> None:
    cpu, dma = system()
    for seed in (2, 3):
        driver.start_receive(cpu, BUF, N)
        dma.to_memory(BUF, data(seed))
        got = driver.finish_receive(cpu, BUF, N)
        assert got == data(seed), f"capture {seed - 1} shows an older one. " + explain(got, data(seed))


def test_a_buffer_the_cpu_has_cleared() -> None:
    """The CPU zeroes the buffer, the DMA fills it, and only then the zeroes leave the cache."""
    cpu, dma = system()
    cpu.write(BUF, bytes(N))
    driver.start_receive(cpu, BUF, N)
    dma.to_memory(BUF, data(4))
    other_work(cpu)
    got = driver.finish_receive(cpu, BUF, N)
    assert got == data(4), "dirty lines were written back on top of the new data. " + explain(got, data(4))


def test_stale_data_comes_in_whole_cache_lines() -> None:
    """With no care at all, every wrong run is a multiple of 64 bytes. That is the fingerprint."""
    cpu, dma = system()
    dma.to_memory(BUF, data(5))
    cpu.read(BUF, N)
    for line in range(0, 64, 3):
        cpu.invalidate(BUF + 64 * line, 64)  # stands for other work that pushed these lines out
    dma.to_memory(BUF, data(6))
    runs = wrong_runs(cpu.read(BUF, N), data(6))
    assert runs and all(at % 64 == 0 and n % 64 == 0 for at, n in runs)


def test_ddr_efficiency() -> None:
    """The model agrees with the shape of PG150's measured table: 94, 89, 90, 51 and 24 %."""
    e = dict(ddr_model.patterns(ddr_model.Ddr4(), n=12_000))
    assert 0.90 < e["read in order"] < 0.97
    assert 0.55 < e["read in order, one bank at a time"] < 0.67
    assert 0.80 < e["64 reads, 64 writes"] < 0.93
    assert 0.15 < e["random, 2 reads, 2 writes"] < 0.35
    assert max(e.values()) < 1 - 420 / 9360, "nothing can beat refresh"
