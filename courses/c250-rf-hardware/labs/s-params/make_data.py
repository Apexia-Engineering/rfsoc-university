#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the synthetic Touchstone files in data/: python3 make_data.py

They come from circuit equations plus a little seeded noise, not from an instrument and not from
any manufacturer. Each one has something for you to find.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import networks as nw  # noqa: E402
import touchstone as ts  # noqa: E402

NOTE = ("SPDX-FileCopyrightText: 2026 Apexia LLC", "SPDX-License-Identifier: MIT",
        "Synthetic data from courses/c250-rf-hardware/labs/s-params/make_data.py")


def noisy(s, rng, level=3e-4):
    return s + level * (rng.standard_normal(s.shape) + 1j * rng.standard_normal(s.shape))


def main():
    rng = np.random.default_rng(250)
    out = HERE / "data"
    out.mkdir(exist_ok=True)
    f = np.arange(1000e6, 6000.1e6, 25e6)

    launch = nw.line(f, 50, 0.008, 3.0, 3.0)
    flt = nw.to_s(nw.chain(launch, nw.bandpass(f, 3.3e9, 4.2e9, order=5, q=200), launch))
    ts.write(out / "bandpass.s2p", ts.Network(f, noisy(flt, rng)), "DB", NOTE + ("A 3300 to 4200 MHz band-pass filter",))

    # A short adapter. The analyzer was calibrated cold and drifted by 0.25 dB before this sweep.
    adapter = nw.to_s(nw.line(f, 51.5, 0.02, 2.1, 2.5))
    drift = adapter.copy()
    drift[:, 0, 1] *= 10 ** (0.25 / 20)
    drift[:, 1, 0] *= 10 ** (0.25 / 20)
    ts.write(out / "adapter.s2p", ts.Network(f, noisy(drift, rng, 1e-4)), "MA", NOTE + ("An SMA to SMA adapter, 20 mm long",))

    # An amplifier: gain falls slowly with frequency, hardly anything comes back.
    amp = np.zeros_like(flt)
    amp[:, 1, 0] = 10 ** ((15.6 - 0.25 * f / 1e9) / 20) * np.exp(-2j * np.pi * f * 90e-12)
    amp[:, 0, 1] = 10 ** (-24 / 20) * np.exp(-2j * np.pi * f * 90e-12)
    amp[:, 0, 0] = 10 ** (-18 / 20) * np.exp(-2j * np.pi * f * 60e-12)
    amp[:, 1, 1] = 10 ** (-15 / 20) * np.exp(-2j * np.pi * f * 50e-12)
    ts.write(out / "amplifier.s2p", ts.Network(f, noisy(amp, rng)), "RI", NOTE + ("A 15 dB amplifier with power applied",))


if __name__ == "__main__":
    main()
