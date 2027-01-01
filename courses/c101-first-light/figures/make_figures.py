#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the figures of 101. Everything is simulated, from a fixed seed, so a rebuild changes nothing.

    python3 figures/make_figures.py

Writes the JSON files next to this script and prints the numbers the lessons quote.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "labs", "first-capture"))
import first_capture as fc  # noqa: E402

FS = 4915.2             # RF-ADC sample rate, MSPS
# AMD PG269, Gen 3 decimation filter FIR 1a, the one that decimates by 2. Half-band: the first half
# and the centre tap are given, and the taps add up to 2**17, which makes its gain 1.
FIR1A = [5, 0, -17, 0, 44, 0, -96, 0, 187, 0, -335, 0, 565, 0, -906, 0, 1401, 0, -2112, 0, 3145, 0,
         -4723, 0, 7415, 0, -13331, 0, 41526]
TAPS = np.array(FIR1A + [65536] + FIR1A[::-1], float) / 2**17


def save(name, data):
    with open(os.path.join(HERE, name + ".json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))
        f.write("\n")


def hold(y, k):
    """Keep the largest of every k points, so a narrow line is never thinned away."""
    return [round(float(v), 2) for v in y[:len(y) // k * k].reshape(-1, k).max(axis=1)]


def filter_db(offset_mhz):
    """Response of the decimate-by-2 filter at an offset from the ADC's NCO."""
    n = np.arange(len(TAPS))
    return 20 * np.log10(abs(np.sum(TAPS * np.exp(-2j * np.pi * offset_mhz / FS * n))))


def receive(tones, n, nsd_dbfs_hz=-154.0, seed=3):
    """The base overlay's receive path: real samples, mixer at -1228.8 MHz, filter, keep every second
    sample. `tones` are (MHz, amplitude as a fraction of full scale, phase). The noise density is
    DS926's typical figure for an idle dual tile."""
    rng = np.random.default_rng(seed)
    m = 2 * n + len(TAPS) - 1
    t = np.arange(m) / FS
    x = sum((a * np.cos(2 * np.pi * f * t + p) for f, a, p in tones), np.zeros(m))
    x = x + np.sqrt(0.5 * 10 ** (nsd_dbfs_hz / 10) * FS / 2 * 1e6) * rng.standard_normal(m)
    x = np.clip(np.round(x * 2**13), -2**13, 2**13 - 1) / 2**13             # 14 bits
    y = np.convolve(x * np.exp(-2j * np.pi * fc.NCO * t), TAPS, "valid")[::2][:n]
    return (np.round(y.real * 2**15) + 1j * np.round(y.imag * 2**15)) / 2**15


def mirror_line():
    n = 4096
    x = receive([(2400.0, 0.4, 0.3)], n)
    f, y = fc.freq_axis(n), fc.spectrum_dbfs(x)
    marks = []
    for near in (2400.0, 57.6):
        k = int(np.argmin(abs(f - near)))
        marks.append({"x": round(float(f[k]), 1), "y": round(float(y[k]), 1), "label": f"{f[k]:.1f} MHz"})
        print(f"line at {f[k]:7.1f} MHz  {y[k]:6.1f} dBFS")
    print(f"filter at +1171.2 MHz {filter_db(1171.2):.2f} dB, at 1286.4 MHz {filter_db(1286.4):.2f} dB, "
          f"at 983.04 MHz {filter_db(983.04):.3f} dB")
    print(f"average floor with that second line in it {fc.peak(x)[2]:.1f} dBFS, "
          f"with no tone {fc.peak(receive([], n))[2]:.1f} dBFS per bin")
    k = 4
    save("mirror-line", {"settings": "CF 1228.8 MHz · SPAN 2457.6 MHz · N 4096 · SIMULATED",
                         "x": {"label": "RF frequency (MHz)", "min": 0, "max": 2457.6},
                         "y": {"label": "dBFS per bin", "min": -110, "max": 0}, "marks": marks,
                         "series": [{"x0": round(float(f[0]) + 0.9, 3), "dx": k * fc.FS_OUT / n, "y": hold(y, k)}]})


def zero_padding():
    def spec(x, n_fft):
        w = fc.blackman_harris(len(x))
        s = np.fft.fftshift(np.fft.fft(x * w, n_fft)) / w.sum()
        return 20 * np.log10(np.abs(s) + 1e-15)

    series = []
    for x, n_fft, label, style in (
            (fc.simulate(1000.0, n=4096), 4096, "A: 4096 samples", "points"),
            (fc.simulate(1000.0, n=4096), 32768, "B: 32768-point FFT", "line"),
            (fc.simulate(1000.0, n=32768), 32768, "C: 32768-point FFT", "line")):
        f, y = fc.freq_axis(n_fft), spec(x, n_fft)
        far = abs(f - 1000) > 6
        print(f"{label:22s} peak {f[y.argmax()]:8.3f} MHz {y.max():6.1f} dBFS  "
              f"floor {10 * np.log10(np.mean(10 ** (y[far] / 10))):6.1f} dBFS per bin")
        near = abs(f - 1000) <= 6
        series.append({"name": label, "x": [round(float(v), 3) for v in f[near]],
                       "y": [round(float(v), 1) for v in y[near]], "style": style})
    save("zero-padding", {"settings": "CF 1000 MHz · SPAN 12 MHz · SIMULATED",
                          "x": {"label": "RF frequency (MHz)", "min": 994, "max": 1006},
                          "y": {"label": "dBFS per bin", "min": -130, "max": 0}, "series": series})


if __name__ == "__main__":
    mirror_line()
    zero_padding()
