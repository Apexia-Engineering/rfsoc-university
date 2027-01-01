#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A simulated telescope looking at cold hydrogen, and the observation that finds it.

    python3 telescope.py                  on the source, off the source, calibrate, find the line
    python3 telescope.py --lo-shift 300   the same with the local oscillator moved by 300 kHz
    python3 telescope.py --carrier        with a strong carrier in the band
    python3 telescope.py --carrier --fft  with the carrier and without the polyphase filter
    python3 telescope.py --spectra 1500   observe for a shorter time

Samples are complex, 2.4 MSPS, centred on the local oscillator (LO). Everything in the sky and the
receiver is Gaussian noise of a chosen power spectrum, in kelvin. The line, the system temperature and
the shape of the receiver are choices, not measurements.
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import e2lab  # noqa: E402

os.environ.setdefault("E2_SRC", "work")

FS, N, TAPS = 2.4, 512, 4                   # MSPS, channels, taps
LO = 1420.0                                 # MHz
TSYS = 60.0                                 # K
LINE = dict(peak=2.5, centre=20.0, width=15.0)   # K, km/s, km/s full width at half maximum
BIRDIE = (0.7125, 30.0)                     # MHz from the LO, K in its channel: made inside the receiver
CARRIER = (LO - 148.47 * FS / N, 50.0)      # MHz on the sky, dB above the noise of one channel
FADE = 0.8                                  # the carrier's power off the source, compared with on it
BLOCK = 2 ** 18


def line_kelvin(v):
    return LINE["peak"] * np.exp(-4 * np.log(2) * ((v - LINE["centre"]) / LINE["width"]) ** 2)


def receiver_gain(f):
    """Power gain against offset from the LO: a filter that falls at the edges, with a ripple."""
    return (1 + 0.15 * np.cos(2 * np.pi * f / 0.9 + 0.5) + 0.25 * f) / (1 + (f / 1.05) ** 16)


def samples(source, lo, rng, carrier=False):
    """One block of samples. Noise is shaped in the frequency domain, so each block stands alone."""
    import spectrometer as s
    f = np.fft.fftfreq(BLOCK, 1 / FS)
    t = TSYS + (line_kelvin(s.velocity_kms(lo + f)) if source else 0)
    a = np.sqrt(t * receiver_gain(f) / 2).astype(np.float32)
    z = rng.standard_normal(2 * BLOCK, dtype=np.float32).view(np.complex64) * a
    x = np.fft.ifft(z) * np.sqrt(BLOCK)
    i = np.arange(BLOCK)
    enbw = 0.8 / N                                     # of one channel, as a fraction of fs
    x += np.sqrt(BIRDIE[1] * enbw) * np.exp(2j * np.pi * (BIRDIE[0] / FS * i + rng.random()))
    if carrier:
        level = TSYS * enbw * 10 ** (CARRIER[1] / 10) * (1 if source else FADE)
        x += np.sqrt(level) * np.exp(2j * np.pi * ((CARRIER[0] - lo) / FS * i + rng.random()))
    return x


def observe(source, lo, spectra, seed, window, carrier=False):
    """Mean power spectrum of about `spectra` spectra, scaled so that flat noise of 1 K reads 1."""
    import spectrometer as s
    rng = np.random.default_rng(seed)
    total, count = np.zeros(N), 0
    while count < spectra:
        p, k = s.accumulate(samples(source, lo, rng, carrier), window, N)
        total, count = total + p, count + k
    return total / count / np.sum(window ** 2), count


def find_line(v, t, limit=150.0):
    """(peak K, its error, centre km/s, noise per channel K): slide a line of known width along.

    A straight baseline is taken out first, and the line's own channels are left out of it.
    """
    use = np.abs(v) < limit
    v, t = v[use], t[use]
    best = None
    for centre in np.arange(-100, 100.1, 0.5):
        k = np.exp(-4 * np.log(2) * ((v - centre) / LINE["width"]) ** 2)
        flat = np.abs(v - centre) > 1.5 * LINE["width"]
        mad = np.median(np.abs(t[flat] - np.median(t[flat])))
        flat &= np.abs(t - np.median(t[flat])) < 6 * 1.4826 * mad             # leave out narrow spikes
        d = t - np.polyval(np.polyfit(v[flat], t[flat], 1), v)
        rms = np.std(d[flat])
        peak, error = np.sum(k * d) / np.sum(k ** 2), rms / np.sqrt(np.sum(k ** 2))
        if best is None or peak / error > best[0] / best[1]:
            best = (peak, error, centre, rms)
    return best


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spectra", type=int, default=12000)
    ap.add_argument("--lo-shift", type=float, default=0.0, metavar="KHZ")
    ap.add_argument("--carrier", action="store_true")
    ap.add_argument("--fft", action="store_true", help="one tap and no window: a plain FFT")
    a = ap.parse_args()
    s = e2lab.load(__file__.replace("telescope.py", "tests/x"), "spectrometer")
    w = np.ones(N) if a.fft else s.prototype(N, TAPS)
    lo = LO + a.lo_shift / 1000
    on, k = observe(True, lo, a.spectra, 1, w, a.carrier)
    off, _ = observe(False, lo, a.spectra, 2, w, a.carrier)
    f = s.sky_frequency(N, FS, lo)
    v, t = s.velocity_kms(f), s.calibrate(on, off, TSYS)
    print(f"LO {lo:.3f} MHz, {N} channels of {1e3 * FS / N:.4f} kHz or {s.C_KMS * FS / N / s.F_HI:.2f} km/s, "
          f"{k} spectra on and off, {k * N / FS / 1e6:.1f} s each (simulated)")
    spike = on / np.convolve(on, np.ones(31) / 31, "same")
    spike[np.abs(f - lo) > 0.4 * FS] = 0
    c = int(np.argmax(spike))
    print(f"strongest spike in the raw spectrum: channel {c - N // 2:+d} from the LO, {f[c]:.4f} MHz")
    peak, error, centre, rms = find_line(v, t)
    print(f"noise per channel {rms:.2f} K, radiometer equation {TSYS * np.sqrt(2 / k):.2f} K")
    print(f"best line: {peak:.2f} +- {error:.2f} K at {centre:+.1f} km/s    "
          f"(put in: {LINE['peak']} K at {LINE['centre']:+.1f} km/s)")


if __name__ == "__main__":
    main()
