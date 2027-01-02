# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 5: your types against integer arithmetic, and against the RTL of F4 module 1."""
from __future__ import annotations

import subprocess

import hlslab
import pytest

LAB = hlslab.lab_of(__file__)
F4 = LAB.parents[2] / "f4-dsp-for-fpgas" / "labs" / "fixed-point" / "solution" / "round_sat.sv"
BENCH = """
module bench;
  logic clk = 0, ovf;
  logic signed [11:0] din;
  logic signed [5:0] dout;
  round_sat #(.IN_W(12), .SHIFT(4), .OUT_W(6)) dut (.*);
  initial for (int n = -2048; n < 2048; n++) begin
    din = 12'(n); #5 clk = 1; #5 clk = 0;
    $display("%0d %0d", n, dout);
  end
endmodule
"""


@pytest.fixture(scope="module")
def run():
    return hlslab.build(__file__, ["kernels.cpp", "tb_types.cpp"])


def test_c_simulation(run) -> None:
    done = run()
    assert done.returncode == 0, "\n" + done.stdout + done.stderr


def test_bit_for_bit_like_the_hand_written_rtl(run) -> None:
    """The SystemVerilog of F4's solution in Icarus Verilog, and round_sat(x), for all 4096 inputs."""
    build = LAB / "build"
    build.mkdir(exist_ok=True)
    (build / "bench.sv").write_text(BENCH)
    subprocess.run(["iverilog", "-g2012", "-o", build / "bench.vvp", build / "bench.sv", F4], check=True)
    rtl = subprocess.run(["vvp", "-n", build / "bench.vvp"], check=True, capture_output=True, text=True).stdout.split("\n")
    cpp = run("table").stdout.split("\n")
    assert len(cpp) == 4097
    different = [(c, r) for c, r in zip(cpp, rtl) if c != r]
    assert not different, f"{len(different)} of 4096 differ. First: C++ says (input, output) {different[0][0]}, the RTL says {different[0][1]}"


def test_the_modes_are_the_ones_ug1399_describes() -> None:
    """The examples of UG1399, Quantization Modes and Overflow Modes, for 1.25, -1.25, 19 and -19."""
    out = {r.split()[0]: r.split()[1:] for r in hlslab.build(__file__, ["tb_modes.cpp"])().stdout.splitlines() if r.startswith("AP_")}
    assert {k: v[:2] for k, v in out.items() if "SAT" not in k and "WRAP" not in k} == {
        "AP_TRN": ["+1.0", "-1.5"], "AP_TRN_ZERO": ["+1.0", "-1.0"], "AP_RND": ["+1.5", "-1.0"], "AP_RND_ZERO": ["+1.0", "-1.0"],
        "AP_RND_MIN_INF": ["+1.0", "-1.5"], "AP_RND_INF": ["+1.5", "-1.5"], "AP_RND_CONV": ["+1.0", "-1.0"]}
    assert out["AP_SAT"][:2] == ["+7", "-8"] and out["AP_SAT_SYM"][:2] == ["+7", "-7"] and out["AP_WRAP"][:2] == ["+3", "-3"]
