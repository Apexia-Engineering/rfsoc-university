# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The model, the Verilog and the comparison, and proof that each kind of fault is caught."""
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import compare  # noqa: E402
import fir_model as fm  # noqa: E402

RTL = (LAB / "rtl/fir_core.v").read_text(encoding="utf-8")


def run_rtl(tmp_path, source: str) -> np.ndarray:
    dut, x, y, vvp = (tmp_path / n for n in ("dut.v", "x.txt", "y.txt", "tb.vvp"))
    dut.write_text(source, encoding="utf-8")
    np.savetxt(x, fm.stimulus(), fmt="%d")
    subprocess.run(["iverilog", "-g2012", "-o", vvp, dut, LAB / "tb/tb_fir.v"], check=True)
    subprocess.run(["vvp", "-n", vvp, f"+x={x}", f"+y={y}"], check=True, stdout=subprocess.DEVNULL)
    return compare.load(y)


def broken(old: str, new: str) -> str:
    assert RTL.count(old) == 1, f"the design no longer contains: {old}"
    return RTL.replace(old, new)


def test_model_against_floating_point():
    x = fm.stimulus()
    ideal = np.convolve(x / 2**15, fm.H / 2**15)[:len(x)]
    ideal = np.clip(ideal, -1, 32767 / 32768)
    assert np.max(np.abs(fm.fir(x) / 2**15 - ideal)) <= 0.5 / 2**15 + 1e-12


def test_impulse_gives_back_the_coefficients():
    y = fm.fir(np.array([32767] + [0] * 20))
    assert np.max(np.abs(y[:16] - fm.H)) <= 1 and not y[16:].any()


def test_stimulus_reaches_the_limits():
    y = fm.fir(fm.stimulus())
    assert (y == 32767).sum() >= 3 and (y == -32768).sum() >= 3


def test_committed_vectors_are_current():
    assert np.array_equal(compare.load(LAB / "vectors/x.txt"), fm.stimulus())
    assert np.array_equal(compare.load(LAB / "vectors/y_expected.txt"), fm.fir(fm.stimulus()))


def test_rtl_matches(tmp_path):
    assert compare.explain(fm.fir(fm.stimulus()), run_rtl(tmp_path, RTL)) == "identical"


@pytest.mark.parametrize("old,new,says", [
    ("wire               up      = acc[14] & ((|acc[13:0]) | acc[15]);",
     "wire               up      = 1'b0;", "rounding rule"),
    # Half up instead of half to even: only the exact halves of the second impulse tell them apart.
    ("acc[14] & ((|acc[13:0]) | acc[15])", "acc[14]", "2 of 641"),
    # No saturation at all, then at one end only, then at the other end only.
    (RTL[RTL.index("(rounded > 21"):RTL.index("rounded[15:0];")], "", "18 samples jump"),
    ("(rounded > 21'sd32767)", "(1'b0)", "9 samples jump"),
    ("(rounded < -21'sd32768)", "(1'b0)", "9 samples jump"),
    ("wire signed [20:0] floored = acc[35:15];", "wire signed [20:0] floored = $signed(acc[35:16]);", "0.5000 times"),
    # The same fault without $signed: a part-select is unsigned, so negative values lose their sign.
    ("wire signed [20:0] floored = acc[35:15];", "wire signed [20:0] floored = acc[35:16];", "not a delay"),
    ("2:       h = -16'sd390;", "2:       h = 16'sd390;", "not a delay"),
])
def test_faults_are_named(tmp_path, old, new, says):
    assert says in compare.explain(fm.fir(fm.stimulus()), run_rtl(tmp_path, broken(old, new)))


def test_a_late_output_is_named():
    y = fm.fir(fm.stimulus())
    assert "1 sample(s) late" in compare.explain(y, np.concatenate([[0], y]))
    assert "1 sample(s) early" in compare.explain(y, y[1:])


def test_matlab_files_hold_the_same_coefficients():
    text = (LAB / "matlab/fir_coeffs.m").read_text(encoding="utf-8")
    values = re.search(r"h = \[([^\]]+)\]", text).group(1)
    assert [int(v) for v in values.split()] == fm.H.tolist()
