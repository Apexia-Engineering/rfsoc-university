# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 10: the channelizer kernel against NumPy, bit for bit, and against what it is for."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import hlslab  # noqa: E402
import measure  # noqa: E402
import model  # noqa: E402


def test_prototype_header_is_the_model() -> None:
    header = hlslab.source(LAB, "prototype.h").read_text()
    assert header == model.taps_header(), "run `python3 model.py --taps src/prototype.h`"


def test_the_model_is_a_filter_mixer_and_decimator() -> None:
    """Channel k by the slow road: shift it to 0 Hz, low-pass, keep every 16th sample."""
    i, q = model.tone(59.5, 0.5, 16 * 64, noise=0.1)
    x, h = (i + 1j * q) / 2**15, model.prototype() / 2**17 / model.M
    fast = model.channelize(i, q) / 2**22
    for k in (0, 3, 13):
        shifted = x * np.exp(-2j * np.pi * k * np.arange(len(x)) / model.M)
        slow = np.convolve(shifted, h)[model.M - 1 : len(x) : model.M]
        turn = np.exp(2j * np.pi * k * (model.M - 1) / model.M)   # the samples of a frame count from its start
        assert np.abs(fast[:, k] - slow * turn).max() < 2e-6 or np.abs(fast[:, k] - slow / turn).max() < 2e-6


# ---- your part: filters.h
@pytest.mark.parametrize("k", [3, 8, 13])
def test_channels_are_where_they_belong(k: int) -> None:
    s = measure.levels(measure.kernel(*model.tone(model.centre_mhz(k) + 1.9, 0.5, 16 * 128)))
    got = int(np.argmax(s))
    assert got == k, (
        f"a tone in channel {k} ({k:04b}) came out as channel {got} ({got:04b}): "
        "compare the two in binary")
    others = np.delete(s, k).max() - s[k]
    assert others < -75, (
        f"the tone is in channel {k}, but another channel shows it only {-others:.1f} dB lower. The prototype "
        "filter stops 80 dB, so the samples and the taps do not meet in the right order")


def test_bit_exact(tmp_path: Path) -> None:
    rng = np.random.default_rng(10)
    i, q = rng.integers(-2**15, 2**15, (2, 16 * 256))
    i[1000:1400], q[1000:1400] = 2**15 - 1, -2**15          # the largest steady corner
    model.write_vectors(tmp_path, i, q)
    done = measure.program()(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
