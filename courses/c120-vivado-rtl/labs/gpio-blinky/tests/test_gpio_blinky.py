# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import c120lab

LAB = Path(__file__).resolve().parent.parent
VIVADO = LAB.parent / "gpio-blinky-vivado"
sys.path[:0] = [str(LAB.parent / "tcl"), str(LAB), str(VIVADO / "sw")]
import dryrun  # noqa: E402
import gpio_blinky  # noqa: E402
import rates  # noqa: E402

needs_tcl = pytest.mark.skipif(not dryrun.AVAILABLE, reason="needs Tcl (Ubuntu package tcl)")
EXPECT = json.loads((LAB / "expect.json").read_text())


# ------------------------------------------------------------------ the logic: your part
def test_led_ctrl():
    c120lab.run(LAB, ["led_ctrl"], "led_ctrl", "cocotb_led_ctrl", {"CLK_HZ": 20000, "PWM_DIV": 2})


def test_top():
    c120lab.run(LAB, ["system_wrapper", "led_ctrl", "gpio_blinky_top"], "gpio_blinky_top", "cocotb_top")


def test_the_expected_register_count():
    got = c120lab.cells([c120lab.source(LAB, "led_ctrl")], "led_ctrl", LAB / "build" / c120lab.hdl() / "cells")
    assert got["registers"] == EXPECT["core_registers"] == 87


# ------------------------------------------------------------------ the scripts and the pins
@needs_tcl
def test_build_script(tmp_path):
    r = dryrun.run(VIVADO / "build.tcl", tmp_path, HDL=c120lab.hdl())
    assert r.code == 0, r.out
    assert r.ports == {"clk": ("O", 1), "resetn": ("O", 1), "ctrl": ("O", 32), "status": ("I", 32)}
    assert r.addresses == {"gpio": (gpio_blinky.BASE, 0x10000)}, "software and hardware disagree about the address"


def test_pins_match_real_digital():
    pins = c120lab.xdc_pins((VIVADO / "gpio_blinky.xdc").read_text())
    want = {"led": ("AR11", "AW10", "AT11", "AU10"), "sw": ("AN13", "AU12", "AW11", "AV11"),
            "pb": ("AV12", "AV10", "AW9", "AT12")}
    assert pins == {f"{n}[{i}]": (p, "LVCMOS18") for n, ps in want.items() for i, p in enumerate(ps)}


# ------------------------------------------------------------------ the software, on pretend registers
class FakeGpio:
    """AXI GPIO as PG144 describes it: channel 1 all outputs, channel 2 all inputs."""

    def __init__(self, mhz=100.0):
        self.ctrl, self.now, self.mhz = 0, 0.0, mhz

    def write(self, offset, value):
        if offset == 0x0:
            self.ctrl = value

    def read(self, offset):
        if offset == 0x8:
            return (int(self.now * 1000 * self.mhz / 100) & 0xFFFFFF) << 8 | 0x25
        return 0  # an output bit reads back as zero


def test_python_driver():
    g = FakeGpio()
    b = gpio_blinky.Board(g)
    b.leds(0b0110, brightness=47, beat=True)
    assert g.ctrl == 1 << 16 | 47 << 8 | 0b0110
    assert b.switches() == 5 and b.buttons() == 2


@pytest.mark.parametrize("mhz", [100.0, 299.99, 33.3])
def test_clock_measurement_survives_the_counter_wrapping(mhz):
    g = FakeGpio(mhz)
    g.now = (2**24 - 500) / 1000 * 100 / mhz  # half a second before the 24 bits run out

    def sleep(s):
        g.now += s

    got = gpio_blinky.Board(g, clock=lambda: g.now, sleep=sleep).clock_mhz(4.0)
    assert abs(got - mhz) / mhz < 0.001


def test_bare_metal_code(tmp_path):
    """Compile the C for this computer, with AMD's two I/O functions replaced, and run it."""
    if not shutil.which("g++"):
        pytest.skip("needs g++")
    (tmp_path / "xil_io.h").write_text(
        '#include <stdio.h>\n#include <stdint.h>\ntypedef uint32_t u32; typedef uintptr_t UINTPTR;\n'
        'static inline void Xil_Out32(UINTPTR a, u32 v) { printf("W %lx %08x\\n", (unsigned long)a, v); }\n'
        'static inline u32 Xil_In32(UINTPTR a) { printf("R %lx\\n", (unsigned long)a); return 0x00012C25; }\n')
    (tmp_path / "xil_printf.h").write_text("#include <stdio.h>\n#define xil_printf printf\n")
    exe = tmp_path / "a.out"
    subprocess.run(["g++", "-x", "c++", "-Wall", "-Werror", f"-I{tmp_path}", str(VIVADO / "sw" / "gpio_blinky.c"),
                    "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()
    assert out[0] == "W a0000000 0001ff0e" and out[1] == "R a0000008", out
    assert out[2] == "switches 5, buttons 2, 300 ms since reset", out


# ------------------------------------------------------------------ the arithmetic of the lesson
def test_rates():
    assert rates.bit_hz(100, 26) == pytest.approx(0.745, abs=0.001)
    assert rates.lightness(0.5) == pytest.approx(76.1, abs=0.1)
    assert rates.duty_for(50) == pytest.approx(0.184, abs=0.001)
