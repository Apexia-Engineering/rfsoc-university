# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb tests of spectrum_core against the golden model, bit for bit.

any_*    run at N = 64 and N = 256
small_*  run at N = 64 only
full_*   run at N = 4096
"""
from __future__ import annotations

import os

import cocotb
import numpy as np
from cocotb.triggers import FallingEdge, with_timeout

import regs
import spectrum_model as model
from tb_lib import Bench

N = int(os.environ["CAP_N"])
BUSY, DONE, OVER, GAP = regs.STATUS_BUSY, regs.STATUS_DONE, regs.STATUS_OVERFLOW, regs.STATUS_GAP
RAILS = 0x7FFC                              # samples below this never count as clipped


def noise(count: int, seed: int, top: int = RAILS - 1) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    return rng.integers(-top, top + 1, count), rng.integers(-top, top + 1, count)


def same(got: np.ndarray, want: np.ndarray, what: str) -> None:
    bad = np.flatnonzero(got != want)
    assert len(bad) == 0, (f"{what}: {len(bad)} of {len(want)} bins differ from the model, first is bin "
                           f"{bad[0]}: 0x{int(got[bad[0]]):016X}, expected 0x{int(want[bad[0]]):016X}")


async def run_and_compare(tb: Bench, i, q, k: int, what: str, status: int = DONE,
                          gaps: dict[int, int] | None = None) -> np.ndarray:
    """One run on exactly these samples, then every result register against the model."""
    want = model.measure(i, q, k, N)
    await tb.start_run(k)
    tb.send(i, q, gaps)
    got_status = await tb.wait_done()
    assert got_status == status, f"{what}: STATUS is {got_status:04b}, expected {status:04b}"
    got = await tb.power()
    same(got, want, what)
    assert await tb.read(regs.FRAMES) == 1 << k
    assert await tb.read(regs.PEAK_BIN) == model.peak_bin(want)
    return got


# ------------------------------------------------------------------------ registers
@cocotb.test()
async def small_registers(dut):
    """ID, reset values, AVG_LOG2 and its limit, byte strobes, unused addresses."""
    tb = Bench(dut, N)
    await tb.start()
    assert await tb.read(regs.ID) == 0x53504543
    for addr in (regs.CTRL, regs.AVG_LOG2, regs.STATUS, regs.FRAMES, regs.PEAK_BIN):
        assert await tb.read(addr) == 0, f"0x{addr:02X} should read 0 after reset"
    for k in range(17):
        await tb.write(regs.AVG_LOG2, k)
        assert await tb.read(regs.AVG_LOG2) == k
    for too_big in (17, 32, 0x100, 0xFFFFFFFF):
        await tb.write(regs.AVG_LOG2, 3)
        await tb.write(regs.AVG_LOG2, too_big)
        assert await tb.read(regs.AVG_LOG2) == 16, f"{too_big} should be stored as 16"
    await tb.write(regs.AVG_LOG2, 5)
    await tb.write(regs.AVG_LOG2, 9, strb=0b1110)
    assert await tb.read(regs.AVG_LOG2) == 5, "byte 0 was not strobed, so nothing should change"
    await tb.write(regs.AVG_LOG2, 0xFFFFFF07, strb=0b0001)
    assert await tb.read(regs.AVG_LOG2) == 7, "only byte 0 was strobed"
    for addr in (0x18, 0x1C, 0xFFC, 0x1000 + 8 * N, 0xFFFC):
        assert await tb.write(addr, 0xFFFFFFFF) == 0
        assert await tb.read(addr) == 0, f"0x{addr:04X} is not a register"
    await tb.write(regs.ID, 0)
    assert await tb.read(regs.ID) == 0x53504543
    assert await tb.read(regs.STATUS) == 0
    assert await tb.read(regs.POWER) == 0, "no run has finished, so the power window reads 0"


@cocotb.test()
async def small_bus_handshakes(dut):
    """Address first, data first, and a master that is slow to take the answer."""
    tb = Bench(dut, N)
    await tb.start()
    for k, order in enumerate(("together", "addr_first", "data_first"), start=1):
        await tb.write(regs.AVG_LOG2, k, order=order, bready_after=5)
        assert await tb.read(regs.AVG_LOG2, rready_after=5) == k, order
        assert await tb.read(regs.ID) == 0x53504543


@cocotb.test()
async def small_bus_random_traffic(dut):
    """The five AXI4-Lite channels each at their own pace: writes queue up behind a slow BREADY, and
    reads run at the same time. No answer comes early, none is lost, and a valid never falls unanswered."""
    tb = Bench(dut, N)
    await tb.start()
    rng = np.random.default_rng(8)
    pace = {c: np.random.default_rng(s) for s, c in enumerate("aw w b ar r".split())}
    values = [int(v) for v in rng.integers(0, 17, 80)]
    taken = {"aw": 0, "w": 0, "b": 0, "ar": 0, "r": 0}
    asked: list[tuple[int, int]] = []               # address, and how many writes were answered by then

    async def source(name: str, items, drive) -> None:
        valid, ready = getattr(dut, f"s_axi_{name}valid"), getattr(dut, f"s_axi_{name}ready")
        for item in items:
            await tb.clocks(int(pace[name].integers(0, 4)))
            drive(item)
            valid.value = 1
            while True:
                go = int(ready.value)
                await FallingEdge(dut.aclk)
                if go:
                    break
            taken[name] += 1
            valid.value = 0

    async def sink(name: str, count: int, payload, check) -> None:
        valid, ready = getattr(dut, f"s_axi_{name}valid"), getattr(dut, f"s_axi_{name}ready")
        waiting = None
        while taken[name] < count:
            go = bool(pace[name].integers(0, 3) == 0)
            ready.value = int(go)
            if int(valid.value):
                now = payload()
                assert waiting in (None, now), f"{name.upper()} changed while it waited"
                waiting = now
                if go:
                    check(now)
                    taken[name] += 1
                    waiting = None
            else:
                assert waiting is None, f"{name.upper()}VALID fell before {name.upper()}READY"
            await FallingEdge(dut.aclk)
        ready.value = 0

    def write_data(v):
        dut.s_axi_wdata.value, dut.s_axi_wstrb.value = v, 0xF

    def read_address(a):
        dut.s_axi_araddr.value = a
        asked.append((a, taken["b"]))

    def answered(resp):
        assert resp == 0 and min(taken["aw"], taken["w"]) > taken["b"], "a write was answered before it was complete"

    def data(got):
        addr, before = asked[taken["r"]]
        if addr == regs.ID:
            assert got == regs.ID_VALUE
        else:                                       # any value written since, or the last one before
            assert got in ([0, *values])[before:taken["b"] + 3], f"AVG_LOG2 reads {got} after {before} writes"

    dut.s_axi_awaddr.value = regs.AVG_LOG2
    reads = [regs.ID if v else regs.AVG_LOG2 for v in rng.integers(0, 2, 80)]
    jobs = [cocotb.start_soon(j) for j in (
        source("aw", values, lambda v: None), source("w", values, write_data),
        sink("b", len(values), lambda: int(dut.s_axi_bresp.value), answered),
        source("ar", reads, read_address), sink("r", len(reads), lambda: int(dut.s_axi_rdata.value), data))]
    for j in jobs:
        await with_timeout(j, 200, "us")
    assert await tb.read(regs.AVG_LOG2) == values[-1]
    assert int(dut.s_axi_bvalid.value) == 0 and int(dut.s_axi_rvalid.value) == 0, "an answer nobody asked for"


# ------------------------------------------------------------------ against the model
@cocotb.test()
async def any_one_frame(dut):
    """Full-range noise, one frame."""
    tb = Bench(dut, N)
    await tb.start()
    await run_and_compare(tb, *noise(N, 1), 0, "one frame")
    assert int(dut.irq.value) == 1


@cocotb.test()
async def any_back_to_back_frames(dut):
    """Eight frames with a sample on every clock: no gap flagged, every bit right."""
    tb = Bench(dut, N)
    await tb.start()
    await run_and_compare(tb, *noise(8 * N, 2), 3, "eight frames")


@cocotb.test()
async def any_tones_above_and_below_the_nco(dut):
    """A tone lands on its own bin, on the right side of the NCO, at the right level."""
    tb = Bench(dut, N)
    await tb.start()
    for k_bin in (5, N - 7):
        i, q = model.simulate([(float(model.bin_to_mhz(k_bin, N)), 0.5)], 2 * N, noise_dbfs=-69.0)
        got = await run_and_compare(tb, i, q, 1, f"tone in bin {k_bin}")
        assert model.peak_bin(got) == k_bin
        assert abs(model.to_dbfs(got)[k_bin] - -6.02) < 0.1


@cocotb.test()
async def small_extremes(dut):
    """The largest inputs there are. They light the overflow bit, and nothing wraps."""
    tb = Bench(dut, N)
    await tb.start()
    n = np.arange(2 * N)
    lo, hi = -32768, 32767
    turn = np.exp(2j * np.pi * 9.37 * n / N)
    cases = {
        "most negative": (np.full(2 * N, lo), np.full(2 * N, lo)),
        "most positive": (np.full(2 * N, hi), np.full(2 * N, hi)),
        "alternating": (np.where(n % 2, hi, lo), np.where(n % 2, lo, hi)),
        "square wave": (np.where(turn.real >= 0, hi, lo), np.where(turn.imag >= 0, hi, lo)),
        "random rails": tuple(np.where(v > 0, hi, lo) for v in noise(2 * N, 3)),
    }
    for what, (i, q) in cases.items():
        await run_and_compare(tb, i, q, 1, what, DONE | OVER)
    await tb.write(regs.CTRL, regs.CTRL_RESET)
    await run_and_compare(tb, np.zeros(N, int), np.zeros(N, int), 0, "all zero")
    await run_and_compare(tb, np.full(N, -1), np.zeros(N, int), 0, "one LSB")


@cocotb.test()
async def small_every_average_setting_up_to_7(dut):
    tb = Bench(dut, N)
    await tb.start()
    for k in range(8):
        await run_and_compare(tb, *noise(N << k, 10 + k, top=3000), k, f"k = {k}")


@cocotb.test()
async def small_run_starts_in_a_moving_stream(dut):
    """The ADC never stops, so a run begins at whatever sample comes next. Find which one it was."""
    tb = Bench(dut, N)
    await tb.start()
    lead = 60
    i, q = noise(lead + 200 + 2 * N, 20)
    await tb.write(regs.AVG_LOG2, 1)
    tb.send(i, q)
    await tb.clocks(lead)
    await tb.write(regs.CTRL, regs.CTRL_START)
    assert await tb.wait_done() == DONE
    got = await tb.power()
    hits = [s for s in range(lead - 5, lead + 20) if np.array_equal(got, model.measure(i[s:], q[s:], 1, N))]
    assert len(hits) == 1, "the result matches no run of consecutive samples near the start"


# -------------------------------------------------------------------- gaps and overflow
@cocotb.test()
async def any_gap_is_flagged_and_sticks(dut):
    """One empty clock inside a run sets bit 3, which stays until a soft reset."""
    tb = Bench(dut, N)
    await tb.start()
    i, q = noise(2 * N, 30)
    for where in (1, N // 2, N, 2 * N - 1):
        await run_and_compare(tb, i, q, 1, f"gap before sample {where}", DONE | GAP, gaps={where: 1})
        await run_and_compare(tb, i, q, 1, "the next run", DONE | GAP)
        await tb.write(regs.CTRL, regs.CTRL_RESET)
        assert await tb.read(regs.STATUS) == 0, "a soft reset clears the flag"
    await run_and_compare(tb, i, q, 1, "waiting for the first sample is not a gap", gaps={0: 50})


@cocotb.test()
async def small_stretched_input(dut):
    """Samples on every third clock: flagged, and still the same spectrum."""
    tb = Bench(dut, N)
    await tb.start()
    i, q = noise(4 * N, 31)
    await run_and_compare(tb, i, q, 2, "one sample in three clocks", DONE | GAP,
                          gaps={k: 2 for k in range(1, 4 * N)})


@cocotb.test()
async def small_overflow(dut):
    """Bit 2: a sample at either end of the range, or overflow_in, and only during a run."""
    tb = Bench(dut, N)
    await tb.start()
    zeros = np.zeros(N, int)
    for value, flagged in ((0x7FFF, True), (0x7FFC, True), (0x7FFB, False),
                           (-0x8000, True), (-0x7FFD, True), (-0x7FFC, False)):
        for channel in (0, 1):
            iq = [zeros.copy(), zeros.copy()]
            iq[channel][N // 3] = value
            await run_and_compare(tb, *iq, 0, f"{value} in {'IQ'[channel]}", DONE | (OVER if flagged else 0))
            await tb.write(regs.CTRL, regs.CTRL_RESET)
    # The pin from a FIFO upstream: ignored between runs, caught during one
    dut.overflow_in.value = 1
    await tb.clocks(2)
    dut.overflow_in.value = 0
    await tb.clocks(4)
    assert await tb.read(regs.STATUS) == 0
    await tb.start_run(0)
    tb.send(zeros, zeros)
    await tb.clocks(N // 2)
    dut.overflow_in.value = 1
    await tb.clocks(1)
    dut.overflow_in.value = 0
    assert await tb.wait_done() == DONE | OVER


# ------------------------------------------------------------------------------ control
@cocotb.test()
async def small_runs_back_to_back(dut):
    """Start again the moment done appears: nothing of one run leaks into the next."""
    tb = Bench(dut, N)
    await tb.start()
    await tb.write(regs.AVG_LOG2, 0)
    tb.idle = 0x12345678                     # the stream keeps running between the runs
    for seed in range(4):
        await tb.write(regs.CTRL, regs.CTRL_START)
        await tb.until(dut.irq, 4 * N + 1000)
    assert await tb.read(regs.STATUS) == DONE
    tb.idle = None
    await tb.clocks(2)
    i, q = noise(N, 40)
    await run_and_compare(tb, i, q, 0, "after four runs in a row")
    await run_and_compare(tb, *noise(4 * N, 41), 2, "more averages than before")
    await run_and_compare(tb, *noise(N, 42), 0, "and fewer")


@cocotb.test()
async def any_run_length_in_clocks(dut):
    """From the first sample to done: N * 2^k samples, N - 1 more to push the last frame out, and the
    registers in between. The README works its run times out from this."""
    tb = Bench(dut, N)
    await tb.start()
    stages = N.bit_length() - 1
    # input 2, window 6, FFT 8 per multiplying stage and 3 for each of the last two, power 5, average
    # and peak 6, done 1
    registers = 2 + 6 + 8 * (stages - 2) + 2 * 3 + 5 + 6 + 1
    for k in (0, 2):
        await tb.start_run(k)
        tb.send(*noise(N << k, 55))
        await tb.until(dut.s_axis_tvalid, 10)
        # A write shows one clock later, so by now the first sample is already in.
        clocks = 1 + await tb.until(dut.irq, (N << k) + 2 * N + 1000)
        want = (N << k) + N - 1 + registers - 1
        assert clocks == want, f"{clocks} clocks, expected {want}"


@cocotb.test()
async def small_busy_rules(dut):
    """While busy: start is ignored, AVG_LOG2 waits for the next run, power reads 0, FRAMES counts."""
    tb = Bench(dut, N)
    await tb.start()
    i, q = noise(8 * N, 50)
    await tb.start_run(3)
    tb.send(i, q)
    await tb.write(regs.AVG_LOG2, 0)
    for _ in range(2):                       # while the FFT fills, and again while the averager works
        await tb.clocks(N // 2)
        await tb.write(regs.CTRL, regs.CTRL_START)
        assert await tb.read(regs.STATUS) == BUSY
        assert await tb.read(regs.POWER) == 0
        await tb.clocks(2 * N)
    seen = []
    for _ in range(10 * N):
        if int(dut.irq.value):
            break
        seen.append(await tb.read(regs.FRAMES))
    assert seen == sorted(seen) and set(range(5, 8)) <= set(seen), f"FRAMES went {sorted(set(seen))}"
    same(await tb.power(), model.measure(i, q, 3, N), "the run that was interfered with")
    assert await tb.read(regs.FRAMES) == 8
    assert await tb.read(regs.AVG_LOG2) == 0


@cocotb.test()
async def small_soft_reset_mid_run(dut):
    """A soft reset drops the run at any point, keeps AVG_LOG2, and the next run is clean."""
    tb = Bench(dut, N)
    await tb.start()
    await run_and_compare(tb, *noise(N, 60), 0, "a first run, so there is something to clear")
    for seed, when in enumerate((3, N - 1, N + 40, 2 * N + 60)):
        await tb.start_run(1)
        tb.send(*noise(2 * N, 61 + seed))
        await tb.clocks(when)
        await tb.write(regs.CTRL, regs.CTRL_RESET | regs.CTRL_START)
        for addr in (regs.STATUS, regs.FRAMES, regs.PEAK_BIN, regs.POWER):
            assert await tb.read(addr) == 0, f"0x{addr:04X} after a soft reset {when} clocks in"
        assert await tb.read(regs.AVG_LOG2) == 1
        while tb.samples:
            await tb.clocks(1)
        await tb.clocks(3)
        await run_and_compare(tb, *noise(2 * N, 70 + seed), 1, f"the run after a reset {when} clocks in")


@cocotb.test()
async def small_waits_for_samples(dut):
    """With no samples the core stays busy and FRAMES stays 0, which is how you spot a dead stream."""
    tb = Bench(dut, N)
    await tb.start()
    await tb.start_run(0)
    await tb.clocks(3 * N)
    assert await tb.read(regs.STATUS) == BUSY
    assert await tb.read(regs.FRAMES) == 0
    i, q = noise(N, 80)
    tb.send(i, q)
    assert await tb.wait_done() == DONE
    same(await tb.power(), model.measure(i, q, 0, N), "once samples came")


# ----------------------------------------------------------------------------- full size
@cocotb.test()
async def full_noise_and_tone(dut):
    """N = 4096: one frame holding noise over half the range and a 1300 MHz tone."""
    tb = Bench(dut, N)
    await tb.start()
    i, q = model.simulate([(1300.0, 0.4)], N, noise_dbfs=-15.0, seed=90)
    i, q = (np.clip(v, -RAILS + 1, RAILS - 1) for v in (i, q))
    got = await run_and_compare(tb, i, q, 0, "4096 points")
    assert model.peak_bin(got) == model.mhz_to_bin(1300.0) == 949
