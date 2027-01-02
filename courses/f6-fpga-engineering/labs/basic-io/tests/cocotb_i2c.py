# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""i2c_master on a modelled bus: pull-up resistors, slow rising edges, a device with registers."""
from __future__ import annotations

import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

START, WRITE, READ, STOP = range(4)
RISE = int(os.environ.get("RISE", "3"))          # clocks a released wire needs to read as 1
STRETCH = int(os.environ.get("STRETCH", "0"))    # clocks the device holds SCL low after each byte


class Bus:
    """Two wires anyone can pull low, and one register device at address 0x50."""

    def __init__(self, dut):
        self.dut = dut
        self.dev_sda_low = self.dev_scl_low = False
        self.scl = self.sda = 1
        self.regs = {n: (n * 37 + 5) & 0xFF for n in range(256)}
        self.high_for = {"scl": RISE, "sda": RISE}
        self.errors: list[str] = []
        self.starts = self.stops = 0
        self.periods: list[int] = []
        self.now = self.last_rise = 0
        self.stuck_sda = False                                # a short, or a pull-up that is not fitted
        self.reset_device()
        cocotb.start_soon(self.run())

    def reset_device(self) -> None:
        self.state, self.count, self.shift, self.reading, self.pointer, self.have_pointer = "idle", 0, 0, False, 0, False

    def wire(self, name: str, low: bool) -> int:
        self.high_for[name] = 0 if low else self.high_for[name] + 1
        return int(self.high_for[name] >= RISE)

    async def run(self) -> None:
        d = self.dut
        stretch_left = 0
        while True:
            await FallingEdge(d.clk)
            self.now += 1
            if stretch_left:
                stretch_left -= 1
                self.dev_scl_low = stretch_left > 0
            scl = self.wire("scl", bool(int(d.scl_low.value)) or self.dev_scl_low)
            sda = self.wire("sda", bool(int(d.sda_low.value)) or self.dev_sda_low or self.stuck_sda)
            if self.scl and scl and sda != self.sda:          # SDA moves while SCL is high: START or STOP
                if sda == 0:
                    self.starts += 1
                    self.state, self.count, self.shift = "address", 0, 0
                else:
                    self.stops += 1
                    self.state = "idle"
                self.dev_sda_low = False
            elif scl and not self.scl:
                if self.last_rise:
                    self.periods.append(self.now - self.last_rise)
                self.last_rise = self.now
                self.rising(sda)
            elif self.scl and not scl:
                if self.falling() and STRETCH:
                    stretch_left, self.dev_scl_low = STRETCH, True
            self.scl, self.sda = scl, sda
            d.scl_in.value, d.sda_in.value = scl, sda

    def rising(self, sda: int) -> None:
        if self.state in ("address", "write"):
            if self.count < 8:
                self.shift = (self.shift << 1 | sda) & 0xFF
            self.count += 1
        elif self.state == "read":
            if self.count == 8 and sda:                       # the master said NACK: stop talking
                self.state = "done"
            self.count += 1

    def falling(self) -> bool:
        """After SCL falls the device may move SDA. True once per byte, where it may stretch."""
        if self.state in ("address", "write") and self.count == 8:
            if self.state == "address":
                if self.shift >> 1 != 0x50:
                    self.state = "idle"                       # not ours: let go, nobody acknowledges
                    return False
                self.reading = bool(self.shift & 1)
            elif not self.have_pointer:
                self.pointer, self.have_pointer = self.shift, True
            else:
                self.regs[self.pointer] = self.shift
                self.pointer = (self.pointer + 1) & 0xFF
            self.dev_sda_low = True                           # acknowledge
            return True
        if self.state in ("address", "write") and self.count == 9:
            self.dev_sda_low = False
            if self.state == "address":
                self.state = "read" if self.reading else "write"
                self.have_pointer = self.have_pointer and self.reading
            self.count, self.shift = 0, 0
            if self.state == "read":
                self.dev_sda_low = not self.regs[self.pointer] & 0x80
            return False
        if self.state == "read":
            if self.count == 9:
                self.pointer, self.count = (self.pointer + 1) & 0xFF, 0
            self.dev_sda_low = self.count < 8 and not (self.regs[self.pointer] >> (7 - self.count)) & 1
        elif self.state == "done":
            self.dev_sda_low = False
        return False


async def do(dut, cmd: int, din: int = 0, last: int = 0) -> tuple[int, int]:
    while not int(dut.ready.value):
        await FallingEdge(dut.clk)
    dut.cmd.value, dut.din.value, dut.last.value, dut.valid.value = cmd, din, last, 1
    await FallingEdge(dut.clk)
    dut.valid.value = 0
    for _ in range(40_000):
        await FallingEdge(dut.clk)
        if int(dut.ready.value):
            return int(dut.dout.value), int(dut.nack.value)
    raise AssertionError("the master never finished: is something holding SCL low?")


async def setup(dut) -> Bus:
    for s in ("valid", "cmd", "din", "last"):
        getattr(dut, s).value = 0
    dut.scl_in.value = dut.sda_in.value = 1
    dut.rst.value = 1
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    return Bus(dut)


@cocotb.test()
async def write_then_read_back(dut):
    """Write three registers, then read them with a repeated start, as real drivers do."""
    bus = await setup(dut)
    await do(dut, START)
    for byte in (0x50 << 1, 0x20, 0xA5, 0x3C, 0xFF):
        _, nack = await do(dut, WRITE, byte)
        assert not nack, f"no acknowledge for {byte:#04x}"
    await do(dut, STOP)
    assert [bus.regs[0x20 + k] for k in range(3)] == [0xA5, 0x3C, 0xFF]

    await do(dut, START)
    assert not (await do(dut, WRITE, 0x50 << 1))[1]
    assert not (await do(dut, WRITE, 0x20))[1]
    await do(dut, START)                                      # repeated start: no STOP in between
    assert not (await do(dut, WRITE, 0x50 << 1 | 1))[1]
    got = [(await do(dut, READ, last=int(k == 3)))[0] for k in range(4)]
    await do(dut, STOP)
    assert got == [0xA5, 0x3C, 0xFF, (0x23 * 37 + 5) & 0xFF], [hex(g) for g in got]
    assert (bus.starts, bus.stops) == (3, 2), f"{bus.starts} starts and {bus.stops} stops on the wires"
    usual = sorted(bus.periods)[len(bus.periods) // 2]
    print(f"rise {RISE} clocks, stretch {STRETCH}: SCL period {usual} clocks (40 asked for), {len(bus.periods)} clocks on the bus", flush=True)
    assert usual >= 40


@cocotb.test()
async def nobody_home(dut):
    """A wrong address is not acknowledged, and the bus is free again afterwards."""
    bus = await setup(dut)
    await do(dut, START)
    assert (await do(dut, WRITE, 0x51 << 1))[1] == 1, "nobody lives at 0x51, yet something acknowledged"
    await do(dut, STOP)
    for _ in range(20):
        await FallingEdge(dut.clk)
    assert (bus.scl, bus.sda) == (1, 1)


async def scan(dut) -> list[int]:
    """Ask every ordinary address whether anyone is there, as i2cdetect does."""
    found = []
    for address in range(0x08, 0x78):
        await do(dut, START)
        if not (await do(dut, WRITE, address << 1))[1]:
            found.append(address)
        await do(dut, STOP)
    return found


@cocotb.test()
async def scan_finds_one_device(dut):
    """A healthy bus answers at 0x50. With SDA held low, everybody seems to answer."""
    bus = await setup(dut)
    healthy = await scan(dut)
    bus.stuck_sda = True
    broken = await scan(dut)
    print(f"scan, healthy bus: {len(healthy)} answered: {' '.join(f'{a:#04x}' for a in healthy)}", flush=True)
    print(f"scan, SDA held low: {len(broken)} answered: {' '.join(f'{a:#04x}' for a in broken[:4])} ... {broken[-1]:#04x}", flush=True)
    assert healthy == [0x50] and len(broken) == 112
