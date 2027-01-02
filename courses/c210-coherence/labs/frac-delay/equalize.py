#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One channel with a delay, a tilt and a phase, corrected three ways (simulated).

    python3 equalize.py

Prints how well each correction makes the channel equal to a perfect one between 1800 and 2200 MHz:
a single complex multiplier, a fractional delay with a multiplier, and 16 fitted complex taps. The
last one is then run through the bit-true model of rtl/cfir.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import fd  # noqa: E402
import rx  # noqa: E402

DELAY_PS, TILT_DB, GAIN_DB, PHASE_DEG = 300.0, 1.0, -0.6, 41.0
EDGE = 200.0 / rx.FS                                  # 0.326 of the sample rate


def channel(nu):
    """Response of the channel at baseband frequency nu (cycles per sample), around 2000 MHz."""
    f = nu * rx.FS
    level = GAIN_DB + TILT_DB * f / 400.0
    return 10 ** (level / 20) * np.exp(1j * np.radians(PHASE_DEG) - 2j * np.pi * f * DELAY_PS * 1e-6)


def worst(h, points=401):
    """Worst phase (deg), gain (dB) and total error (dB) of taps h after the channel, over the band."""
    nu = np.linspace(-EDGE, EDGE, points)
    total = fd.response(h, nu) * channel(nu) * np.exp(2j * np.pi * nu * (len(h) // 2))
    return (np.abs(rx.phase(total)).max(), np.abs(rx.db(total)).max(), rx.db(np.abs(total - 1).max()))


def corrections():
    one = np.zeros(16, dtype=complex)
    one[8] = 1 / channel(0.0)
    delay_samples = DELAY_PS * 1e-6 * rx.FS
    fraction = fd.fit_taps(fd.delay_response(-delay_samples), 16, 0.33) / channel(0.0)
    full = fd.fit_taps(lambda nu: 1 / channel(nu), 16, 0.33)
    return [("one complex multiplier", one), ("fractional delay and multiplier", fraction),
            ("16 complex taps, fitted", full)]


def main():
    print(f"channel: {DELAY_PS:g} ps = {DELAY_PS * 1e-6 * rx.FS:.3f} samples, {TILT_DB:g} dB tilt, "
          f"{GAIN_DB:g} dB, {PHASE_DEG:g} deg; 1800 to 2200 MHz (simulated)")
    print(f"{'':34s}{'worst phase':>12s}{'worst gain':>13s}{'total error':>13s}")
    unit = np.zeros(16, dtype=complex)
    unit[8] = 1
    for name, h in [("nothing", unit), *corrections()]:
        p, g, e = worst(h)
        print(f"{name:34s}{p:8.2f} deg{g:10.3f} dB{e:10.1f} dB")
    taps = fd.quantize(corrections()[2][1])
    p, g, e = worst((taps[0] + 1j * taps[1]) / 2**fd.COEF_F)
    print(f"{'the same taps in 18 bits':34s}{p:8.2f} deg{g:10.3f} dB{e:10.1f} dB")

    # and through the hardware's arithmetic: nine tones, 16-bit samples
    n = 2048
    x, f = rx.comb(np.linspace(1800, 2200, 9), n, level_dbfs=-24)
    seen = np.fft.ifft(np.fft.fft(x) * channel(np.fft.fftfreq(n)))
    xi, xq = (np.rint(v * 32767).astype(int) for v in (seen.real, seen.imag))
    yi, yq = fd.cfir(np.tile(xi, 2), np.tile(xq, 2), *taps)            # the second period is settled
    y = (yi[n:] + 1j * yq[n:]) / 32767
    nu = rx.bins(f, n)[0] / n
    err = rx.tones(y, f) * np.exp(2j * np.pi * nu * 8) / rx.tones(x, f)
    print(f"bit-true, nine tones:  worst phase {np.abs(rx.phase(err)).max():.3f} deg, worst gain {np.abs(rx.db(err)).max():.3f} dB")


if __name__ == "__main__":
    main()
