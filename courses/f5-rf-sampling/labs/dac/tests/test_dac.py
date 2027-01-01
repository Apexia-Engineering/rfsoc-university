# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the DAC model: the drawn waveform against the formulas, and the lesson's numbers."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import dac  # noqa: E402

FS = 4915.2


def test_nrz_landmarks():
    assert dac.nrz_db(FS / 2) == pytest.approx(-3.92, abs=0.01)
    assert dac.nrz_db(1800) == pytest.approx(-2.01, abs=0.01)
    assert dac.nrz_db(FS) < -200


def test_mix_mode_landmarks():
    assert dac.mix_db(FS / 2) == pytest.approx(-3.92, abs=0.01)     # the two modes cross at fs/2
    assert dac.mix_db(FS) == pytest.approx(-3.92, abs=0.01)
    assert max(dac.mix_db(f) for f in range(2458, 4915, 5)) == pytest.approx(-2.80, abs=0.02)


@pytest.mark.parametrize("f", [300.0, 1000.0, 1800.0, 2300.0])
@pytest.mark.parametrize("mode", ["nrz", "mix"])
def test_drawn_steps_agree_with_the_formula(f, mode):
    formula = dac.mix_db if mode == "mix" else dac.nrz_db
    for line, level in dac.simulate(f, mode).items():
        assert level == pytest.approx(formula(line), abs=0.02)


@pytest.mark.parametrize("f", [300.0, 1000.0, 1800.0])
def test_first_image_is_the_ratio_of_the_frequencies(f):
    import math
    assert dac.nrz_db(FS - f) - dac.nrz_db(f) == pytest.approx(20 * math.log10(f / (FS - f)), abs=1e-6)


def test_inverse_sinc_flattens_to_89_percent_of_nyquist():
    # PG269: under 0.05 dB of ripple either way. The coefficients alone give that.
    flat = [dac.nrz_db(f) + dac.inverse_sinc_db(f) for f in range(0, int(0.89 * FS / 2), 10)]
    assert max(flat) - min(flat) < 0.1 + 1e-6
    assert dac.inverse_sinc_db(0) == pytest.approx(0.0)
    assert dac.inverse_sinc_db(0.4 * FS) == pytest.approx(2.42, abs=0.05)


def test_lines():
    assert dac.output_lines(1000, FS) == pytest.approx([1000, 3915.2, 5915.2, 8830.4])


def test_cli(capsys):
    assert dac.main(["1800"]) == 0
    assert "3115.2" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        dac.main(["3000"])
