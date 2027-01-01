# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 8: adder_tree at several sizes against NumPy, and the check that refuses a bad size."""
from __future__ import annotations

import random
import subprocess
from pathlib import Path

import cocotb
import numpy as np
import pytest

import f1lab
from f1lab import sint, start, tick, uint

LAB = Path(__file__).resolve().parent.parent


def pack(values: np.ndarray, w: int) -> int:
    """x[0] in the lowest W bits, each value in two's complement."""
    return sum((int(v) & ((1 << w) - 1)) << (w * i) for i, v in enumerate(values))


@cocotb.test()
async def sums_match_numpy(dut):
    """A new set of inputs every clock, with gaps. Every sum is exact and log2(N) clocks late."""
    n, w = int(dut.N.value), int(dut.W.value)
    latency = n.bit_length() - 1
    lo, hi = -(1 << (w - 1)), (1 << (w - 1)) - 1
    rng = np.random.default_rng(8)
    await start(dut, in_valid=0, x=0)

    sets = [np.full(n, lo), np.full(n, hi), np.zeros(n, int), np.arange(n) - n // 2]
    sets += [rng.integers(lo, hi + 1, n) for _ in range(200)]
    pending: list[tuple[int, int] | None] = []  # what should come out, oldest first
    seen = 0
    for k in range(len(sets) + 80):
        send = bool(sets) and rng.random() < 0.8
        values = sets.pop(0) if send else rng.integers(lo, hi + 1, n)  # junk while in_valid is low
        await tick(dut, in_valid=int(send), x=pack(values, w))
        pending.append((k, int(values.sum())) if send else None)
        want = pending.pop(0) if len(pending) == latency else None
        got_valid = uint(dut.out_valid)
        assert got_valid == (want is not None), (
            f"N={n}, clock {k}: out_valid is {got_valid}; a set sent at clock s should come out {latency} clock(s) later"
        )
        if want:
            seen += 1
            assert sint(dut.sum) == want[1], f"N={n}: the set sent at clock {want[0]} sums to {want[1]}, got {sint(dut.sum)}"
    assert not sets and seen >= 190, f"only {seen} sums were checked"


@cocotb.test()
async def reset_clears_valid(dut):
    """No result may come out after a reset, whatever was inside."""
    n = int(dut.N.value)
    await start(dut, in_valid=0, x=0)
    for _ in range(4):
        await tick(dut, in_valid=1, x=random.Random(1).getrandbits(8))
    await tick(dut, rst=1, in_valid=1)
    assert uint(dut.out_valid) == 0
    for k in range(6):
        await tick(dut, rst=0, in_valid=0)
        assert uint(dut.out_valid) == 0, f"N={n}: out_valid rose {k + 1} clocks after the reset"


@pytest.mark.parametrize(("n", "w"), [(2, 12), (4, 12), (8, 12), (16, 9)])
def test_adder_tree(n: int, w: int) -> None:
    f1lab.run(LAB, ["adder_tree.sv"], "adder_tree", "test_adder_tree", parameters={"N": n, "W": w}, tag=f"n{n}")


@pytest.mark.parametrize("n", [1, 6])
def test_refuses_a_bad_size(n: int, tmp_path: Path) -> None:
    """The simulation must stop with a message, not run on with half a tree."""
    src = f1lab.source(LAB, "adder_tree.sv")
    out = tmp_path / "sim.vvp"
    made = subprocess.run(["iverilog", "-g2012", f"-Padder_tree.N={n}", "-s", "adder_tree", "-o", str(out), str(src)], capture_output=True, text=True)
    if made.returncode == 0:
        ran = subprocess.run(["vvp", "-n", str(out)], capture_output=True, text=True, timeout=20)
        assert ran.returncode != 0 and "power of two" in ran.stdout, f"N={n} ran without complaint:\n{ran.stdout}"
