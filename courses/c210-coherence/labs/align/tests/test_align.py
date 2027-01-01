# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The aligner's pieces, then the closed loop for 8 and 16 channels, then the hardware."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent), str(LAB.parent / "frac-delay")]
import align  # noqa: E402
import c210lab  # noqa: E402
import fd  # noqa: E402
import rx  # noqa: E402

aligner = c210lab.load(__file__, "aligner")
align.aligner = aligner
F = align.Bench().f


def test_describe_reads_four_numbers():
    ratio = 10 ** ((0.7 + 0.002 * (F - 2000)) / 20) * np.exp(1j * np.radians(41) - 2j * np.pi * (F - 2000) * 5.16e-3)
    gain, slope, phase, delay = aligner.describe(F, ratio, 2000.0)
    assert (gain, slope, float(rx.wrap(phase))) == pytest.approx((0.7, 0.002, 41.0), abs=1e-6)
    assert delay == pytest.approx(5.16e-3, abs=1e-9)


def test_whole_samples_go_to_the_shift():
    late = np.array([0.0, 3.2, -1.4, 0.3])                    # samples
    a = np.exp(-2j * np.pi * np.outer(late, (F - rx.FC) / rx.FS))
    shifts, taps = aligner.solve(F, a, rx.FC, rx.FS)
    assert list(shifts) == [3, 0, 4, 3]
    nu = (F - rx.FC) / rx.FS
    for i in range(4):
        h = (taps[i][0] + 1j * taps[i][1]) / 2**fd.COEF_F
        total = a[i] * fd.response(h, nu) * np.exp(-2j * np.pi * nu * (shifts[i] - 11))
        assert np.abs(total - 1).max() < 3e-3, f"channel {i}"


def test_interval_rule():
    assert aligner.next_interval(300, 0.5, 1.0) == pytest.approx(300)      # moved exactly half the limit
    assert aligner.next_interval(300, 1.0, 1.0) == pytest.approx(150)
    assert aligner.next_interval(300, 0.01, 1.0) == pytest.approx(600)     # never more than double
    assert aligner.next_interval(100, 5.0, 1.0) == 60 and aligner.next_interval(1500, 0.0, 1.0) == 1800


@pytest.mark.parametrize("channels", [8, 16])
def test_held_through_the_warm_up(channels):
    rows, count = align.run(channels=channels, minutes=60, limit=1.0)
    assert max(r[2] for r in rows[1:]) < 1.0, "a channel left the 1 degree limit"
    assert count < 40, "calibrating all the time is not a solution"


def test_calibrating_once_is_not_enough_and_the_splitter_matters():
    once, _ = align.run(once=True)
    assert once[-1][2] > 2.0
    blind, _ = align.run(tree_known=False)
    assert min(r[2] for r in blind[1:]) > 2.0


def test_bit_true_channels_agree():
    """The same solution through the hardware's integers: 16-bit samples, 18-bit taps."""
    b = align.Bench(8)
    b.calibrate(0.0)
    y = b.r.capture(b.x)
    out = []
    for i in range(8):
        s = np.roll(y[i], b.shifts[i])
        xi, xq = (np.rint(np.tile(v, 2) * 32767).astype(int) for v in (s.real, s.imag))
        yi, yq = fd.cfir(xi, xq, *b.taps[i])
        out.append((yi + 1j * yq)[align.N:])
    a = rx.tones(np.array(out), b.f)
    assert np.abs(rx.phase(a / a[0])).max() < 0.15
    assert np.abs(rx.db(a / a[0])).max() < 0.02


@pytest.mark.parametrize("hdl", c210lab.hdls())
def test_hdl(hdl):
    c210lab.run(__file__, hdl, ["../frac-delay/rtl/cfir", "chan_align"], "chan_align", "tb_chan_align",
                parameters={"N_CH": 4})
