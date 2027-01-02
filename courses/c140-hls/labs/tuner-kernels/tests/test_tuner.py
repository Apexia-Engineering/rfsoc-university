# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 8: the tuner kernels against NumPy, bit for bit, and their spectra against theory."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import hlslab  # noqa: E402
import measure  # noqa: E402
import tuner_model as model  # noqa: E402


def test_taps_header_is_the_model() -> None:
    header = hlslab.source(LAB, "taps.h").read_text()
    assert header == model.taps_header(), "run `python3 tuner_model.py --taps src/taps.h`"


# ---- given: the oscillator and the mixer. These pass from the start.
def test_oscillator_is_bit_exact() -> None:
    step = model.tuning_word(-71.3)
    got = measure.oscillator(step, 3000) * 2**16
    c, s = model.nco(step, 3000)
    assert np.array_equal(got.real, c) and np.array_equal(got.imag, s)


@pytest.mark.parametrize("bits, mhz, db", [(12, 13.37, -72.2), (12, 12.5, -70.6), (12, None, -68.3)])
def test_spurs_are_where_the_phase_bits_put_them(bits: int, mhz: float | None, db: float) -> None:
    step = measure.worst_word(bits) if mhz is None else model.tuning_word(mhz)
    assert measure.largest_spur(measure.oscillator(step, 4096, bits)) == pytest.approx(db, abs=0.3)


# ---- your part: fir.h
def test_an_impulse_comes_out_as_the_taps() -> None:
    i = np.zeros(80, np.int64)
    i[3] = 2**14                                            # 0.5, with the oscillator standing still at 1.0
    got = np.round(measure.kernel(i, 0 * i, 0).real * 2**16).astype(int)
    want = model.tuner(i, 0 * i, 0)[0]
    first = int(np.argmax(got != want))
    assert np.array_equal(got, want), (
        f"an impulse at sample 3 must come out as the 33 taps, halved. First difference at sample {first}: "
        f"got {got[first]}, expected {want[first]}. You have: {got[3:12].tolist()} ...")


def test_the_whole_tuner_is_bit_exact(tmp_path: Path) -> None:
    rng = np.random.default_rng(8)
    i, q = rng.integers(-2**15, 2**15, (2, 2500))           # noise over the whole range
    i[500:700], q[500:700] = 2**15 - 1, -2**15              # and the largest steady corner
    model.write_vectors(tmp_path, i, q, model.tuning_word(38.4))
    done = measure.program("tb_tuner.cpp", 12)(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr


def test_image() -> None:
    rows = measure.image()
    for lo, healthy, late in rows:
        assert healthy < -85
        assert late == pytest.approx(20 * np.log10(np.tan(np.pi * lo / model.FS)), abs=0.5)
