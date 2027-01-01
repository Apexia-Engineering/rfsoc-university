# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 7: sample_buffer against a Python dictionary, the given styles, and the mapping."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f1lab
import f1map
from f1lab import tick, uint

LAB = Path(__file__).resolve().parent.parent
DEPTH = 64  # small, so a random test visits every address many times


async def clock_only(dut) -> None:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await FallingEdge(dut.clk)


# ---------------------------------------------------------------- sample_buffer
@cocotb.test()
async def reads_one_clock_later(dut):
    """rdata answers the address of the clock before, not the address on the pins now."""
    await clock_only(dut)
    await tick(dut, we=1, waddr=5, wdata=0x1234, raddr=0)
    await tick(dut, we=1, waddr=6, wdata=0xABCD, raddr=0)
    await tick(dut, we=0, waddr=0, wdata=0, raddr=5)
    assert uint(dut.rdata) == 0x1234, f"one clock after raddr=5, rdata is 0x{uint(dut.rdata):04X}"
    f1lab.drive(dut, raddr=6)  # change the address with no clock edge
    from cocotb.triggers import Timer

    await Timer(1, unit="ns")
    assert uint(dut.rdata) == 0x1234, "rdata followed raddr without a clock edge: the read is not registered"
    await tick(dut)
    assert uint(dut.rdata) == 0xABCD, f"one clock after raddr=6, rdata is 0x{uint(dut.rdata):04X}"


@cocotb.test()
async def collision_returns_the_old_word(dut):
    """Write and read one address at one edge: the read gets the word that was there before."""
    await clock_only(dut)
    await tick(dut, we=1, waddr=9, wdata=0x1111, raddr=0)
    await tick(dut, we=1, waddr=9, wdata=0x2222, raddr=9)
    assert uint(dut.rdata) == 0x1111, f"expected the old word 0x1111, got 0x{uint(dut.rdata):04X}"
    await tick(dut, we=0, raddr=9)
    assert uint(dut.rdata) == 0x2222, "the write itself was lost"


@cocotb.test()
async def matches_a_dictionary(dut):
    """4,000 random cycles against a Python model, with about one collision in eight."""
    await clock_only(dut)
    rng = random.Random(7)
    model: dict[int, int] = {}
    for a in range(DEPTH):  # fill first: an unwritten word reads as X
        model[a] = rng.randrange(1 << 16)
        await tick(dut, we=1, waddr=a, wdata=model[a], raddr=0)
    for n in range(4000):
        we, wa, wd = rng.randrange(2), rng.randrange(DEPTH), rng.randrange(1 << 16)
        ra = wa if rng.random() < 0.25 else rng.randrange(DEPTH)
        want = model[ra]  # read first, then write: the model states the specification
        await tick(dut, we=we, waddr=wa, wdata=wd, raddr=ra)
        if we:
            model[wa] = wd
        got = uint(dut.rdata)
        assert got == want, f"cycle {n}: mem[{ra}] should read 0x{want:04X}, got 0x{got:04X} (we={we}, waddr={wa})"


# ---------------------------------------------------------------- the given styles
@cocotb.test()
async def write_first_shows_the_new_word(dut):
    await clock_only(dut)
    await tick(dut, we=1, addr=3, din=0x0AAA)
    assert uint(dut.dout) == 0x0AAA
    await tick(dut, we=1, addr=3, din=0x0BBB)
    assert uint(dut.dout) == 0x0BBB, "write-first: the output shows the word being written"
    await tick(dut, we=0, addr=3)
    assert uint(dut.dout) == 0x0BBB


@cocotb.test()
async def read_first_shows_the_old_word(dut):
    await clock_only(dut)
    await tick(dut, we=1, addr=3, din=0x0AAA)
    await tick(dut, we=1, addr=3, din=0x0BBB)
    assert uint(dut.dout) == 0x0AAA, "read-first: the output shows the word that was there before"


@cocotb.test()
async def addr_register_shows_the_new_word(dut):
    await clock_only(dut)
    await tick(dut, we=1, waddr=9, wdata=0x1111, raddr=0)
    await tick(dut, we=1, waddr=9, wdata=0x2222, raddr=9)
    assert uint(dut.rdata) == 0x2222


@cocotb.test()
async def sine_matches_numpy(dut):
    """Every word of the ROM equals the table NumPy computed, one clock after its address."""
    sys.path.insert(0, str(LAB))
    from make_sine import table

    await clock_only(dut)
    want = table(1024)
    for a in range(1024):
        await tick(dut, addr=a)
        got = f1lab.sint(dut.dout)
        assert got == want[a], f"rom[{a}] is {got}, NumPy says {want[a]}"


# ---------------------------------------------------------------- pytest
def go(top: str, source: str, test: str | list[str], parameters: dict) -> None:
    f1lab.run(LAB, [source], top, "test_memories", parameters=parameters, tag=f"{top}-{test if isinstance(test, str) else 'all'}", testcase=test)


@pytest.mark.parametrize("test", ["reads_one_clock_later", "collision_returns_the_old_word", "matches_a_dictionary"])
def test_sample_buffer(test: str) -> None:
    go("sample_buffer", "sample_buffer.sv", test, {"DEPTH": DEPTH})


@pytest.mark.parametrize(
    ("top", "test"),
    [
        ("sp_read_first", "read_first_shows_the_old_word"),
        ("sp_write_first", "write_first_shows_the_new_word"),
        ("addr_register", "addr_register_shows_the_new_word"),
    ],
)
def test_styles(top: str, test: str) -> None:
    go(top, f"../memories/styles/{top}.sv", test, {"DEPTH": DEPTH})


def test_sine_rom(tmp_path: Path) -> None:
    from subprocess import check_output

    mem = tmp_path / "sine.mem"
    mem.write_bytes(check_output([sys.executable, str(LAB / "make_sine.py"), "1024"]))
    go("sine_rom", "sine_rom.sv", "sine_matches_numpy", {"INIT_FILE": f'"{mem}"'})


def test_maps_to_block_ram(monkeypatch: pytest.MonkeyPatch) -> None:
    """Half a block RAM, no LUT RAM, no flip-flops, at 1024 x 16."""
    monkeypatch.chdir(LAB)
    c = f1map.cells([f1lab.source(LAB, "sample_buffer.sv")], "sample_buffer", {"DEPTH": 1024, "W": 16})
    if c is None:
        pytest.skip("Yosys is not installed (pip install yowasp-yosys), so nothing checked what this becomes")
    assert f1map.memory_luts(c) == 0, f"the array became LUT RAM: {dict(c)}"
    assert f1map.flops(c) == 0, f"{f1map.flops(c)} flip-flops: {dict(c)}"
    assert f1map.block_rams(c) == 0.5, f"{f1map.block_rams(c)} block RAMs: {dict(c)}"


