# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 6: your estimates against what Yosys built, and C++ against F4's hand-written RTL."""
from __future__ import annotations

import json
import subprocess
import sys

import hlslab
import pytest

LAB = hlslab.lab_of(__file__)
sys.path.insert(0, str(LAB))
import predict  # noqa: E402

est = predict.load_estimate()
measured = json.loads((LAB / "measured.json").read_text())
F4 = LAB.parents[2] / "f4-dsp-for-fpgas" / "labs" / "dsp48" / "solution" / "dsp48_mac.sv"
BENCH = """
module bench;
  logic clk = 0, first = 0, last = 0, done;
  logic signed [26:0] a = 0, d = 0;
  logic signed [17:0] b = 0;
  logic signed [47:0] p;
  integer f, k, n;
  dsp48_mac dut (.*);
  always #5 clk = ~clk;
  always @(negedge clk) if (done) $display("%0d", p);
  initial begin
    f = $fopen("mac_in.txt", "r");
    for (k = 0; k < 50 * 64; k = k + 1) begin
      @(negedge clk);
      n = $fscanf(f, "%d %d %d", a, d, b);
      first = (k % 64 == 0);
      last = (k % 64 == 63);
    end
    @(negedge clk) last = 0;
    repeat (8) @(negedge clk);
    $finish(0);
  end
endmodule
"""


def test_the_same_sums_as_the_hand_written_rtl() -> None:
    build = LAB / "build"
    build.mkdir(exist_ok=True)
    done = hlslab.build(__file__, ["mac.cpp", "tb_mac.cpp"])(build / "mac_in.txt")
    assert done.returncode == 0, "mac() disagrees with 64-bit integers"
    (build / "bench.sv").write_text(BENCH)
    subprocess.run(["iverilog", "-g2012", "-o", "bench.vvp", "bench.sv", str(F4)], cwd=build, check=True)
    rtl = subprocess.run(["vvp", "-n", "bench.vvp"], cwd=build, check=True, capture_output=True, text=True).stdout.split()
    cpp = done.stdout.split()
    assert len(cpp) == 50 and rtl == cpp


@pytest.mark.parametrize("a,b,slices", measured["products"])
def test_dsp_slices(a: int, b: int, slices: int) -> None:
    assert est.dsp_slices(a, b) == slices
    assert est.dsp_slices(b, a) == slices


@pytest.mark.parametrize("words,bits,blocks", measured["arrays"])
def test_bram18(words: int, bits: int, blocks: int) -> None:
    assert est.bram18(words, bits) == blocks


def test_registers_and_throughput() -> None:
    assert est.partition_registers(4096, 32) == 131072
    assert est.msps(307.2, 1) == pytest.approx(307.2)
    assert est.msps(300, 4, 2) == pytest.approx(150)


def test_one_more_bit_costs_a_slice() -> None:
    mac = measured["mac"]
    assert (mac["a and d of 26 bits"]["dsp"], mac["a and d of 27 bits, sum of 28"]["dsp"]) == (1, 2)
