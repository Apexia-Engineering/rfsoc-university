# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The sources that spectrum.tcl gives to Vivado: `make core` must fill the ROMs from files, and right."""
import shutil
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
CAP = LAB.parents[3] / "capstone"
VIVADO_LAB = LAB.parent / "spectrum-analyzer-vivado"

TOP = """module top;
  logic clk = 0, rst = 1; logic [15:0] k = 0; logic signed [23:0] a, b, c, d; logic v, s, w, t;
  hann_window #(.N(4096)) win (.clk(clk), .rst(rst), .in_valid(1'b0), .in_sof(1'b0), .in_index(k),
    .in_i(16'sd0), .in_q(16'sd0), .out_valid(v), .out_sof(s), .out_re(a), .out_im(b));
  fft_stage #(.L(4096)) fft (.clk(clk), .rst(rst), .in_valid(1'b0), .in_sof(1'b0),
    .in_re(24'sd0), .in_im(24'sd0), .out_valid(w), .out_sof(t), .out_re(c), .out_im(d));
  integer i;
  initial begin
    #1;
    for (i = 0; i < 4096; i = i + 1) $display("h %h", win.rom[i]);
    for (i = 0; i < 2048; i = i + 1) $display("t %h", fft.rom[i]);
    $finish;
  end
endmodule
"""


def test_core_folder(tmp_path):
    core = tmp_path / "core"
    subprocess.run(["make", "-s", "core", f"CORE={core}", f"PYTHON={sys.executable}"], cwd=VIVADO_LAB, check=True)
    wanted = {p.name for p in (CAP / "rtl").iterdir()} | {"hann4096.mem", *(f"tw{1 << k:04d}.mem" for k in range(3, 13))}
    assert {p.name for p in core.iterdir()} == wanted

    # A table that is not found is only a warning to most tools, so break $cos and look at the contents.
    for name in ("hann_window.sv", "fft_stage.sv"):
        text = (core / name).read_text()
        (core / name).write_text(text.replace("$cos(", "$this_must_not_be_compiled("))
    (core / "top.sv").write_text(TOP)
    iverilog = shutil.which("iverilog")
    subprocess.run([iverilog, "-g2012", "-s", "top", "-o", "top.vvp", "top.sv", "hann_window.sv", "fft_stage.sv",
                    "round_even.sv", "sdp_ram.sv"], cwd=core, check=True)
    out = subprocess.run(["vvp", "top.vvp"], cwd=core, check=True, capture_output=True, text=True).stdout.split("\n")
    sys.path.insert(0, str(CAP / "model"))
    import spectrum_model as model
    re, im = model.twiddles(4096)
    assert [int(x[2:], 16) for x in out if x.startswith("h ")] == [int(w) for w in model.hann(4096)]
    assert [int(x[2:], 16) for x in out if x.startswith("t ")] == [
        (int(b) & 0x3FFFF) << 18 | int(a) & 0x3FFFF for a, b in zip(re, im)]
