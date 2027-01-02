# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb tests for the blinky, in VHDL on GHDL and in SystemVerilog on Icarus.

A real half second is 50 million clocks, far too long to simulate. The generic CLK_HZ shrinks
it: with CLK_HZ = 20, half a second is 10 clocks. The logic under test is the same.
"""
from __future__ import annotations

from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

LAB = Path(__file__).resolve().parent.parent
CLK_HZ = 20
HALF = CLK_HZ // 2


async def start(dut) -> None:
    dut.rst_n.value = 1
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await FallingEdge(dut.clk)


async def led(dut) -> int:
    """The LEDs in the middle of a clock cycle, when everything has settled."""
    await FallingEdge(dut.clk)
    return int(dut.led.value)


@cocotb.test()
async def blinks_at_one_hertz(dut):
    """led(0) changes every HALF clocks exactly, over six half seconds."""
    await start(dut)
    seen = [(await led(dut)) & 1 for _ in range(6 * HALF + 1)]
    edges = [i for i in range(1, len(seen)) if seen[i] != seen[i - 1]]
    assert len(edges) >= 5, f"led(0) changed {len(edges)} times"
    gaps = {b - a for a, b in zip(edges, edges[1:])}
    assert gaps == {HALF}, f"half periods of {sorted(gaps)} clocks, expected {HALF}"


@cocotb.test()
async def the_other_leds(dut):
    """led(1) is always the opposite of led(0), and led(3) never goes off."""
    await start(dut)
    for _ in range(3 * HALF):
        v = await led(dut)
        assert (v & 1) != ((v >> 1) & 1), f"led(0) and led(1) agree: {v:04b}"
        assert v & 8, f"led(3) is off: {v:04b}"


@cocotb.test()
async def the_button(dut):
    """Holding the button lights led(2) after two clocks and holds led(0) off. Letting go restarts the blink."""
    await start(dut)
    await ClockCycles(dut.clk, HALF + 3)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 0
    await FallingEdge(dut.clk)
    assert not int(dut.led.value) & 4, "led(2) came on after one clock: the synchronizer is missing a stage"
    await FallingEdge(dut.clk)
    assert int(dut.led.value) & 4, "led(2) is still off two clocks after the button went down"
    for _ in range(2 * HALF):
        v = await led(dut)
        assert v == 0b1110, f"while held, the LEDs should read 1110, not {v:04b}"
    dut.rst_n.value = 1
    on = 0
    while not (await led(dut)) & 1:
        on += 1
        assert on < 3 * HALF, "led(0) never came back"
    assert on == HALF + 1, f"led(0) took {on} clocks to come on, expected {HALF + 1}"


# ---------------------------------------------------------------- pytest runner
@pytest.mark.parametrize(("sim", "source"), [
    pytest.param("ghdl", "blinky.vhd", id="vhdl"),
    pytest.param("icarus", "blinky.sv", id="systemverilog"),
])
def test_blinky(sim: str, source: str) -> None:
    from cocotb_tools.runner import get_runner

    runner = get_runner(sim)
    build_dir = LAB / "build" / f"core-{sim}"
    ghdl = sim == "ghdl"
    runner.build(
        sources=[LAB / "rtl" / source],
        hdl_toplevel="blinky",
        build_dir=build_dir,
        build_args=["--std=08"] if ghdl else [],
        parameters={"CLK_HZ": CLK_HZ},
        timescale=None if ghdl else ("1ns", "1ps"),
        always=True,
    )
    runner.test(
        hdl_toplevel="blinky",
        test_module="test_blinky",
        test_dir=Path(__file__).resolve().parent,
        build_dir=build_dir,
        test_args=["--std=08", f"--workdir={build_dir}"] if ghdl else [],
        parameters={"CLK_HZ": CLK_HZ},
        results_xml=str(build_dir / "results.xml"),
    )
