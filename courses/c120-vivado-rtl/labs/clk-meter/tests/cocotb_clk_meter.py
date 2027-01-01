# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""clk_meter with a short gate of 200 reference clocks and clocks of awkward periods."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

GATE, REF = 200, 10_000  # reference period in ps


def clock(signal, ps):
    return Clock(signal, ps, unit="ps", period_high=ps // 2).start()


async def readings(dut, n):
    """The next n counts, one per update."""
    await Timer(1, unit="ns")
    out, last = [], int(dut.updates.value)
    for _ in range(40 * n):
        await Timer(REF * GATE // 20, unit="ps")
        u = int(dut.updates.value)
        if u != last:
            assert u == (last + 1) % 256, "an update was missed"
            out.append(int(dut.edges.value))
            last = u
            if len(out) == n:
                return out
    raise AssertionError(f"only {len(out)} updates in the time for {2 * n}")


@cocotb.test()
async def counts_right(dut):
    """Averaged over many gates the count is exact. Any single one is right to within one edge."""
    meas = 3_334  # 299.94 MHz
    cocotb.start_soon(clock(dut.ref_clk, REF))
    cocotb.start_soon(clock(dut.meas_clk, meas))
    cocotb.start_soon(clock(dut.bus_clk, 9_990))
    got = (await readings(dut, 41))[1:]  # the first gate has an odd start
    true = GATE * REF / meas
    assert all(abs(g - true) <= 1 for g in got), f"expected {true:.2f}, got {sorted(set(got))}"
    mean = sum(got) / len(got)
    assert abs(mean - true) < 0.1, f"the average is {mean:.3f}, the truth {true:.3f}: an edge is lost in every gate"


@cocotb.test()
async def a_dead_clock_shows(dut):
    """No meas_clk: the count stands still and so does `updates`. The old number stays and looks fine."""
    cocotb.start_soon(clock(dut.ref_clk, REF))
    cocotb.start_soon(clock(dut.bus_clk, 9_990))
    task = cocotb.start_soon(clock(dut.meas_clk, 5_000))
    got = (await readings(dut, 4))[-1]
    assert abs(got - 400) <= 1
    task.cancel()
    await Timer(3 * REF * GATE, unit="ps")
    before = int(dut.updates.value)
    await Timer(5 * REF * GATE, unit="ps")
    assert int(dut.updates.value) == before and abs(int(dut.edges.value) - 400) <= 1
