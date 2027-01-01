#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild every figure in course 230: python3 figures/make_figures.py [name ...]

Each function returns the JSON one <Plot> draws. All noise is seeded, so the files do not change from
run to run. Everything is simulated or computed with the labs' own models. Needs NumPy.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
for p in (LABS, LABS / "ssr-frontend", LABS / "channelizer", LABS / "bandwidth-planner", LABS / "wideband-fft"):
    sys.path.insert(0, str(p))
import fifo  # noqa: E402
import pfb  # noqa: E402
import planner  # noqa: E402
import ssr_fft  # noqa: E402
import ssr_model as front  # noqa: E402


def r(x, nd=2):
    return [None if v is None or not np.isfinite(v) else round(float(v), nd) for v in np.asarray(x, dtype=object)]


def peaks(y, columns):
    """Keep the largest value in each group, so narrow lines survive thinning."""
    m = len(y) // columns
    return np.asarray(y)[: m * columns].reshape(columns, m).max(axis=1), m


def real_spectrum(x, fs):
    n = len(x)
    k = np.arange(n)
    w = sum((-1) ** i * c * np.cos(2 * np.pi * i * k / n) for i, c in enumerate((0.35875, 0.48829, 0.14128, 0.01168)))
    return 20 * np.log10(np.abs(np.fft.rfft(x * w)) / w.sum() * 2 / 32768 + 1e-12)


# ------------------------------------------------------------------ module 1
def m01_stale_lane():
    """The front end's output with lane 3 of 8 filtered from samples one word too old."""
    n, rng = 1 << 14, np.random.default_rng(230)
    tone = round(1500 * n / front.FS) * front.FS / n
    x = np.round(16384 * np.cos(2 * np.pi * tone / front.FS * np.arange(n)) + rng.normal(0, 20, n)).astype(np.int64)
    i, q = front.mix(x, front.freq_to_inc(1480))
    _, s = front.spectrum(front.fir_stale(i, 8, 3) + 1j * front.fir_stale(q, 8, 3))
    y, m = peaks(s, 2048)
    return {"settings": "4915.2 MSPS I/Q · NCO 1480 MHz · N 16384 · simulated",
            "x": {"label": "Offset from the NCO (MHz)"}, "y": {"label": "Level (dBFS per bin)", "min": -120, "max": 0},
            "series": [{"x0": -front.FS / 2, "dx": round(m * front.FS / n, 4), "y": r(y, 1)}]}


def m01_lane_swap():
    """One real ADC stream of 12 samples a clock, with lanes 4 and 5 exchanged."""
    n, fs = 12 * 1365, front.FS
    rng = np.random.default_rng(1)
    k0 = round(700 * n / fs)
    x = 8192 * np.cos(2 * np.pi * k0 / n * np.arange(n)) + rng.normal(0, 20, n)
    x = x.reshape(-1, 12)
    x[:, [4, 5]] = x[:, [5, 4]]
    y = real_spectrum(x.ravel(), fs)
    y, m = peaks(y, 2047)
    return {"settings": "4915.2 MSPS real · 12 samples per clock · N 16380 · tone at 700 MHz · simulated",
            "x": {"label": "Frequency (MHz)", "min": 0, "max": fs / 2}, "y": {"label": "Level (dBFS per bin)", "min": -120, "max": 0},
            "series": [{"x0": 0, "dx": round(m * fs / n, 4), "y": r(y, 1)}]}


# ------------------------------------------------------------------ module 2
def m02_response():
    o = np.linspace(-4, 4, 1601)
    series = [{"name": "16-point FFT alone", "x0": -4, "dx": 0.005, "y": r(np.maximum(pfb.channel_response(np.ones(16), 16, o), -120), 1), "dash": True}]
    for t, beta in ((4, 5.0), (8, 7.0)):
        series.append({"name": f"polyphase, {t} taps a branch", "x0": -4, "dx": 0.005,
                       "y": r(np.maximum(pfb.channel_response(pfb.prototype(16, t, beta), 16, o), -120), 1)})
    return {"settings": "One channel of 16 · Kaiser-windowed sinc prototype · computed",
            "x": {"label": "Distance from the channel's centre (channels)"}, "y": {"label": "Response (dB)", "min": -120, "max": 5},
            "bands": [{"x0": -0.5, "x1": 0.5, "label": "the channel"}], "series": series}


def m02_scallop():
    """White noise through the channelizer, then a 64-point FFT in each channel, averaged and laid side by side."""
    m, fine, rng = 16, 64, np.random.default_rng(5)
    h, total = pfb.prototype(), np.zeros((m, fine))
    blocks = 60
    for _ in range(blocks):
        x = (rng.normal(size=m * fine * 8 + len(h)) + 1j * rng.normal(size=m * fine * 8 + len(h))) / np.sqrt(2)
        y = pfb.polyphase(x, h, m)[: fine * 8].reshape(8, fine, m)
        total += (np.abs(np.fft.fftshift(np.fft.fft(y, axis=1), axes=1)) ** 2).sum(axis=0).T
    s = 10 * np.log10(total / total[:, fine // 2 - 8: fine // 2 + 8].mean())
    band = np.concatenate([np.roll(s, m // 2, axis=0)[k] for k in range(m)])       # channel 8 to 15, then 0 to 7
    return {"settings": "16 channels × 64 fine bins · 480 averages · noise in, nothing else · simulated",
            "x": {"label": "Frequency (channels)"}, "y": {"label": "Level (dB)", "min": -6, "max": 2},
            "series": [{"x0": -8.5, "dx": 1 / fine, "y": r(band, 2)}]}


def m02_flash():
    """Three steady signals in a 16-channel waterfall, and one sample lost in the middle."""
    m, frames, rng = 16, 240, np.random.default_rng(9)
    n = np.arange(m * (frames + 8) + 1)
    x = sum(a * np.exp(2j * np.pi * c / m * n + 1j * p) for a, c, p in ((0.3, 2.1, 0.0), (0.1, 6.8, 1.0), (0.02, 11.3, 2.0)))
    x = x + 1e-3 * (rng.normal(size=len(n)) + 1j * rng.normal(size=len(n)))
    x = np.delete(x, m * 130 + 5)                                                  # one sample gone
    y = 20 * np.log10(np.abs(pfb.polyphase(x, pfb.prototype(), m))[:frames] + 1e-9)
    return {"settings": "16 channels · 240 frames · one row is one channel · simulated",
            "x": {"label": "Frame"}, "y": {"label": "Channel"},
            "heat": {"z": [r(row, 1) for row in y.T], "x0": 0, "x1": frames, "y0": -0.5, "y1": m - 0.5, "zmin": -75, "zmax": -10, "label": "dBFS"}}


# ------------------------------------------------------------------ module 3
def noise_hump(n, rng, averages=400):
    """A smooth band of noise, as averaged power per bin."""
    k = np.arange(n)
    shape = 0.05 + np.exp(-(((k - 0.36 * n) / (0.09 * n)) ** 4)) + 0.25 * np.exp(-(((k - 0.72 * n) / (0.03 * n)) ** 2))
    return shape * rng.gamma(averages, 1 / averages, n)


def m03_order():
    """The same spectrum, read in the order the lanes deliver it."""
    n, lanes = 1024, 8
    p = 10 * np.log10(noise_hump(n, np.random.default_rng(3)))
    stream = p[ssr_fft.output_order(n, lanes)].ravel()
    return {"settings": "1024 bins · 8 lanes · simulated", "x": {"label": "Position in the stream"}, "y": {"label": "Level (dB)", "min": -20, "max": 5},
            "series": [{"x0": 0, "dx": 1, "y": r(stream, 1)}]}


def m03_duty():
    """20 ms of wall clock, with every sample used and with 5 % of them used."""
    span = slice(900, 1101)
    out = []
    for name, duty in (("bursts, 5 % of the samples", 0.05), ("real time, every sample", 1.0)):
        s, _, k = ssr_fft.spectrometer(0.020, duty)
        out.append({"name": f"{name}: {k} spectra", "x0": 900, "dx": 1, "y": r(10 * np.log10(s[span]), 3)})
    return {"settings": "4096 bins at 2457.6 MSPS · 20 ms of wall clock · tone 13 dB under the noise in bin 1000 · simulated",
            "x": {"label": "Bin"}, "y": {"label": "Level over the mean noise (dB)", "min": -0.8, "max": 0.8}, "series": out}


# ------------------------------------------------------------------ module 4
def m04_fifo():
    series = []
    for name, gbps in (("one ADC, 78.6 Gb/s", 78.6432), ("130 Gb/s", 130.0)):
        t, level = fifo.fill_levels(gbps, 153.6, us=24)
        series.append({"name": name, "x0": 0, "dx": 0.02, "y": r(level[::10] / 1000, 2)})
    return {"settings": "153.6 Gb/s raw DDR4 · refresh every 7.8 µs · simulated model", "x": {"label": "Time (µs)", "max": 24},
            "y": {"label": "Waiting in the FIFO (kB)", "min": 0}, "series": series}


def m04_repeat():
    """The long FFT of a capture that is one 8192-sample buffer, eight times over."""
    import capture_check

    n = 1 << 16
    y = real_spectrum_rect(capture_check.demo("repeat").astype(float), n)
    good = real_spectrum_rect(capture_check.demo("good").astype(float), n)
    at = slice(9000, 9081)
    return {"settings": "4915.2 MSPS real · N 65536 · 81 bins of it · simulated", "x": {"label": "FFT bin", "min": 9000, "max": 9080},
            "y": {"label": "Level (dBFS per bin)", "min": -160, "max": -60},
            "series": [{"name": "capture A", "x0": 9000, "dx": 1, "y": r(good[at], 1), "style": "points"},
                       {"name": "capture B", "x0": 9000, "dx": 1, "y": r(np.maximum(y[at], -160), 1), "style": "points"}]}


def real_spectrum_rect(x, n):
    return 20 * np.log10(np.abs(np.fft.rfft(x[:n])) / n * 2 / 32768 + 1e-12)


# ------------------------------------------------------------------ module 5
def m05_payload():
    p = np.unique(np.round(np.geomspace(64, 8900, 120)).astype(int))
    rate = [planner.ethernet(int(v))["max_gbps"] for v in p]
    return {"settings": "100 Gb/s line · 64-byte headers, 24 bytes of preamble, FCS and gap · computed",
            "x": {"label": "Sample bytes in a packet", "log": True, "min": 60, "max": 10000}, "y": {"label": "Samples carried (Gb/s)", "min": 0, "max": 105},
            "lines": [{"y": 78.64, "label": "one full band: 78.6 Gb/s"}], "series": [{"x": [int(v) for v in p], "y": r(rate, 2)}]}


def long_fft(mode: str, n=1 << 20, per_packet=2048, loss=1e-2, seed=4):
    """A tone and noise, through a link that loses packets, into one long FFT. Returns dB relative to the tone."""
    rng = np.random.default_rng(seed)
    f = (n // 3 + 0.0) / n
    k = np.arange(2 * n)
    x = np.exp(2j * np.pi * ((f * k) % 1)) + 10 ** (-40 / 20) * (rng.normal(size=2 * n) + 1j * rng.normal(size=2 * n)) / np.sqrt(2)
    packets = x.reshape(-1, per_packet)
    lost = rng.random(len(packets)) < loss
    if mode == "zeros":
        packets[lost] = 0
    elif mode == "spliced":
        packets = packets[~lost]
    y = packets.ravel()[:n]
    return 20 * np.log10(np.abs(np.fft.fft(y)) / n + 1e-12), n // 3, int(lost[: n // per_packet].sum())


def m05_long_fft():
    series, span = [], 200
    for name, mode in (("nothing lost", "none"), ("lost packets filled with zeros", "zeros"), ("lost packets ignored", "spliced")):
        s, k0, _ = long_fft(mode)
        series.append({"name": name, "x0": -span, "dx": 1, "y": r(s[k0 - span: k0 + span + 1], 1)})
    return {"settings": "2^20-point FFT · 512 packets · 1 % lost · tone 40 dB over the noise · simulated",
            "x": {"label": "Bins from the tone"}, "y": {"label": "Level (dB below the sent tone)", "min": -110, "max": 5}, "series": series[::-1]}


FIGURES = [m01_stale_lane, m01_lane_swap, m02_response, m02_scallop, m02_flash, m03_order, m03_duty, m04_fifo, m04_repeat, m05_payload, m05_long_fft]


def main() -> None:
    for f in FIGURES:
        name = f.__name__.replace("_", "-")
        if len(sys.argv) > 1 and name not in sys.argv[1:]:
            continue
        path = HERE / f"{name}.json"
        path.write_text(json.dumps(f(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{path.name}: {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
