#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the figures of 150 modules 6 to 10. Everything is simulated, from fixed seeds.

    python3 figures/make_figures_b.py

Writes the JSON files next to this script and prints the numbers that the lessons quote.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "labs" / "spectrometer"), str(HERE.parent / "labs" / "capstone-casper")]
import casper_spectrum as cs  # noqa: E402
import spectrometer as sp  # noqa: E402

KEEP = replace(sp.COMPLEX, acc_frac=46)


def save(name, data):
    (HERE / f"{name}.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n",
                                       encoding="utf-8")


def rounded(y, k=2):
    return [round(float(v), k) for v in y]


def run(d, x, **kw):
    return sp.accumulate(d, sp.spectra(d, x)[0], **kw)


def host(d, words, n):
    s = sp.Spectrometer(None, d)
    s.acc_len = n
    o = np.argsort(s.mhz())
    return s.mhz()[o], s.dbfs(words)[o]


def hold(y, k):
    """Keep the largest of every k channels, so a narrow line is never thinned away."""
    return y[:len(y) // k * k].reshape(-1, k).max(axis=1)


def channel_shape():
    off = np.arange(-2.5, 2.501, 0.02)
    n = 2048
    w = np.hanning(n + 1)[:n]
    t = np.arange(n)
    hann = 20 * np.log10(np.array([abs(np.sum(w * np.exp(-2j * np.pi * o * t / n))) for o in off]) / w.sum() + 1e-6)
    one = sp.response_db(sp.COMPLEX, off)
    wide = sp.response_db(replace(sp.COMPLEX, bin_width=1.2), off)
    save("channel-shape", {
        "settings": "ONE CHANNEL · 4 TAPS · HAMMING · COMPUTED",
        "x": {"label": "Offset from the channel's centre (channels)", "min": -2.5, "max": 2.5},
        "y": {"label": "Response (dB)", "min": -90, "max": 5},
        "series": [
            {"name": "filter bank, width 1", "x0": -2.5, "dx": 0.02, "y": rounded(np.maximum(one, -90)), "style": "line"},
            {"name": "filter bank, width 1.2", "x0": -2.5, "dx": 0.02, "y": rounded(np.maximum(wide, -90)), "style": "line"},
            {"name": "FFT with a Hann window", "x0": -2.5, "dx": 0.02, "y": rounded(np.maximum(hann, -90)),
             "style": "line", "dash": True}],
        "marks": [{"x": 0.5, "y": -6.08, "label": "halfway: −6.1 dB"}]})
    for name, d in (("width 1", sp.COMPLEX), ("width 1.2", replace(sp.COMPLEX, bin_width=1.2))):
        print(name, "at 1/3, 1/2, 1 channel:", rounded(sp.response_db(d, [1 / 3, 0.5, 1.0])), "ENBW", round(sp.noise_bandwidth(d), 3))


def two_accumulators():
    n = 1024
    out = {}
    for part in range(8):
        x = sp.simulate(sp.COMPLEX, (n // 8 + 3) * 2048, tones=[(799.68, 10 ** (-22 / 20))], nsd=-151.8, seed=20 + part)
        p, _ = sp.spectra(sp.COMPLEX, x)
        for name, d in (("34", sp.COMPLEX), ("46", KEEP)):
            out[name] = sp.accumulate(d, p, out.get(name))
    f, short = host(sp.COMPLEX, out["34"], n)
    _, full = host(KEEP, out["46"], n)
    k = 4
    save("two-accumulators", {
        "settings": "4X2 COMPLEX TUTORIAL DESIGN · 960 kHz CHANNELS · 1024 SPECTRA · SIMULATED",
        "x": {"label": "Frequency (MHz)", "min": 0, "max": 1966},
        "y": {"label": "dBFS per channel", "min": -112, "max": -20},
        "series": [
            {"name": "every bit kept", "x0": round(float(f[0]), 2), "dx": round(k * sp.COMPLEX.spacing, 4), "y": rounded(hold(full, k)), "style": "line"},
            {"name": "34 fraction bits, as published", "x0": round(float(f[0]), 2), "dx": round(k * sp.COMPLEX.spacing, 4),
             "y": rounded(hold(np.maximum(short, -112), k)), "style": "line"}]})
    print("floors with 46 and 34 bits:", round(float(np.median(full)), 1), round(float(np.median(short)), 1))


def radiometer():
    lengths = [1, 4, 16, 64, 256, 1024]
    d = KEEP
    good, cut, tg, tc = [], [], None, None
    done = 0
    for n in lengths:
        while done < n:
            m = min(n - done, 64)
            x = sp.simulate(d, (m + 3) * 2048, nsd=-154.0, seed=100 + done, offset_spurs_dbfs=None)
            p, _ = sp.spectra(d, x)
            tg, tc = sp.accumulate(KEEP, p, tg), sp.accumulate(sp.COMPLEX, p, tc)
            done += m
        g, c = tg.astype(float), tc.astype(float)
        good.append(4.3429 * g.std() / g.mean())
        cut.append(4.3429 * c.std() / c.mean() if c.mean() else None)
    line = [1, 262144]
    save("radiometer", {
        "settings": "NOISE ONLY · −154 dBFS/Hz · 2048 CHANNELS · SIMULATED",
        "x": {"label": "Spectra added up", "log": True, "min": 1, "max": 262144},
        "y": {"label": "Scatter of the floor (dB)", "log": True, "min": 0.005, "max": 30},
        "series": [
            {"name": "4.34 dB / √N", "x": line, "y": [round(4.3429 / np.sqrt(v), 5) for v in line], "style": "line"},
            {"name": "every bit kept", "x": lengths, "y": rounded(good, 4), "style": "points"},
            {"name": "34 fraction bits", "x": lengths, "y": rounded(cut, 4), "style": "points"}],
        "marks": [{"x": 262144, "y": 0.0085, "label": "the tutorial's default"}]})
    print("scatter, every bit:", rounded(good, 3), "34 bits:", rounded(cut, 3))


def overflow_notch():
    """A band of strong noise around 1200 MHz, added up in 64 bits and in 32."""
    n, d = 1024, sp.COMPLEX
    rng = np.random.default_rng(11)
    wide = narrow = None
    d32 = replace(d, acc_bits=32)
    for _ in range(8):
        m = (n // 8 + 3) * 2048
        f = np.fft.fftfreq(m, 1 / d.fs) + d.nco
        shape = np.exp(-0.5 * ((f - 1200) / 14) ** 2) * 10 ** (-14.1 / 20)
        z = np.fft.ifft(np.fft.fft(rng.standard_normal(m) + 1j * rng.standard_normal(m)) * shape) * 11.85
        x = sp.simulate(d, m, seed=int(rng.integers(1 << 30)))
        y = x + 2**15 * 0.5 * z
        y = np.clip(np.round(y.real), -32768, 32767) + 1j * np.clip(np.round(y.imag), -32768, 32767)
        p, _ = sp.spectra(d, y)
        wide, narrow = sp.accumulate(d, p, wide), sp.accumulate(d32, p, narrow)
    f, a = host(d, wide, n)
    _, b = host(d, narrow, n)
    use = (f > 1100) & (f < 1300)
    save("overflow-notch", {
        "settings": "CF 1200 MHz · SPAN 200 MHz · 960 kHz CHANNELS · 1024 SPECTRA · SIMULATED",
        "x": {"label": "Frequency (MHz)", "min": 1100, "max": 1300},
        "y": {"label": "dBFS per channel", "min": -110, "max": -20},
        "series": [{"name": "what the page shows", "x": rounded(f[use]), "y": rounded(np.maximum(b[use], -110)), "style": "line"}]})
    top = 10 * np.log10(2.0**32 / (sp.channel_gain(d) ** 2 * 2.0**34 * n))
    print("32-bit accumulator is full at", round(float(top), 2), "dBFS; true peak", round(float(a[use].max()), 2),
          "; shown in the middle", round(float(b[np.argmin(abs(f - 1200))]), 2), "; channels that wrapped", int((wide >= 2**32).sum()))


def capstone_tones():
    tones = [(1299.85, 0.125), (1300.15, 0.125)]
    board = cs.SimBoard()
    board.tones = tones
    spec = cs.CasperSpectrum(board, cs.SimRfdc())
    mine = cs.model.spectrum(spec.measure(6))
    i, q = cs.model.simulate(tones, 64 * 4096)
    gold = cs.model.spectrum(cs.model.measure(i, q, 6))
    use = np.abs(mine.mhz - 1300) < 1.6
    save("capstone-two-tones", {
        "settings": "CF 1300 MHz · SPAN 3.2 MHz · 75 kHz CHANNELS · 64 SPECTRA · SIMULATED",
        "x": {"label": "Frequency (MHz)", "min": 1298.4, "max": 1301.6},
        "y": {"label": "dBFS per channel", "min": -115, "max": -10},
        "series": [
            {"name": "CASPER: 4-tap filter bank", "x": rounded(mine.mhz[use], 3), "y": rounded(mine.dbfs[use]), "style": "line"},
            {"name": "other flows: Hann window", "x": rounded(gold.mhz[use], 3), "y": rounded(gold.dbfs[use]), "style": "line", "dash": True}]})


if __name__ == "__main__":
    channel_shape()
    two_accumulators()
    radiometer()
    overflow_notch()
    capstone_tones()
