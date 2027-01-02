#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Measure the bit-true DDC model the way you would measure an instrument. Simulated, no hardware.

    python3 report.py

The HDL matches the model bit for bit, so these numbers are the HDL's numbers too.
"""
from __future__ import annotations

import numpy as np

import ddc_model as m
import make_mem

N = 4096            # complex output samples per measurement
SETTLE = 32         # outputs to throw away while the filters fill
FS_OUT = m.FS / m.DECIM


def run(x_dbfs: float, f_rf: float, f_lo: float) -> tuple[np.ndarray, np.ndarray]:
    """Spectrum of the output for a real tone: (MHz, dBFS). Blackman-Harris window, tone on a bin."""
    z = m.output(m.tone(f_rf, (N + SETTLE) * m.DECIM, x_dbfs), m.phase_inc(f_lo))[SETTLE:]
    k = np.arange(N)
    w = 0.35875 - 0.48829 * np.cos(2 * np.pi * k / N) + 0.14128 * np.cos(4 * np.pi * k / N) - 0.01168 * np.cos(6 * np.pi * k / N)
    s = np.abs(np.fft.fftshift(np.fft.fft(z * w))) / w.sum()
    return np.fft.fftshift(np.fft.fftfreq(N, 1e6 / FS_OUT)), 20 * np.log10(s + 1e-9)


def peak_and_spur(f: np.ndarray, d: np.ndarray) -> tuple[float, float, float, float]:
    p = int(d.argmax())
    rest = d.copy()
    rest[max(0, p - 6) : p + 7] = -300
    s = int(rest.argmax())
    return f[p], d[p], f[s], d[s]


def worst_word(lo: float = 70.0125e6) -> tuple[float, float]:
    """(tone in MHz, its level in the output against a tone at the LO, in dBc) at a worst-case tuning word.

    This LO is halfway between two steps of the sine table, so only one of the cut phase bits is ever
    in use, and the oscillator's whole phase error sits in one line, half the sample rate from the LO.
    """
    f_rf = m.FS / 2 - lo + 427 * FS_OUT / N
    _, d = run(-1.0, f_rf, lo)
    return f_rf / 1e6, float(d.max() - (-1.0 - 20 * np.log10(2)))


def main() -> None:
    bin_hz = FS_OUT / N                                  # 4.6875 kHz
    lo = 70.123e6
    off = 427 * bin_hz                                   # about 2 MHz above the LO, on an output bin
    print(f"output {FS_OUT / 1e6:.1f} MSPS, {N} samples, bins {bin_hz / 1e3:.4f} kHz, LO {lo / 1e6:.3f} MHz")
    for level in (-1.0, -20.0, -60.0):
        fp, ap, fs, sp = peak_and_spur(*run(level, lo + off, lo))
        print(f"tone in {level:6.1f} dBFS  out {ap:7.2f} dBFS at {fp:+.4f} MHz  ({ap - level:+.2f} dB)  next line {sp:7.1f} dBFS, {sp - ap:6.1f} dBc, at {fs:+.3f} MHz")

    f_rf, leak = worst_word()
    print(f"LO 70.0125 MHz, a worst tuning word: a tone at {f_rf:.3f} MHz leaks into the output at {leak:.1f} dBc")

    rng = np.random.default_rng(11)
    x = np.rint(rng.normal(0, 0.1 * 2**15, (N + SETTLE) * m.DECIM)).astype(np.int64)
    z = m.output(x, m.phase_inc(lo))[SETTLE:]
    p_in, p_out = np.mean((x / 2**15) ** 2), np.mean(np.abs(z) ** 2)
    drop = 10 * np.log10(p_in / p_out)
    print(f"white noise in {10 * np.log10(p_in):.2f} dB, out {10 * np.log10(p_out):.2f} dB: {drop:.2f} dB less")
    print(f"a real tone loses {10 * np.log10(2):.2f} dB of power, so SNR improves by {drop - 10 * np.log10(2):.2f} dB")

    h = m.read_mem("fir_coefs.mem", m.COEF_W)
    h = np.concatenate([h, h[-2::-1]]) / 2.0 ** (m.COEF_W - 1)

    def chain(f: np.ndarray) -> np.ndarray:
        return 20 * np.log10(make_mem.response(h, np.abs(f), make_mem.FS_FIR) * make_mem.cic_response(np.abs(f)) + 1e-12)

    band = np.linspace(-make_mem.F_PASS, make_mem.F_PASS, 1001)
    print(f"passband {chain(band).min():+.3f} to {chain(band).max():+.3f} dB")
    worst = [(chain(band + k * FS_OUT / 1e6).max(), k) for k in range(-8, 8) if k]
    level, k = max(worst)
    print(f"worst alias {level:.1f} dB, from around {k * FS_OUT / 1e6:+.1f} MHz away from the LO")


if __name__ == "__main__":
    main()
