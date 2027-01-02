# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The scripts on a small fixture, and the numbers in the lesson on the real design if it is here."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import inventory as inv  # noqa: E402

fetched = pytest.mark.skipif(not inv.DESIGN.exists(), reason="the real design is not fetched: make fetch")


def test_fixture():
    files = inv.read(LAB / "tests/fixture")
    assert sorted(inv.closure(files, "Demo_src_Top")) == ["Demo_src_Mult", "Demo_src_Reg", "Demo_src_Top"]
    assert inv.instances(files, "Demo_src_Top") == {"Demo_src_Top": 1, "Demo_src_Mult": 2, "Demo_src_Reg": 2}
    assert inv.multipliers(files["Demo_src_Mult"]) == [(16, 18)]
    assert inv.enable_drivers(files) == ["Demo_src_Top: enb <= clk_enable;"]


@fetched
def test_the_last_frame_needs_no_push():
    """The stand-in in ../../capstone assumes this: a full frame leaves without more input, in one piece."""
    import numpy as np
    import simulate
    n = np.arange(simulate.N)
    i, q = (np.round(8000 * f(2 * np.pi * 949 * n / simulate.N)).astype(np.int64) for f in (np.cos, np.sin))
    out, info = simulate.fft(i, q, flush_frames=0)
    assert len(out) == simulate.N and np.argmax(np.abs(out)) == 949
    assert info["clocks"] == info["latency"] + simulate.N - 1


@fetched
def test_numbers_in_the_lesson():
    files = inv.read(inv.DESIGN)
    assert len(files) == 390
    for n, count, widest in ((4096, 20, 27), (8192, 24, 29)):
        pairs = [p for name, k in inv.instances(files, f"SpectrumAnalyser_src_FFT_HDL_Optimized_{n}").items()
                 for p in inv.multipliers(files[name]) * k]
        assert len(pairs) == count and max(pairs)[0] == widest
    assert "SpectrumAnalyser_src_Spectrum_Analyser: enb_1_16_0 <= clk_enable;" in inv.enable_drivers(files)
