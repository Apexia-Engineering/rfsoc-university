# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The RTL at full size against the capstone's own acceptance tests. (The core's own tests compare it with its model.)"""
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import simulate as sim  # noqa: E402
from simulate import acc, model  # noqa: E402

WORK = LAB / "build"


def test_five_of_six():
    cap, info = sim.capture(WORK, floor_log2=8)
    verdicts = acc.judge(cap)
    print(acc.report(cap, verdicts))
    assert [v.passed for v in verdicts] == [True] * 5 + [None]
    assert info["floor_status"] == 0b0010 and info["floor_frames"] == 256, "done, no overflow, no gap"


def test_both_converters_and_back_to_back_runs():
    """Ten runs in a row through ADC_B, while ADC_A gets a constant. Every run takes a new frame, no
    flag is raised, and the line of the last run is where it belongs. I and Q swapped would mirror it
    to 1247.6 MHz, and the wrong converter would put one line at the centre, 1228.8 MHz."""
    i, q = model.simulate([(1210.0, 0.3)], 4096, seed=7)            # one frame, repeated: every start gives its rotation
    got, info = sim.run(sim.build(WORK), WORK, "b", i, q, 0, runs=10, adc_b=True)
    assert info["status"] == 0b0010 and info["clocks"] > 10 * 4096
    f, level = model.spectrum(got).peak()
    assert abs(f - 1210.0) <= model.FS / model.NFFT and abs(level - 20 * np.log10(0.3)) < 1.5, "below the NCO stays below"
