# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 1: the numbers the lesson prints, and fx.py itself."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fx  # noqa: E402
import wordlength as wl  # noqa: E402


def test_snr_follows_the_rule() -> None:
    for bits, ideal, full, low in wl.snr_table():
        assert full == pytest.approx(ideal, abs=0.05)
        assert low == pytest.approx(ideal - 20, abs=0.6)


def test_rounding_bias() -> None:
    bias = {mode: mean for mode, mean, _, _ in wl.bias_table()}
    assert bias["trunc"] == pytest.approx(-(1 - 2**-4) / 2, abs=0.005)
    assert bias["half_up"] == pytest.approx(2**-4 / 2, abs=0.005)
    assert abs(bias["half_even"]) < 0.001


def test_wrapping_is_far_worse_than_clipping() -> None:
    for db, wrapped, clipped in wl.clip_table():
        if db > 0:
            assert clipped > wrapped + 15
        else:
            assert clipped == wrapped


def test_fx_edges() -> None:
    assert fx.limits(16) == (-32768, 32767)
    assert int(fx.to_fix(1.0, 16, 15)) == 32767          # +1.0 does not fit in Q1.15
    assert int(fx.to_fix(-1.0, 16, 15)) == -32768
    assert int(fx.wrap(32768, 16)) == -32768
    halves = np.array([-3, -1, 1, 3])                    # -1.5, -0.5, 0.5, 1.5 steps
    assert list(fx.rshift(halves, 1, "trunc")) == [-2, -1, 0, 1]
    assert list(fx.rshift(halves, 1, "half_up")) == [-1, 0, 1, 2]
    assert list(fx.rshift(halves, 1, "half_even")) == [-2, 0, 0, 2]
