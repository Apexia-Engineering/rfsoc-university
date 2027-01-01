#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the S7 figures. Everything is simulated, from a fixed seed, so a rebuild changes nothing.

    python3 figures/make_figures.py

Writes the JSON files next to this script and prints the numbers the lessons quote.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "labs", "all-channels"))
import all_channels as ac  # noqa: E402

st = ac.st


def save(name, data):
    with open(os.path.join(HERE, name + ".json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))
        f.write("\n")


def hold(y, k):
    """Keep the largest of every k points, so a narrow line is never thinned away."""
    return [round(float(v), 2) for v in y[:len(y) // k * k].reshape(-1, k).max(axis=1)]


def channel_levels():
    names = [c.name for c in ac.simulate(n_ch=8)]
    series = []
    for fault, label in (("healthy", "healthy"), ("one-leg", "one lead open on channel 5"),
                         ("wrong-band", "wrong balun on channel 5"), ("one-channel", "one ADC read eight times")):
        y = [round(c.level_db, 2) for c in ac.simulate(fault, n_ch=8)]
        series.append({"name": label, "x": list(range(1, 9)), "y": y, "style": "points"})
        print(f"{label:30s}", y)
    print(names)
    save("channel-levels", {"settings": "TONE 1000 MHz · N 4096 · 8 CHANNELS · SIMULATED",
                            "x": {"label": "Channel, in the order captured", "min": 0.5, "max": 8.5, "ticks": list(range(1, 9))},
                            "y": {"label": "Level (dBFS)", "min": -26, "max": -8}, "series": series})


def noise_only():
    ch = ac.simulate("open", n_ch=4)
    good, dead = ch[1], ch[2]
    series = []
    for c, label in ((good, "ADC 225, cabled"), (dead, "ADC 226, no tone")):
        f, y = st.spectrum(c.samples)
        k = 8
        series.append({"name": label, "x0": round(float(f[k // 2]) / 1e6, 3), "dx": k * st.FS / st.N / 1e6, "y": hold(y, k)})
        print(f"{label}: level {c.level_db:.1f}, floor {c.level_db - c.snr_db:.1f} dBFS per bin")
    save("noise-only", {"settings": "CF 1228.8 MHz · SPAN 2457.6 MHz · N 4096 · SIMULATED",
                        "x": {"label": "RF frequency (MHz)", "min": 0, "max": 2457.6},
                        "y": {"label": "dBFS per bin", "min": -120, "max": 0}, "series": series})


def alias_4700():
    fs, n, f = 2211.84, 8192, 4700.0
    rng = np.random.default_rng(5)
    nsd = -145.5                                          # DS926, quad tile, between 3.5 and 4.9 GHz
    t = np.arange(n)
    # A real full-scale sine has power 1/2; the noise is spread over the first Nyquist zone.
    x = 10 ** (-6 / 20) * np.sin(2 * np.pi * f / fs * t) + rng.standard_normal(n) * np.sqrt(0.5 * 10 ** (nsd / 10) * fs * 1e6 / 2)
    w = np.hanning(n + 1)[:-1]
    y = 20 * np.log10(np.abs(np.fft.rfft(x * w))[:-1] / (w.sum() / 2) + 1e-12)
    peak = np.argmax(y) * fs / n
    print(f"4700 MHz at {fs} MSPS lands at {peak:.2f} MHz; by arithmetic {abs(f - round(f / fs) * fs):.2f} MHz")
    k = 4
    save("alias-4700", {"settings": "FS 2211.84 MSPS · N 8192 · HANN · SIMULATED",
                        "x": {"label": "Frequency in the capture (MHz)", "min": 0, "max": fs / 2},
                        "y": {"label": "dBFS per bin", "min": -120, "max": 0},
                        "series": [{"name": "ZCU216 ADC, 4700 MHz tone", "x0": k / 2 * fs / n, "dx": k * fs / n, "y": hold(y, k)}],
                        "marks": [{"x": round(float(peak), 2), "y": round(float(y.max()), 1), "label": "276.3 MHz"}]})


def no_window():
    """A 200 MHz tone that does not fit the record, with and without a window, read the way a data sheet does."""
    fs, n, f = 4423.68, 8192, 200.0
    rng = np.random.default_rng(6)
    nsd = -152.0
    x = 10 ** (-1.5 / 20) * np.sin(2 * np.pi * f / fs * np.arange(n) + 0.4)
    x = x + rng.standard_normal(n) * np.sqrt(0.5 * 10 ** (nsd / 10) * fs * 1e6 / 2)
    series = []
    for name, w in (("no window", np.ones(n)), ("Hann window", np.hanning(n + 1)[:-1])):
        p = np.abs(np.fft.rfft(x * w))[:-1] ** 2
        k0 = int(np.argmax(p))
        sig = np.zeros(len(p), bool)
        sig[max(k0 - 12, 0):k0 + 13] = True                # the tool's own default: 12 bins each side
        rest = ~sig
        rest[:13] = False                                  # and leave out DC
        snr = 10 * np.log10(p[sig].sum() / p[rest].sum())
        y = 20 * np.log10(np.sqrt(p) / (w.sum() / 2) + 1e-12)
        print(f"{name:12s} tone {y.max():.2f} dBFS, SNR {snr:.1f} dB, {(snr - 1.76) / 6.02:.1f} bits")
        series.append({"name": name, "x0": 2 * fs / n, "dx": 4 * fs / n, "y": hold(y, 4)})
    save("no-window", {"settings": "FS 4423.68 MSPS · N 8192 · TONE 200 MHz · SIMULATED",
                       "x": {"label": "Frequency (MHz)", "min": 0, "max": fs / 2},
                       "y": {"label": "dBFS per bin", "min": -120, "max": 0}, "series": series})


def reference_phase():
    """The same 1000 MHz generator tone, captured with the board's reference right, 0.5 and 1 ppm off."""
    n, step = 32768, 512
    rng = np.random.default_rng(8)
    sigma = np.sqrt(10 ** ((ac.NSD_DBFS_HZ + ac.COMPLEX_DB) / 10) * st.FS / 2)
    t = np.arange(n) / st.FS
    series = []
    for ppm in (0.0, 0.5, 1.0):
        df = -1000.0 * ppm                                 # a board clock that runs fast makes the tone read low
        x = 10 ** (-20 / 20) * np.exp(2j * np.pi * ((1000e6 - st.FC + df) * t))
        x = x + sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
        y = x * np.exp(-2j * np.pi * (1000e6 - st.FC) * t)
        ph = np.degrees(np.unwrap(np.angle(y.reshape(-1, step).mean(axis=1))))
        slope = np.polyfit((np.arange(len(ph)) + 0.5) * step / st.FS, ph / 360, 1)[0]
        f, lv = st.spectrum(x)
        print(f"{ppm} ppm: peak bin {f[np.argmax(lv)] / 1e6:.3f} MHz, phase slope {slope:.0f} Hz, total {ph[-1] - ph[0]:.2f} deg")
        series.append({"name": f"reference {ppm:g} ppm fast", "x0": round(step / 2 / st.FS * 1e6, 4), "dx": step / st.FS * 1e6,
                       "y": [round(float(v), 3) for v in ph]})
    save("reference-phase", {"settings": "TONE 1000 MHz FROM A GENERATOR · N 32768 · SIMULATED",
                             "x": {"label": "Time in the capture (µs)", "min": 0, "max": 13.34},
                             "y": {"label": "Phase against 1000 MHz (degrees)"}, "series": series})


def first_samples():
    """The three short captures module 2 prints: a tone, a tile sending zeros, and an open input."""
    ch = ac.simulate("open", n_ch=3)
    for name, x in (("tone", ch[0].samples), ("zeros", np.zeros(3, complex)), ("open", ch[1].samples)):
        print(f"{name:6s}", "  ".join(f"{v.real:+.4f}{v.imag:+.4f}j" for v in x[:3]))


if __name__ == "__main__":
    for make in (first_samples, channel_levels, noise_only, alias_4700, no_window, reference_phase):
        make()
