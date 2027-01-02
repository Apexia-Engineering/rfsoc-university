#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The numbers behind a correlator design.

    python3 theory.py --bits     what quantizing to a few bits costs, and where to set the level
    python3 theory.py --delay    what an uncorrected delay costs, in the band and in one FFT frame
    python3 theory.py --cost     multiplications per second, FX against XF
"""
import argparse
import math

import numpy as np

SQ2PI = math.sqrt(2 * math.pi)


def efficiency(levels, step):
    """Quantization efficiency of a uniform quantizer for weak correlations.

    `step` is the distance between thresholds in units of the input's rms. An even number of levels
    has outputs at half steps and a threshold at 0. An odd number has an output at 0.
    """
    out = np.arange(levels) - (levels - 1) / 2
    edges = (out[1:] - 0.5) * step
    below = np.array([0.0] + [0.5 * (1 + math.erf(e / math.sqrt(2))) for e in edges] + [1.0])
    density = np.array([0.0] + [math.exp(-e * e / 2) / SQ2PI for e in edges] + [0.0])
    xq = np.sum(out * (density[:-1] - density[1:]))       # E[x q(x)]
    qq = np.sum(out ** 2 * np.diff(below))                # E[q(x)^2]
    return xq ** 2 / qq


def best_step(levels):
    steps = np.linspace(0.005, 2.0, 3991)
    return steps[int(np.argmax([efficiency(levels, s) for s in steps]))]


def quantize(x, levels, step):
    """The same quantizer on data: integers (odd) or half-integers (even), clipped at the ends."""
    top = (levels - 1) / 2
    y = np.floor(x / step) + 0.5 if levels % 2 == 0 else np.round(x / step)
    return np.clip(y, -top, top)


def band_loss(bandwidth_hz, tau):
    """Coherence left when a flat band with sharp edges and a delay error tau is averaged into one number."""
    return np.abs(np.sinc(bandwidth_hz * tau))


def frame_loss(n, fs_hz, tau):
    """Coherence left in one channel of a plain FFT: two frames of n samples that share only part of the signal."""
    return np.maximum(0.0, 1 - np.abs(tau) * fs_hz / n)


def filter_loss(weights, shift):
    """The same for any filter bank: its weights against themselves, `shift` samples later."""
    return np.sum(weights[shift:] * weights[:len(weights) - shift]) / np.sum(weights ** 2)


def polyphase(n, taps=4):
    """The prototype filter of module 2, a sinc times a Hamming window."""
    return np.hamming(n * taps) * np.sinc((np.arange(n * taps) + 0.5) / n - taps / 2)


def fringe_hz(baseline_m, f_hz, dec_deg, ha_deg):
    """Turns per second of the visibility phase for an east-west baseline."""
    return baseline_m * f_hz / 299792458.0 * 7.2921159e-5 * math.cos(math.radians(dec_deg)) * math.cos(math.radians(ha_deg))


def baselines(antennas):
    return antennas * (antennas - 1) // 2


def fx_macs(antennas, bandwidth_hz, channels, taps=4):
    """Real multiplications per second of the F part and the X part, complex samples at `bandwidth_hz`.

    F: a polyphase filter with real taps (2 per tap) and a radix-2 FFT (4 real multiplications for each
    of N/2 log2 N butterflies). X: 4 per complex product, for every pair and every antenna with itself.
    """
    f = antennas * bandwidth_hz * (2 * taps + 2 * math.log2(channels))
    return f, 4 * bandwidth_hz * (baselines(antennas) + antennas)


def xf_macs(antennas, bandwidth_hz, channels):
    """Real multiplications per second of a lag correlator with as many lags as channels."""
    return 4 * bandwidth_hz * channels * (baselines(antennas) + antennas)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for o in ("bits", "delay", "cost"):
        ap.add_argument("--" + o, action="store_true")
    a = ap.parse_args()
    every = not (a.bits or a.delay or a.cost)
    if a.bits or every:
        print("bits  levels   best step   efficiency   extra time")
        for bits, levels in ((1, 2), (2, 4), (3, 8), (4, 16), (4, 15), (8, 256)):
            s = best_step(levels) if levels > 2 else 1.0
            e = efficiency(levels, s)
            print(f"{bits:4d}  {levels:6d}   {s:9.3f}   {e:10.4f}   {100 * (1 / e ** 2 - 1):8.1f} %")
        print("\n4 bits with 15 levels, output rms in steps against efficiency")
        for rms in (0.25, 0.5, 1, 2, 2.83, 4, 6, 10):
            print(f"  {rms:5.2f}   {efficiency(15, 1 / rms):.3f}")
    if a.delay or every:
        print("\ndelay error   1 GHz band   20 MHz band   ideal 480 kHz channel   FFT frame of 4096 at 1966.08 MSPS")
        for ps in (10, 100, 500, 1000, 10000, 100000):
            t = ps * 1e-12
            print(f"{ps:8d} ps   {band_loss(1e9, t):10.4f}   {band_loss(20e6, t):11.4f}   "
                  f"{band_loss(480e3, t):21.5f}   {frame_loss(4096, 1966.08e6, t):33.5f}")
        print(f"500 ns, or 983 samples: ideal channel {band_loss(480e3, 500e-9):.3f}, plain FFT {filter_loss(np.ones(4096), 983):.3f}, "
              f"4-tap polyphase filter {filter_loss(polyphase(4096), 983):.3f}")
    if a.cost or every:
        print("\ninputs   channels        F part        X part      FX total      XF total   XF / FX")
        for m, n in ((2, 2048), (8, 2048), (64, 4096), (256, 4096), (2048, 1024)):
            f, x = fx_macs(m, 1e9, n)
            xf = xf_macs(m, 1e9, n)
            print(f"{m:6d}   {n:8d}   {f:10.3g}/s  {x:10.3g}/s  {f + x:10.3g}/s  {xf:10.3g}/s   {xf / (f + x):7.0f}")


if __name__ == "__main__":
    main()
