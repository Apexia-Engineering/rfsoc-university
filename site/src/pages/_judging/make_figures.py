#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Every figure and every computed number on the page "How to judge a result".

    python site/src/pages/_judging/make_figures.py

Seeded, so a second run gives the same files. Prints the numbers that the text quotes. The DMA
timing at the end is a real measurement of this computer, so that one line changes from run to run.
"""
import json
import threading
import time
from math import erfc, log10, pi, sqrt
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FS = 4915.2  # MSPS


def save(name, fig):
    def tidy(v):
        if isinstance(v, np.ndarray):
            return [round(float(x), 3) for x in v]
        if isinstance(v, dict):
            return {k: tidy(x) for k, x in v.items()}
        if isinstance(v, list):
            return [tidy(x) for x in v]
        return float(v) if isinstance(v, np.floating) else v

    (HERE / f"{name}.json").write_text(json.dumps(tidy(fig), separators=(",", ":")) + "\n")


def db(p):
    return 10 * np.log10(np.maximum(p, 1e-30))


def spectrum(x, n, averages=1, two_sided=False):
    """Hann window, scaled so that a full-scale sine reads 0 dBFS. Power average of the blocks."""
    w = np.hanning(n + 1)[:n]
    p = np.zeros(n if two_sided else n // 2 + 1)
    for k in range(averages):
        seg = x[k * n : (k + 1) * n] * w
        s = np.fft.fft(seg) if two_sided else np.fft.rfft(seg)
        p += np.abs(s) ** 2
    scale = (w.sum() if two_sided else w.sum() / 2) ** 2
    return p / averages / scale


rng = np.random.default_rng(2026)

# ---------------------------------------------------------------- 1. one signal, two FFT lengths
K = 16
n_all = 8192 * K
t = np.arange(n_all)
f0 = 1000.05
noise = rng.normal(0, 10 ** (-60 / 20) / sqrt(2), n_all)  # 60 dB below a full-scale sine's power
x = 10 ** (-6 / 20) * np.cos(2 * pi * f0 / FS * t) + noise
series, floors = [], {}
for n in (512, 8192):
    p = spectrum(x, n, K)[1:]
    f = np.arange(1, n // 2 + 1) * FS / n
    away = np.abs(f - f0) > 400
    floors[n] = 10 * log10(p[away].mean())
    series.append({"name": f"{n} points", "x0": FS / n, "dx": FS / n, "y": db(p)})
save(
    "floor",
    {
        "settings": "ONE RECORD · 4915.2 MSPS · HANN · 16 AVERAGES · 512 AND 8192 POINTS",
        "x": {"label": "Frequency (MHz)", "min": 0, "max": FS / 2},
        "y": {"label": "Level (dBFS per bin)", "min": -110, "max": 0},
        "series": series,
    },
)
print("floor per bin:", {n: round(v, 2) for n, v in floors.items()}, "step", round(floors[512] - floors[8192], 2), "dB; 10log10(16) =", round(10 * log10(16), 2))
# theory: noise power -60 dBFS over fs/2, spread over n/2 bins, times 1.5 for the Hann window
for n in (512, 8192):
    print("  expected", n, round(-60 - 10 * log10(n / 2) + 10 * log10(1.5), 2))

# ---------------------------------------------------------------- 2. four records, one RMS value
n = 4096
i = np.arange(n)
rms = 0.25
sine = np.sin(2 * pi * i / 32.0)
clip = np.clip(1.7 * sine, -1, 1)
gap = sine * ((i % 96) < 72)
nz = rng.normal(0, 1, n)
recs = {"a clean sine": sine, "the same sine, clipped": clip, "a sine with gaps": gap, "noise": nz}
show = 192
rows = []
for k, (name, r) in enumerate(recs.items()):
    r = r * rms / sqrt(np.mean(r**2))
    rows.append((name, r))
    print(f"  {name:26s} rms {20 * log10(sqrt(np.mean(r ** 2)) * sqrt(2)):.2f} dBFS  peak {np.max(np.abs(r)):.3f}")
save(
    "same-rms",
    {
        "settings": "FOUR RECORDS · SAME RMS: 0.250 · FIRST 192 OF 4096 SAMPLES · OFFSET FOR CLARITY",
        "x": {"label": "Sample", "min": 0, "max": show},
        "y": {"label": "Value, each trace moved up or down", "min": -4.1, "max": 4.1, "ticks": [-3, -1, 1, 3]},
        "series": [{"name": name, "x0": 0, "dx": 1, "y": r[:show] + 3 - 2 * k} for k, (name, r) in enumerate(rows)],
        "aspect": 1.7,
    },
)

# ---------------------------------------------------------------- 3. a comb: one bad sample in 64
n = 4096
i = np.arange(n)
k0 = 864  # 13.5 cycles per 64 samples, so the sum and difference lines fall on one comb
tone = 0.5 * np.cos(2 * pi * k0 * i / n) + rng.normal(0, 10 ** (-70 / 20) / sqrt(2), n)
comb = tone.copy()
comb[7::64] = 0.0
p = spectrum(comb, n)[1:]
clean = spectrum(tone, n)[1:]
f = np.arange(1, n // 2 + 1) * FS / n
save(
    "comb",
    {
        "settings": "1 SAMPLE IN 64 READS ZERO · 4915.2 MSPS · HANN · 4096 POINTS",
        "x": {"label": "Frequency (MHz)", "min": 0, "max": FS / 2},
        "y": {"label": "Level (dBFS per bin)", "min": -120, "max": 0},
        "series": [{"name": "as captured", "x0": f[0], "dx": f[0], "y": db(p)}, {"name": "without the fault", "x0": f[0], "dx": f[0], "y": db(clean)}],
    },
)
teeth = [round(FS / 64 * m, 1) for m in (1, 2)]
peak = db(p)
line = [j for j in range(1, len(peak) - 1) if peak[j] > -60 and peak[j] >= peak[j - 1] and peak[j] >= peak[j + 1]]
print("comb: spacing", teeth[0], "MHz; lines found", len(line), "first gaps", [round((line[j + 1] - line[j]) * FS / n, 1) for j in range(4)], "level", round(float(np.median(peak[line])), 1), "dBFS")

# ---------------------------------------------------------------- 4. clipping makes odd harmonics
k0 = 128  # 1/32 of the sample rate, so folded harmonics land on odd multiples too
s = np.cos(2 * pi * k0 * i / n)
c = np.clip(1.26 * s, -1, 1) + rng.normal(0, 10 ** (-75 / 20) / sqrt(2), n)
p = spectrum(c, n)[1:]
pc = db(p)
fund = k0 * FS / n
marks = []
for h in (3, 5, 7, 9, 11):
    q = h * k0 % n
    q = min(q, n - q)
    marks.append({"x": q * FS / n, "y": float(pc[q - 1]), "label": str(h)})
save(
    "clip",
    {
        "settings": "SINE 2 dB OVER FULL SCALE · 4915.2 MSPS · HANN · 4096 POINTS",
        "x": {"label": "Frequency (MHz)", "min": 0, "max": FS / 2},
        "y": {"label": "Level (dBFS per bin)", "min": -120, "max": 5},
        "series": [{"x0": f[0], "dx": f[0], "y": pc}],
        "marks": marks,
    },
)
print("clip: tone", round(fund, 1), "MHz at", round(float(pc[k0 - 1]), 2), "dBFS; harmonics", [(m["label"], round(m["x"], 1), round(m["y"], 1)) for m in marks], "overdrive", round(20 * log10(1.26), 2), "dB")

# ---------------------------------------------------------------- 5. gut check: a mirror image
fsc = 2457.6  # complex sample rate
n = 4096
i = np.arange(n)
k1 = 500
iq = 0.5 * np.exp(2j * pi * k1 * i / n) + (rng.normal(0, 1, n) + 1j * rng.normal(0, 1, n)) * 10 ** (-65 / 20) / sqrt(2)
half = iq.real + 0j
p = np.fft.fftshift(spectrum(half, n, two_sided=True))
fa = (np.arange(n) - n // 2) * fsc / n
save(
    "mirror",
    {
        "settings": "CF 1228.8 MHz · COMPLEX 2457.6 MSPS · HANN · 4096 POINTS",
        "x": {"label": "Offset from centre (MHz)", "min": -fsc / 2, "max": fsc / 2},
        "y": {"label": "Level (dBFS per bin)", "min": -115, "max": 0},
        "series": [{"x0": fa[0], "dx": fsc / n, "y": db(p)}],
        "marks": [
            {"x": -k1 * fsc / n, "y": float(db(p)[n // 2 - k1]), "label": f"{db(p)[n // 2 - k1]:.1f}".replace("-", "−")},
            {"x": k1 * fsc / n, "y": float(db(p)[n // 2 + k1]), "label": f"{db(p)[n // 2 + k1]:.1f}".replace("-", "−")},
        ],
    },
)
whole = np.fft.fftshift(spectrum(iq, n, two_sided=True))
print("mirror: lines at +-", k1 * fsc / n, "MHz,", round(float(db(p)[n // 2 + k1]), 2), "dBFS; with both halves present", round(float(db(whole)[n // 2 + k1]), 2), "and image", round(float(db(whole)[n // 2 - k1]), 1))

# ---------------------------------------------------------------- 6. gut check: SNR of "12-bit" data
n = 16384
i = np.arange(n)
k0 = 3323
for bits in (12, 16):
    fs_code = 2 ** (bits - 1) - 1
    d = np.round(0.99 * fs_code * np.sin(2 * pi * k0 * i / n + 0.3)) / fs_code
    s = np.abs(np.fft.rfft(d)) ** 2
    sig = s[k0]
    rest = s[1:].sum() - sig
    print(f"snr quantized to {bits} bits: tone {k0 * FS / n:.1f} MHz at {20 * log10(0.99):.2f} dBFS, {10 * log10(sig / rest):.1f} dB; ideal at full scale {6.0206 * bits + 1.7609:.1f} dB")

# ---------------------------------------------------------------- 7. gut check: two cable lengths
fsr = 2457.6e6
c0 = 299792458.0
vf = 0.695
rec = rng.normal(0, 1, 8192)
spec = np.fft.rfft(rec)
spec[int(0.8 * len(spec)) :] = 0
fbin = np.fft.rfftfreq(8192, 1 / fsr)


def delayed(sec):
    return np.fft.irfft(spec * np.exp(-2j * pi * fbin * sec)) + rng.normal(0, 0.05, 8192)


base = 57.0e-9
short, long = delayed(base + 1.0 / (vf * c0)), delayed(base + 3.0 / (vf * c0))
ref = np.fft.irfft(spec)


def lag(a):
    c = np.fft.irfft(np.fft.rfft(a) * np.conj(np.fft.rfft(ref)))
    return int(np.argmax(c[:4096]))


print("cable: lag with 1 m", lag(short), "with 3 m", lag(long), "samples; expected change", round(2.0 / (vf * c0) * fsr, 2), "samples =", round(2.0 / (vf * c0) * 1e9, 2), "ns")

# ---------------------------------------------------------------- 8. gut check: no bit errors
ebn0 = 12.0
nb = 1_000_000
bits = rng.integers(0, 2, nb)
rx = (1 - 2 * bits) + rng.normal(0, sqrt(0.5 / 10 ** (ebn0 / 10)), nb)
errors = int(np.sum((rx < 0) != (bits == 1)))
print(f"ber: Eb/N0 {ebn0} dB, {nb} bits, {errors} errors; theory {0.5 * erfc(sqrt(10 ** (ebn0 / 10))):.2e}; 95 % bound {1 - 0.05 ** (1 / nb):.2e}; bits for 1e-9: {np.log(0.05) / np.log1p(-1e-9):.3g}")

# ---------------------------------------------------------------- 9. scatter of averaged spectra
for k in (1, 4, 16, 64, 256):
    est = rng.exponential(1, (200_000 // k + 2000, k)).mean(axis=1)
    print(f"averages {k:4d}: standard deviation {np.std(10 * np.log10(est)):.2f} dB, 4.34/sqrt(K) = {4.3429 / sqrt(k):.2f} dB")

# ---------------------------------------------------------------- 10. one noise power, two methods
z = rng.normal(0, 0.01, 65536)
time_db = 10 * log10(np.mean(z**2) * 2)
p = spectrum(z, 4096, 16)
total = p[1:-1].sum()
print(f"noise power: time domain {time_db:.2f} dBFS, sum of the bins {10 * log10(total):.2f}, after dividing by 1.5 {10 * log10(total / 1.5):.2f}")

# ---------------------------------------------------------------- 11. gut check: a stopwatch that does not wait
RATE = 16 * 300e6  # 128 bits at 300 MHz


class Dma(threading.Thread):
    """Stands in for a DMA engine: start() returns at once, and `done` is set when a 128-bit, 300 MHz port would finish."""

    def __init__(self):
        super().__init__(daemon=True)
        self.go, self.done, self.nbytes = threading.Event(), threading.Event(), 0
        self.start()

    def run(self):
        while True:
            self.go.wait()
            self.go.clear()
            time.sleep(self.nbytes / RATE)
            self.done.set()

    def transfer(self, nbytes):
        self.nbytes = nbytes
        self.done.clear()
        self.go.set()


dma = Dma()
nbytes = 64 * 2**20
for wait in (False, True):
    took = []
    for _ in range(9):
        t0 = time.perf_counter()
        dma.transfer(nbytes)
        if wait:
            dma.done.wait()
        took.append(time.perf_counter() - t0)
        dma.done.wait()
    dt = sorted(took)[4]
    print(f"dma, {'waiting for done' if wait else 'not waiting'}: moved {nbytes // 2**20} MiB in {dt * 1e6:.1f} us = {nbytes / dt / 1e9:.1f} GB/s (median of 9)")
