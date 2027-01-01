#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Test the tests: break the RTL in one place at a time and check that `make test` notices.

    python3 tests/mutate.py            every change below, at N = 64
    python3 tests/mutate.py rounding   only those whose name contains the word

A change the tests let through is called a survivor. It means a real bug of that kind would get
through too. The exit status is the number of survivors.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CAP = Path(__file__).resolve().parent.parent

# name, file, the text to replace, what replaces it
MUTATIONS = [
    ("rounding: ties go up", "round_even.sv", "plus_half[SHIFT] & ~tie", "plus_half[SHIFT]"),
    ("rounding: no half added in the FFT", "fft_stage.sv", "44'sd65536;", "44'sd0;"),
    ("window: 1.0 wraps to 0", "hann_window.sv", " - (`HANN(16*b + j) >> 16)", ""),
    ("window: I one clock early", "hann_window.sv", "{i3, i2, i1} <= {i2, i1, in_i};", "{i3, i2, i1} <= {i1, i1, in_i};"),
    ("twiddle: wrong sign", "fft_stage.sv", "-$sin(", "$sin("),
    ("twiddle: 1.0 stored as 65535", "fft_stage.sv", "18'sd65536;", "18'sd65535;"),
    ("butterfly: b minus a", "fft_stage.sv", "new_re <= old_re - 25'(re3);", "new_re <= 25'(re3) - old_re;"),
    ("multiply: second product not delayed", "fft_stage.sv", "m_ii  <= b_im5 * w_im5;", "m_ii  <= b_im * w_im5;"),
    ("multiply: re and im signs", "fft_stage.sv", "p_rr - 44'(m_ii)", "p_rr + 44'(m_ii)"),
    ("feedback RAM: written on empty clocks", "fft_stage.sv", ".we(valid[4])", ".we(1'b1)"),
    ("last stages: +j for -j", "fft_stage_last.sv", "t_im <= turn1 ? -b_re : b_im;", "t_im <= turn1 ? b_re : b_im;"),
    ("power: real part only", "power_calc.sv", "sq_re + sq_im", "sq_re + sq_re"),
    ("power: low half one bit short", "square24.sv", "p_low >>> 17", "p_low >>> 16"),
    ("average: old run added to the new one", "averager.sv", "(first3 ? 64'd0 : old3)", "old3"),
    ("average: half the level", "averager.sv", "5'd16 - run_log2", "5'd15 - run_log2"),
    ("average: one frame too few", "averager.sv", "(17'd1 << run_log2) - 17'd1", "(17'd1 << run_log2) - 17'd2"),
    ("average: bins in arrival order", "averager.sv", "reverse[i] = x[AW-1-i]", "reverse[i] = x[i]"),
    ("peak: a tie goes to the higher bin", "averager.sv", "{sum4, ~bin4} > {best, ~best_bin}",
     "{sum4, bin4} > {best, best_bin}"),
    ("peak: last run's peak kept", "averager.sv", "      best     <= '0;\n", ""),
    ("control: frame one sample short", "spectrum_ctrl.sv", "index == 16'(N - 1)", "index == 16'(N - 2)"),
    ("control: last frame never pushed out", "spectrum_ctrl.sv",
     "begin                                 // FLUSH\n        out_valid <= 1'b1;", "begin\n        out_valid <= valid_q;"),
    ("gap: never flagged", "spectrum_ctrl.sv", "gap_seen <= 1'b1;", "gap_seen <= 1'b0;"),
    ("gap: waiting for the first sample counts", "spectrum_ctrl.sv", "else if (started)", "else if (1'b1)"),
    ("overflow: Q not checked", "spectrum_ctrl.sv", " || at_rail(data_q[31:18])", ""),
    ("overflow: 0x8000 not checked", "spectrum_ctrl.sv", " || (x == 14'h2000)", ""),
    ("overflow: input pin not connected", "spectrum_ctrl.sv", "over_q ||", "1'b0 ||"),
    ("bus: a second write overruns the first answer", "axil_regs.sv", "have_data && !s_axi_bvalid", "have_data"),
    ("bus: answer before the data", "axil_regs.sv", "if (have_addr && have_data &&", "if (have_addr &&"),
    ("registers: start while busy", "axil_regs.sv", " & ~busy;", ";"),
    ("registers: power readable while busy", "axil_regs.sv", "if (was_done && done) s_axi", "s_axi"),
    ("registers: byte strobes ignored", "axil_regs.sv", "if (wbyte0) begin", "if (1'b1) begin"),
    ("registers: words in the other order", "axil_regs.sv", "offset[0] ?", "!offset[0] ?"),
    ("registers: AVG_LOG2 not limited", "axil_regs.sv", "(wdata > 32'd16) ? 5'd16 : wdata[4:0]", "wdata[4:0]"),
    ("reset: averager keeps going", "averager.sv", "    if (rst || run_start) begin\n      running <= 1'b0;",
     "    if (1'b0) begin\n      running <= 1'b0;"),
]


def main(words: list[str]) -> int:
    chosen = [m for m in MUTATIONS if not words or any(w in m[0] for w in words)]
    survivors = []
    for name, file, old, new in chosen:
        with tempfile.TemporaryDirectory() as tmp:
            rtl = Path(tmp) / "rtl"
            shutil.copytree(CAP / "rtl", rtl)
            text = (rtl / file).read_text(encoding="utf-8")
            if text.count(old) != 1:
                raise SystemExit(f"{name}: found {text.count(old)} times in {file}, expected once")
            (rtl / file).write_text(text.replace(old, new), encoding="utf-8")
            env = {**os.environ, "RTL": str(rtl), "BUILD": str(Path(tmp) / "build"),
                   "COCOTB_MAX_FAILURES": "1"}
            run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider",
                                  str(CAP / "tests" / "test_rtl.py"), "-k", "test_core and 64"],
                                 env=env, capture_output=True, text=True)
            # Caught means the simulation ran and a test in it failed, not that the change did not compile.
            result = Path(tmp) / "build" / "spectrum_core_64" / "tb_core.xml"
            caught = run.returncode == 1 and result.exists() and "<failure" in result.read_text()
        why = "" if caught or run.returncode == 0 else f" (it did not build or run: status {run.returncode})"
        print(f"{'caught  ' if caught else 'SURVIVED'}  {name}{why}", flush=True)
        if not caught:
            survivors.append(name)
    print(f"{len(chosen) - len(survivors)} of {len(chosen)} changes caught")
    return len(survivors)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
