# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb checks on nco_bank: what one shared event guarantees, and how a running SYSREF breaks it."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

N_CH, ACC_W, PH_W = 4, 48, 18
FREQ = -int(0.2273 * 2**ACC_W)          # cycles per clock, an ordinary fraction
PERIOD = 40                             # clocks between SYSREF pulses


class Bank:
    """Drives the host port and a periodic SYSREF, one clock at a time."""

    def __init__(self, dut):
        self.dut, self.t = dut, 0

    async def start(self):
        d = self.dut
        cocotb.start_soon(Clock(d.clk, 10, unit="ns").start())
        for s in (d.ch, d.freq, d.phase, d.arm, d.arm_rst, d.sysref, d.gate):
            s.value = 0
        d.rst.value = 1
        for _ in range(3):
            await FallingEdge(d.clk)
        d.rst.value = 0

    async def step(self, n=1):
        for _ in range(n):
            self.dut.sysref.value = 1 if self.t % PERIOD == PERIOD - 1 else 0
            await FallingEdge(self.dut.clk)
            self.t += 1

    async def arm(self, ch, phase=0, freq=FREQ, rst=1):
        d = self.dut
        d.ch.value, d.freq.value, d.phase.value, d.arm_rst.value, d.arm.value = ch, freq, phase, rst, 1
        await self.step()
        d.arm.value = 0

    async def to_phase(self, t):
        """Run until the SYSREF counter stands at t."""
        while self.t % PERIOD != t:
            await self.step()

    def angles(self):
        v = int(self.dut.angles.value)
        return [(v >> (i * PH_W)) & ((1 << PH_W) - 1) for i in range(N_CH)]

    def relative(self):
        """Each channel's angle minus channel 0's, in steps, signed."""
        a = self.angles()
        half = 1 << (PH_W - 1)
        return [((x - a[0] + half) % (2 * half)) - half for x in a]


@cocotb.test()
async def nothing_changes_before_the_event(dut):
    b = Bank(dut)
    await b.start()
    await b.to_phase(0)
    for i in range(N_CH):
        await b.arm(i, phase=1000 * i)
    assert int(dut.armed.value) == (1 << N_CH) - 1
    while b.t % PERIOD != PERIOD - 1:
        assert b.angles() == [0] * N_CH, "a setting was applied before the event"
        await b.step()
    await b.step(3)
    assert int(dut.armed.value) == 0, "an event must disarm every channel that used it"
    assert b.angles() != [0] * N_CH


@cocotb.test()
async def gated_arming_starts_every_channel_together(dut):
    b = Bank(dut)
    await b.start()
    want = [0, 29855, -40000, 91022]
    dut.gate.value = 1
    for i in range(N_CH):                   # slowly: many SYSREF periods pass while arming
        await b.step(3 * PERIOD + 7 * i)
        await b.arm(i, phase=want[i])
    await b.step(5)
    dut.gate.value = 0
    await b.step(PERIOD + 5)
    for _ in range(50):
        assert b.relative() == want
        await b.step()


@cocotb.test()
async def arming_across_a_sysref_splits_the_group(dut):
    """Not a fault in the design: this is what an ungated SYSREF does. The size is predictable."""
    b = Bank(dut)
    await b.start()
    await b.to_phase(PERIOD - 6)
    for i in range(N_CH):                   # two channels before the edge, two after it
        await b.arm(i)
        await b.step(3)
    await b.step(2 * PERIOD)
    rel = b.relative()
    late = (-FREQ * PERIOD) >> (ACC_W - PH_W)          # those reset one period later lag by this much
    late = (late + (1 << 17)) % (1 << 18) - (1 << 17)
    assert abs(rel[1]) <= 1
    for r in rel[2:]:
        assert abs(r - late) <= 1, f"expected {late} steps, got {rel}"
    cocotb.log.info("split by %.3f deg", rel[2] * 360 / 2**PH_W)


@cocotb.test()
async def a_gated_reset_repairs_a_split_group(dut):
    b = Bank(dut)
    await b.start()
    for i in range(N_CH):                   # every channel on an event of its own
        await b.arm(i)
        await b.step(PERIOD + 3)
    assert len(set(b.relative())) == N_CH, "the group should be split here"
    dut.gate.value = 1
    for i in range(N_CH):
        await b.arm(i)
        await b.step(PERIOD)
    dut.gate.value = 0
    await b.step(PERIOD + 5)
    assert b.relative() == [0] * N_CH, "a reset must put a running accumulator back to zero"


@cocotb.test()
async def an_arm_in_the_event_cycle_waits(dut):
    b = Bank(dut)
    await b.start()
    await b.to_phase(PERIOD - 1)
    await b.arm(2, phase=12345, freq=0)     # this cycle also carries the SYSREF pulse
    await b.step(5)
    assert int(dut.armed.value) == 0b0100, "armed in the event's own cycle: must wait for the next"
    await b.step(PERIOD)
    assert int(dut.armed.value) == 0 and b.angles()[2] == 12345


@cocotb.test()
async def phase_can_change_without_a_reset(dut):
    b = Bank(dut)
    await b.start()
    dut.gate.value = 1
    for i in range(N_CH):
        await b.arm(i)
    dut.gate.value = 0
    await b.step(PERIOD + 5)
    await b.to_phase(3)
    await b.arm(1, phase=-29855, rst=0)     # the accumulator must keep running
    await b.step(PERIOD + 5)
    assert b.relative() == [0, -29855, 0, 0]
