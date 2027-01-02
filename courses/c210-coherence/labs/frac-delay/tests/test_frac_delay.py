# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import c210lab  # noqa: E402
import fd  # noqa: E402


@pytest.mark.parametrize("hdl", c210lab.hdls())
def test_cfir(hdl):
    c210lab.run(__file__, hdl, ["cfir"], "cfir", "tb_cfir", parameters={"NT": 16})


@pytest.mark.parametrize("hdl", c210lab.hdls())
def test_farrow(hdl):
    c210lab.run(__file__, hdl, ["farrow_pkg", "farrow_branches", "farrow_horner", "farrow"], "farrow", "tb_farrow")


def test_designs_meet_their_numbers():
    want = fd.delay_response(0.5)
    assert fd.worst_error_db(fd.fit_taps(want, 16, 0.33), want, 0.33) < -77
    assert fd.worst_error_db(fd.sinc_taps(0.5, 16, 8.5), want, 0.33) < -60
    assert -30 < fd.worst_error_db(fd.lagrange_taps(0.5, 16), want, 0.33) < -28


def test_a_delayed_tone_has_the_right_phase():
    n, k = 512, 97
    t = np.arange(n)
    x = np.rint(20000 * np.cos(2 * np.pi * k * t / n)).astype(int)
    y = fd.farrow(np.concatenate([x, x]), int(0.25 * 2**16), fd.FARROW_COEFS)[n:]
    turn = np.angle(np.fft.fft(y)[k] / np.fft.fft(x)[k])
    want = -2 * np.pi * k / n * (fd.FARROW_N // 2 + 0.25)
    assert np.degrees(np.angle(np.exp(1j * (turn - want)))) == pytest.approx(0, abs=0.1)


def test_hdl_coefficients_are_the_ones_the_model_uses():
    text = "".join((LAB / "rtl" / "farrow_pkg.vhd").read_text().split())
    for row in fd.FARROW_COEFS:
        assert "(" + ",".join(str(int(v)) for v in row) + ")" in text
