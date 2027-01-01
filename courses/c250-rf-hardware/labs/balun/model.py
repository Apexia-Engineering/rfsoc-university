#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A differential converter input with a balun in front, in the time domain. Needs NumPy.

The two halves of the input each bend a little: y = v + a2 v^2. The converter takes the difference, so
equal and opposite drive cancels the v^2 terms, and anything else leaves a second harmonic. This model
knows nothing about the formula you derive in the lesson. It samples, subtracts and looks at an FFT.

    python3 model.py                         write data/narrow.s3p and data/wide.s3p
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import touchstone as ts  # noqa: E402


def hd2_dbc(amp_db, phase_deg, hd2_single=-35.0, mismatch=0.0, flip=False, n=4096, cycles=211):
    """Second harmonic in dBc at 1 V peak differential drive.

    amp_db, phase_deg   imbalance of the balun: the second leg against a perfect mirror of the first
    hd2_single          second harmonic one side alone would make, in dBc
    mismatch            how much more the second side of the converter bends than the first (0.1 = 10 %)
    flip                swap the two balun legs at the converter's pins
    """
    w = 2 * np.pi * cycles * np.arange(n) / n
    first = 0.5 * np.cos(w)
    second = -0.5 * 10 ** (amp_db / 20) * np.cos(w + np.deg2rad(phase_deg))
    p, m = (second, first) if flip else (first, second)
    a2 = 4 * 10 ** (hd2_single / 20)        # one side sees 0.5 V peak: HD2 = a2 * 0.5 / 2
    y = (p + a2 * p ** 2) - (m + a2 * (1 + mismatch) * m ** 2)
    spec = np.abs(np.fft.rfft(y))
    return 20 * np.log10(spec[2 * cycles] / spec[cycles] + 1e-12)


def make(f, loss_db, amp_db, phase_deg, rl_db):
    """A three-port matrix: port 1 single-ended, ports 2 and 3 the two legs."""
    amp_db, phase_deg, loss_db = (np.broadcast_to(x, f.shape) for x in (amp_db, phase_deg, loss_db))
    carrier = 10 ** (-loss_db / 20) / np.sqrt(2) * np.exp(-2j * np.pi * f * 60e-12)
    g, half = 10 ** (amp_db / 40), np.deg2rad(phase_deg) / 2
    s = np.zeros((len(f), 3, 3), complex)
    s[:, 1, 0] = s[:, 0, 1] = carrier / g * np.exp(-1j * half)
    s[:, 2, 0] = s[:, 0, 2] = -carrier * g * np.exp(1j * half)
    s[:, 0, 0] = 10 ** (-rl_db / 20) * np.exp(-2j * np.pi * f * 80e-12)
    s[:, 1, 1] = s[:, 2, 2] = 0.5 * np.exp(-2j * np.pi * f * 20e-12)
    s[:, 1, 2] = s[:, 2, 1] = 0.45 * np.exp(-2j * np.pi * f * 20e-12)
    return ts.Network(f, s)


def main():
    note = ("SPDX-FileCopyrightText: 2026 Apexia LLC", "SPDX-License-Identifier: MIT",
            "Synthetic data from courses/c250-rf-hardware/labs/balun/model.py, not a product",
            "Port 1 is the 50 ohm side, ports 2 and 3 are the two legs")
    f = np.arange(500e6, 7000.1e6, 50e6)
    x = (f / 1e9 - 2.35) / 0.75                     # -1 to +1 over 1.6 to 3.1 GHz
    (HERE / "data").mkdir(exist_ok=True)
    ts.write(HERE / "data" / "narrow.s3p", make(f, 0.7 + 0.15 * np.abs(x) ** 3, 0.15 + 0.35 * x, 1.2 + 0.9 * x ** 2, 15), "DB", note)
    g = f / 1e9
    ts.write(HERE / "data" / "wide.s3p", make(f, 1.2 + 0.12 * g, 0.3 + 0.2 * g, 5 + 1.6 * g, 12), "DB", note)


if __name__ == "__main__":
    main()
