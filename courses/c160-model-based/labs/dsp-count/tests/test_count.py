# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The filter filters, and the DSP counts are the ones in the lesson. If a new Yosys changes one,
the lesson needs the new number."""
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import count  # noqa: E402


def test_counts_in_the_lesson():
    mults = [(27, 18), (28, 18), (27, 19), (36, 16), (32, 32)]
    firs = [count.FIRS[0][1], count.FIRS[1][1], count.FIRS[4][1]]
    jobs = [("mult", dict(A=a, B=b)) for a, b in mults] + [("fir_types", p) for p in firs]
    assert count.dsps(jobs) == [1, 2, 2, 2, 4, 8, 16, 64]


@pytest.mark.parametrize("sym", [0, 1])
def test_impulse_response(tmp_path, sym):
    vvp = tmp_path / "tb.vvp"
    subprocess.run(["iverilog", "-g2012", f"-Ptb_fir.SYM={sym}", "-o", vvp, LAB / "tests/tb_fir.v",
                    LAB / "rtl/fir_types.v"], check=True)
    out = subprocess.run(["vvp", "-n", vvp], check=True, text=True, capture_output=True).stdout
    assert "errors 0" in out, out
