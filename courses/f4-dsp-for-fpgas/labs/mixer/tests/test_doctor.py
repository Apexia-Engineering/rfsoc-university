# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 7: diagnose() on faults it has not seen, and the image rejection formula."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import iq  # noqa: E402

FOLDER = LAB / "solution" if os.environ.get("F4_SRC") == "solution" else LAB
_spec = importlib.util.spec_from_file_location("doctor_under_test", FOLDER / "doctor.py")
doctor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(doctor)

TONES = [f for f, _ in iq.TONES]
CASES = {
    "healthy": [lambda x: x, lambda x: x + 0.03],
    "mirrored": [iq.FAULTS["swap"], iq.FAULTS["negate-q"], lambda x: iq.imbalance(np.conj(x), 0.3, -2)],
    "imbalance": [lambda x: iq.imbalance(x, 0.5, 3), lambda x: iq.imbalance(x, -0.2, 0), lambda x: iq.imbalance(x, 0, 1.5)],
    "timing": [iq.FAULTS["late-q"], lambda x: np.roll(x.real, 1) + 1j * x.imag],
    "real-only": [iq.FAULTS["dead-q"]],
}


@pytest.mark.parametrize("name,k", [(n, k) for n, fs in CASES.items() for k in range(len(fs))])
def test_diagnose(name: str, k: int) -> None:
    for seed in (1, 2):
        got = doctor.diagnose(CASES[name][k](iq.healthy(seed=seed)), TONES)
        assert got == name, f"case {k} of '{name}' was called '{got}'"


@pytest.mark.parametrize("gain,phase", [(0.1, 1.0), (0.5, 3.0), (0.0, 11.7), (1.0, 0.0)])
def test_formula_matches_spectrum(gain: float, phase: float) -> None:
    x = iq.imbalance(iq.rotate(30e6), gain, phase)
    measured = iq.level_at(x, 30e6) - iq.level_at(x, -30e6)
    assert measured == pytest.approx(iq.image_rejection_db(gain, phase), abs=0.01)
