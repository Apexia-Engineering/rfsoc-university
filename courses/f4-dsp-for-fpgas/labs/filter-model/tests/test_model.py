# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 8: fir() in fir_model.py against the frozen vectors, and the vectors against their recipe."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import design_fir as d  # noqa: E402

FOLDER = LAB / "solution" if os.environ.get("F4_SRC") == "solution" else LAB
_spec = importlib.util.spec_from_file_location("model_under_test", FOLDER / "fir_model.py")
model = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(model)


def load() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    half = d.from_hex(d.VECTORS / "coefs.mem", d.COEF_W)
    return d.from_hex(d.VECTORS / "stim.mem", d.X_W), np.concatenate([half, half[-2::-1]]), d.from_hex(d.VECTORS / "expected.mem", d.Y_W)


def test_design_meets_the_spec() -> None:
    _, h, _ = load()
    lo, hi, stop = d.measure(h / 2.0**d.COEF_FRAC)
    assert -d.RIPPLE_DB <= lo and hi <= d.RIPPLE_DB and stop <= -d.STOP_DB


def test_vectors_are_frozen() -> None:
    """The stimulus and the expected output follow from the committed coefficients, byte for byte.

    The coefficients themselves are only checked to one unit: another SciPy version may round one
    differently. That is why they are committed and not recomputed.
    """
    x, h, want = load()
    assert np.abs(h - d.quantize(d.design(), d.COEF_W, d.COEF_FRAC)).max() <= 1, "the committed coefficients are another design"
    assert np.array_equal(x, d.stimulus(h)), "stim.mem is not what design_fir.py makes"
    assert np.array_equal(want, d.reference(x, h)), "expected.mem is not what reference() gives"


def test_model_is_bit_true() -> None:
    x, h, want = load()
    got = np.asarray(model.fir(x, h, d.SHIFT, d.Y_W))
    assert got.shape == want.shape, f"{got.shape} outputs, expected {want.shape}"
    bad = np.flatnonzero(got != want)
    assert not len(bad), (
        f"{len(bad)} of {len(want)} outputs differ, the largest by {np.abs(got.astype(np.int64) - want).max()}; "
        f"the first is output {bad[0]}: got {got[bad[0]]}, expected {want[bad[0]]}"
    )
