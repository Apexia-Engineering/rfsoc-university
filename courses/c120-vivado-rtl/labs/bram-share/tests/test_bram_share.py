# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import c120lab

LAB = Path(__file__).resolve().parent.parent
VIVADO = LAB.parent / "bram-share-vivado"
sys.path[:0] = [str(LAB.parent / "tcl"), str(LAB), str(VIVADO / "sw")]
import bram_share  # noqa: E402
import dryrun  # noqa: E402
import faults  # noqa: E402
import memtest  # noqa: E402
import spectrum  # noqa: E402

needs_tcl = pytest.mark.skipif(not dryrun.AVAILABLE, reason="needs Tcl (Ubuntu package tcl)")
CORE = ["shared_ram", "conj_worker", "bram_share"]


# ------------------------------------------------------------------ the logic: your part
def test_logic():
    c120lab.run(LAB, CORE, "bram_share", "cocotb_bram_share")


def test_it_becomes_block_ram():
    got = c120lab.cells([c120lab.source(LAB, n) for n in CORE], "bram_share", LAB / "build" / c120lab.hdl() / "cells")
    expect = json.loads((LAB / "expect.json").read_text())
    assert expect["core_bram36"][0] <= got["ramb36"] + got["ramb18"] / 2 <= expect["core_bram36"][1]
    assert expect["core_registers"][0] <= got["registers"] <= expect["core_registers"][1]


# ------------------------------------------------------------------ the memory test
@pytest.mark.parametrize(("kind", "says"), [
    (faults.Ram, "ok"), (faults.LateOutput, "the word before"), (faults.ByteAddressAsWord, "only 256 different words"),
    (faults.BytesReversed, "bytes are reversed"), (faults.HalvesSwapped, "halves are swapped"),
    (faults.NoWriteEnable, "nothing is being written"), (faults.StuckBit, "data bit 5 never changes"),
])
def test_memtest_names_the_fault(kind, says):
    assert says in memtest.check(kind(), 1024)


def test_memtest_does_not_invent_a_cause():
    got = [4 * k for k in range(1024)]
    got[700] ^= 0x40
    assert "1 of 1024 words" in memtest.diagnose(got)


# ------------------------------------------------------------------ scripts and software
@needs_tcl
def test_build_script(tmp_path):
    r = dryrun.run(VIVADO / "build.tcl", tmp_path, HDL=c120lab.hdl(), MOCK_BRAM=2)
    assert r.code == 0, r.out
    assert r.ports == {
        "clk": ("O", 1), "resetn": ("O", 1), "ctrl": ("O", 32), "status": ("I", 32), "bram_en": ("O", 1),
        "bram_we": ("O", 4), "bram_addr": ("O", 13), "bram_wdata": ("O", 32), "bram_rdata": ("I", 32)}
    assert r.addresses == {"gpio": (bram_share.GPIO, 0x10000), "bram": (bram_share.BRAM, 0x2000)}
    gate = c120lab.python(LAB.parent / "first-build" / "solution", "gate.py")
    expect = json.loads((LAB / "expect.json").read_text())
    assert not gate.judge(r.numbers, expect)
    assert any("block RAMs" in s for s in gate.judge({**r.numbers, "core_bram36": 0}, expect))


class FakeBoard:
    """The two memory windows of the design, with the worker behind them."""

    def __init__(self, dead=False):
        self.array, self.dead = np.zeros(2048, dtype="<u4"), dead
        self.status = 0

    def write(self, offset, value):  # the GPIO window
        if offset == 0 and value & 1 and not self.dead:
            self.array[1024:] = spectrum.worker(self.array[:1024])
            self.status = 1027 << 16 | 2

    def read(self, offset):
        return self.status if offset == 8 else 0


def test_python_driver():
    board = FakeBoard()
    x = np.random.default_rng(1).uniform(-0.9, 0.9, (1024, 2)) @ [1, 1j]
    y, clocks = bram_share.BramShare(board, board).conjugate(x)
    assert clocks == 1027 and np.abs(y - np.conj(x)).max() < 1 / 32768
    with pytest.raises(TimeoutError):
        bram_share.BramShare(FakeBoard(dead=True), FakeBoard(dead=True), timeout=0.01).conjugate(x)


def test_bare_metal_code(tmp_path):
    """Compile the C for this computer with the registers replaced by a model, and run it."""
    if not shutil.which("g++"):
        pytest.skip("needs g++")
    (tmp_path / "xil_io.h").write_text(
        "#include <stdio.h>\n#include <stdint.h>\ntypedef uint32_t u32; typedef uintptr_t UINTPTR;\n"
        "static u32 mem[2048]; static u32 st;\n"
        "static inline void Xil_Out32(UINTPTR a, u32 v) {\n"
        "  if (a >= 0xA0010000u) { u32 k = (a - 0xA0010000u) / 4; if (k < 1024) mem[k] = v; }\n"
        "  else if (a == 0xA0000000u && (v & 1)) {\n"
        "    for (int k = 0; k < 1024; k++) mem[1024 + k] = (mem[k] & 0xFFFF) | ((0u - (mem[k] >> 16)) & 0xFFFF) << 16;\n"
        "    st = 1027u << 16 | 2; } }\n"
        "static inline u32 Xil_In32(UINTPTR a) { return a >= 0xA0010000u ? mem[(a - 0xA0010000u) / 4] : a == 0xA0000008u ? st : 0; }\n")
    (tmp_path / "xil_printf.h").write_text("#include <stdio.h>\n#define xil_printf printf\n")
    exe = tmp_path / "a.out"
    subprocess.run(["g++", "-x", "c++", "-Wall", "-Werror", f"-I{tmp_path}", str(VIVADO / "sw" / "bram_share.c"), "-o", str(exe)], check=True)
    assert "0 of 1024 wrong, 1027 clocks" in subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
