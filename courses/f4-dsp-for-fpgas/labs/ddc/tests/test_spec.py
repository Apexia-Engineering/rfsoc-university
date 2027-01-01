# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 capstone: the model meets its specification. Python only, no simulator.

The coefficients are checked to one unit, because another SciPy or LAPACK version may round one
differently. The committed file is the definition.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ddc_model as m  # noqa: E402
import make_mem  # noqa: E402
import report  # noqa: E402


def chain_db(f_mhz: np.ndarray) -> np.ndarray:
    h = m.read_mem("fir_coefs.mem", m.COEF_W)
    h = np.concatenate([h, h[-2::-1]]) / 2.0 ** (m.COEF_W - 1)
    f = np.abs(f_mhz)
    return 20 * np.log10(make_mem.response(h, f, make_mem.FS_FIR) * make_mem.cic_response(f) + 1e-12)


def test_tables_are_what_make_mem_makes() -> None:
    i = np.arange(1024)
    assert np.array_equal(m.read_mem("sine_quarter.mem", 18), np.rint(131071 * np.sin(2 * np.pi * (i + 0.5) / 4096)))
    fresh = np.rint(make_mem.design() * 2**17).astype(np.int64)[:16]
    assert np.abs(m.read_mem("fir_coefs.mem", 18) - fresh).max() <= 1


def test_passband_and_aliases() -> None:
    band = np.linspace(-make_mem.F_PASS, make_mem.F_PASS, 501)
    assert np.abs(chain_db(band)).max() <= 0.1
    assert max(chain_db(band + k * 19.2).max() for k in range(-8, 8) if k) <= -70


def test_level_and_spurs() -> None:
    lo = 70.123e6
    _, level, _, spur = report.peak_and_spur(*report.run(-1.0, lo + 427 * report.FS_OUT / report.N, lo))
    assert abs(level - (-1.0 - 6.02)) < 0.1
    assert spur - level < -70


def test_worst_tuning_word_is_the_documented_exception() -> None:
    """12 phase bits give -6.02 x 12 + 3.92 = -68.3 dBc when only one of the cut bits is in use."""
    _, leak = report.worst_word()
    assert abs(leak - (-20 * np.log10(2) * 12 + 20 * np.log10(np.pi / 2))) < 0.2
