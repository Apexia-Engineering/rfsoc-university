# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 capstone: verify axis_fir against a NumPy model, bit for bit (reference answer)."""
import random

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

from axis import AxisBus, AxisMonitor, AxisSink, AxisSource, Scoreboard, wait_beats

TAPS = np.array([-1024, -1536, 4608, 14336, 14336, 4608, -1536, -1024])


def model(x):
    """The filter in exact integers: convolve, round half up, clip."""
    y = np.convolve(np.asarray(x, dtype=np.int64), TAPS)[: len(x)]
    return np.clip((y + 16384) >> 15, -32768, 32767)


def with_last(x, rng=None):
    """Attach tlast: random packets, or one long one."""
    last = [int(rng is not None and rng.random() < 0.1) for _ in x]
    last[-1] = 1
    return [(int(v) & 0xFFFF, t) for v, t in zip(x, last)]


def start_clock(dut):
    """Once per test. A second clock on the same pin would fight with the first."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())


async def filter_it(dut, x, gap=0.0, stall=0.0, packets=None):
    """Reset, send x, check every output against the model. Returns the output monitor."""
    source, sink = AxisSource(AxisBus(dut, "s"), dut.clk, gap), AxisSink(AxisBus(dut, "m"), dut.clk, stall)
    dut.rst.value = 1
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0
    out = AxisMonitor(AxisBus(dut, "m"), dut.clk)
    beats = with_last(x, packets)
    sending = cocotb.start_soon(source.send(beats))
    await wait_beats(out, len(beats))
    await sending
    await ClockCycles(dut.clk, 5)
    want = [(int(y) & 0xFFFF, last) for y, (_, last) in zip(model(x), beats)]
    board = Scoreboard("m")
    board.compare(out.beats, want, lambda b: f"{b[0] - (b[0] >> 15 << 16)} last={b[1]}")
    dut._log.info("%d beats checked, %d clocks of backpressure", board.finish(), out.stalls)
    sink.task.cancel()
    out.task.cancel()
    return out


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def impulse(dut):
    """One sample of -32768 among zeros reads the taps out, one per beat, with the sign turned."""
    start_clock(dut)
    await filter_it(dut, [0, -32768] + [0] * 12)


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def worst_case(dut):
    """Full-scale samples whose signs match the taps: the largest and the smallest sum there can be."""
    start_clock(dut)
    top = np.where(TAPS[::-1] > 0, 32767, -32768)
    bottom = np.where(TAPS[::-1] > 0, -32768, 32767)
    assert model(top)[-1] == 32767 and model(bottom)[-1] == -32768, "this test does not reach the clip"
    await filter_it(dut, np.concatenate([top, np.zeros(8, int), bottom, np.zeros(8, int)]))


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def full_speed(dut):
    """One beat per clock. Two clocks from the first beat in to the first beat out."""
    start_clock(dut)
    out = await filter_it(dut, np.random.default_rng(1).integers(-32768, 32768, 300))
    assert out.clocks[-1] - out.clocks[0] == 299, f"300 beats took {out.clocks[-1] - out.clocks[0] + 1} clocks"


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def backpressure(dut):
    """2,000 random samples in random packets, with gaps and stalls. The model knows of neither."""
    start_clock(dut)
    rng = random.Random(cocotb.RANDOM_SEED)
    x = [rng.choice([-32768, 32767, rng.randint(-32768, 32767)]) for _ in range(2000)]
    out = await filter_it(dut, x, gap=0.3, stall=0.5, packets=rng)
    assert out.stalls > 200, f"only {out.stalls} clocks of backpressure"


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def reset_in_stream(dut):
    """Loud samples, then a reset, then a quiet stream that must not hear them."""
    start_clock(dut)
    await filter_it(dut, [30000] * 20)
    await filter_it(dut, [100] * 20)
