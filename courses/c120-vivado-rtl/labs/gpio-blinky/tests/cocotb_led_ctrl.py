# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""led_ctrl at a pretend 20 kHz clock, so that a millisecond is 20 clocks, and PWM_DIV = 2."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

MS, TURN = 20, 2 * 255  # clocks per millisecond, clocks per full turn of the brightness counter


async def start(dut, ctrl=0):
    dut.resetn.value = 0
    dut.ctrl.value, dut.sw.value, dut.pb.value = ctrl, 0, 0
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await ClockCycles(dut.clk, 3)
    await FallingEdge(dut.clk)
    dut.resetn.value = 1


async def duty(dut, clocks):
    """For each LED, in how many of the next clocks it was on."""
    on = [0] * 4
    for _ in range(clocks):
        await FallingEdge(dut.clk)
        v = int(dut.led.value)
        on = [n + (v >> i & 1) for i, n in enumerate(on)]
    return on


@cocotb.test()
async def brightness_is_exact(dut):
    """Brightness b keeps an LED on for exactly b of 255 parts of the time."""
    await start(dut)
    for b in (0, 1, 47, 128, 254, 255):
        dut.ctrl.value = b << 8 | 0b0101
        await ClockCycles(dut.clk, 4)
        on = await duty(dut, TURN)
        assert on == [2 * b, 0, 2 * b, 0], f"brightness {b}: on for {on} of {TURN} clocks, expected {2 * b} for LEDs 0 and 2"


@cocotb.test()
async def milliseconds_and_inputs(dut):
    await start(dut)
    dut.sw.value, dut.pb.value = 0b0011, 0b1000
    await ClockCycles(dut.clk, 7 * MS)
    await FallingEdge(dut.clk)
    s = int(dut.status.value)
    assert s & 0xFF == 0x83, f"switches and buttons read {s & 0xFF:02x}"
    assert s >> 8 == 7, f"{s >> 8} ms after 7 ms"


@cocotb.test()
async def the_heartbeat(dut):
    """Off for 500 ms, on for 500 ms. Looked at half a millisecond before and after each change, so
    that a divider that is one too short shows."""
    await start(dut, ctrl=1 << 16 | 255 << 8 | 0b0010)
    now = 0
    for half_ms, on in ((999, 0), (1001, 1), (1999, 1), (2001, 0)):
        await ClockCycles(dut.clk, (half_ms - now) * MS // 2)
        now = half_ms
        await FallingEdge(dut.clk)
        assert int(dut.led.value) == 0b0010 | on, f"led(0) should be {'on' if on else 'off'} after {half_ms / 2} ms"


@cocotb.test()
async def reset_is_active_low(dut):
    """Held in reset, the LEDs are off and time stands still, but the switches still read: their
    synchronizer has no reset. That pattern is how you recognize a reset that is never released."""
    await start(dut, ctrl=255 << 8 | 0xF)
    dut.sw.value = 0b0101
    await ClockCycles(dut.clk, 3 * MS)
    dut.resetn.value = 0
    await ClockCycles(dut.clk, 5 * MS)
    await FallingEdge(dut.clk)
    assert int(dut.led.value) == 0 and int(dut.status.value) == 0x00000005
