#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild every figure in 210: python3 figures/make_figures.py

Each function returns the JSON one <Plot> draws. All of it is simulated with the labs' own models
and seeded, so the files do not change from run to run. Needs NumPy.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
os.environ["C210_SRC"] = "solution"
for p in (LABS, LABS / "background-cal", LABS / "frac-delay", LABS / "nco-sync", LABS / "cal-signals",
          LABS / "coherence", LABS / "align", LABS / "mismatch" / "solution"):
    sys.path.insert(0, str(p))
import align  # noqa: E402
import drift  # noqa: E402
import fd  # noqa: E402
import mismatch  # noqa: E402
import nco_words  # noqa: E402
import rx  # noqa: E402
import sub_adc  # noqa: E402


def r(x, nd=3):
    return [None if v is None or not np.isfinite(v) else round(float(v), nd) for v in np.asarray(x, dtype=object)]


# ------------------------------------------------------------------ module 1
def signatures():
    """Phase against frequency for a pure delay, a pure phase, and a mix."""
    f = np.arange(1800, 2201, 25.0)
    rng = np.random.default_rng(2)
    noise = lambda: rng.normal(0, 0.15, len(f))                     # noqa: E731
    return {"settings": "1800 TO 2200 MHZ · 17 TONES · CHANNEL 0 IS THE REFERENCE",
            "x": {"label": "RF frequency (MHz)"}, "y": {"label": "Phase against channel 0 (degrees)"},
            "series": [
                {"name": "channel 1", "x": r(f, 0), "y": r(rx.delay_phase(f, 60.0) + 43.2 + noise(), 2), "style": "points"},
                {"name": "channel 2", "x": r(f, 0), "y": r(rx.delay_phase(f, 0.0) + 25.0 + noise(), 2), "style": "points"},
                {"name": "channel 3", "x": r(f, 0), "y": r(rx.delay_phase(f, -35.0) - 50.4 + noise(), 2), "style": "points"}]}


def degrees_to_db():
    """What an rms phase error costs when adding 8 channels, and what it leaves when subtracting two."""
    d = np.logspace(-1, np.log10(60), 60)
    loss = [mismatch.expected_loss_db(v, 8) for v in d]
    left = [mismatch.residual_db(v) for v in d]
    return {"settings": "8 CHANNELS ADDED · 2 CHANNELS SUBTRACTED",
            "x": {"label": "Phase error (degrees)", "log": True}, "y": {"label": "dB", "min": -60, "max": 5},
            "series": [{"name": "power lost when adding", "x": r(d, 3), "y": r(np.negative(loss), 4)},
                       {"name": "power left when subtracting", "x": r(d, 3), "y": r(left, 3)}],
            "lines": [{"y": 0, "label": "perfect sum"}]}


# ------------------------------------------------------------------ module 2
def gap():
    """Channel phase through a pause in the signal, with and without freezing."""
    series = []
    for name, freeze in (("left running", False), ("frozen in the pause", True)):
        adc = sub_adc.SubAdc()
        sub_adc.run(adc, [(6, True, False)])
        t, ph, _ = sub_adc.run(adc, [(4, True, False), (20, False, freeze), (8, True, False)], every=4)
        series.append({"name": name, "x": r(t, 2), "y": r(ph, 4)})
    return {"settings": "1500 MHZ AT 4915.2 MSPS · MODEL OF ONE RF-ADC",
            "x": {"label": "Time (ms)"}, "y": {"label": "Phase of the channel (degrees)"}, "series": series,
            "bands": [{"x0": 4, "x1": 24, "label": "no signal"}]}


# ------------------------------------------------------------------ module 3
def runs():
    """Phase of one channel against another over 30 restarts, with and without a gated SYSREF."""
    rng = np.random.default_rng(9)
    n = np.arange(1, 31)
    base = 41.0
    slips = rng.choice([0, 0, 1, 1, 2], len(n))           # channel 4 is armed after channel 0: same edge, one later, two later
    loose = [rx.wrap(base + nco_words.slip_deg(2000.0, s / 7.68) + rng.normal(0, 0.1)) for s in slips]
    tight = base + rng.normal(0, 0.1, len(n))
    return {"settings": "NCO 2000 MHZ · SYSREF 7.68 MHZ · 30 RESTARTS",
            "x": {"label": "Restart"}, "y": {"label": "Phase, channel 4 against 0 (degrees)", "min": -180, "max": 200},
            "series": [{"name": "SYSREF running while arming", "x": r(n, 0), "y": r(loose, 2), "style": "points"},
                       {"name": "SYSREF gated while arming", "x": r(n, 0), "y": r(tight, 2), "style": "points"}]}


# ------------------------------------------------------------------ module 4
def fd_error():
    """Error of half-sample delay filters against frequency."""
    nu = np.linspace(0.001, 0.5, 250)
    want = fd.delay_response(0.5)
    target = want(nu) * np.exp(-2j * np.pi * nu * 8)
    err = lambda h: 20 * np.log10(np.abs(fd.response(h, nu) - target))         # noqa: E731
    q = [v / 2**fd.COEF_F for v in fd.quantize(fd.fit_taps(want, 16, 0.33))]
    return {"settings": "DELAY OF HALF A SAMPLE · 16 TAPS",
            "x": {"label": "Frequency (fraction of the sample rate)"}, "y": {"label": "Error (dB below the signal)", "min": -120, "max": 10},
            "series": [{"name": "Lagrange", "x": r(nu, 4), "y": r(err(fd.lagrange_taps(0.5, 16)), 1)},
                       {"name": "windowed sinc", "x": r(nu, 4), "y": r(err(fd.sinc_taps(0.5, 16, 8.5)), 1)},
                       {"name": "least squares to 0.33, 18-bit", "x": r(nu, 4), "y": r(err(q[0] + 1j * q[1]), 1)}],
            "bands": [{"x0": 0, "x1": 0.33, "label": "band we use"}]}


def equalized():
    """Eight channels' phase across the band after a constant correction, and after the full one."""
    b = align.Bench(8)
    b.r.delay_ps[align.LONG_CHANNEL] -= align.LONG_PS
    f = np.linspace(1800, 2200, 41)
    h = b.r.response(f)
    mid = h[:, 20:21]
    once = rx.phase(h / h[0] / (mid / mid[0]))
    return {"settings": "8 CHANNELS · PHASE REMOVED AT 2000 MHZ ONLY",
            "x": {"label": "RF frequency (MHz)"}, "y": {"label": "Phase against channel 0 (degrees)"},
            "series": [{"name": f"channel {i}", "x": r(f, 0), "y": r(once[i], 3)} for i in range(1, 7)]}


# ------------------------------------------------------------------ module 5
def noise_phase():
    """Phase of the averaged cross spectrum when both channels hear the same noise."""
    import compare

    rec = rx.Receiver(8, seed=4, noise_dbfs=-40.0)
    x = compare.white(1 << 15, -12, 3)
    y = rec.capture(x)
    seg = 32
    n = len(x) // seg
    a, b = (np.fft.fft(v.reshape(seg, n), axis=1) for v in (y[0], y[4]))
    cross = np.fft.fftshift(np.mean(b * np.conj(a), axis=0))
    f = np.fft.fftshift(np.fft.fftfreq(n, 1 / rx.FS))
    keep = np.abs(f) <= 300
    return {"settings": "NOISE INTO THE SPLITTER · 32 SEGMENTS OF 1024 · CHANNEL 4 AGAINST 0",
            "x": {"label": "RF frequency (MHz)"}, "y": {"label": "Phase (degrees)", "min": -180, "max": 180},
            "series": [{"name": "cross spectrum", "x": r(f[keep] + rx.FC, 1), "y": r(rx.phase(cross[keep]), 1), "style": "points"}],
            "bands": [{"x0": 1800, "x1": 2200, "label": "noise source"}]}


# ------------------------------------------------------------------ module 6
def scatter():
    """Measured phase scatter against SNR, with the limit."""
    snr = np.arange(0, 61, 5)
    return {"settings": "PHASE DIFFERENCE OF TWO CHANNELS · 400 CAPTURES PER POINT",
            "x": {"label": "SNR per sample (dB)"}, "y": {"label": "Scatter (degrees rms)", "log": True, "min": 0.0005, "max": 10},
            "series": [{"name": "256 samples", "x": r(snr, 0), "y": r([drift.captures(s, 256, 400, seed=int(s)).std() for s in snr], 5), "style": "points"},
                       {"name": "4096 samples", "x": r(snr, 0), "y": r([drift.captures(s, 4096, 400, seed=int(s) + 1).std() for s in snr], 5), "style": "points"},
                       {"name": "limit, 256", "x": r(snr, 0), "y": r([drift.c.pair_sigma_deg(s, 256) for s in snr], 5)},
                       {"name": "limit, 4096", "x": r(snr, 0), "y": r([drift.c.pair_sigma_deg(s, 4096) for s in snr], 5)}]}


def coherence():
    """Coherence of two channels that share a signal in the middle of the band, for 1 and 32 averages."""
    n, k = 128, 32
    rng = np.random.default_rng(6)
    w = lambda: (rng.normal(size=n * k) + 1j * rng.normal(size=n * k)) / np.sqrt(2)     # noqa: E731
    f = np.fft.fftfreq(n * k, 1 / rx.FS)
    s = np.fft.ifft(np.fft.fft(w()) * (np.abs(f) < 100)) * 3
    a, b = s + w(), s * np.exp(1j) + w()
    ff = np.fft.fftshift(np.fft.fftfreq(n, 1 / rx.FS)) + rx.FC
    return {"settings": "SHARED SIGNAL 1900 TO 2100 MHZ, 9.5 DB ABOVE THE NOISE · 128-POINT FFT",
            "x": {"label": "RF frequency (MHz)"}, "y": {"label": "Magnitude-squared coherence", "min": 0, "max": 1.1},
            "series": [{"name": "1 segment", "x": r(ff, 1), "y": r(np.fft.fftshift(drift.c.coherence(a[:n], b[:n], 1)), 3), "dash": True},
                       {"name": "32 segments", "x": r(ff, 1), "y": r(np.fft.fftshift(drift.c.coherence(a, b, k)), 3)}],
            "lines": [{"y": 1 / k, "label": "1/32"}]}


def allan():
    """Allan deviation of the two-hour record, and of its noise alone."""
    p = drift.record()
    m = np.unique(np.round(np.logspace(0, 3.3, 40)).astype(int))
    return {"settings": "TWO HOURS · ONE READING PER SECOND",
            "x": {"label": "Averaging time (s)", "log": True}, "y": {"label": "Allan deviation (degrees)", "log": True, "min": 0.001, "max": 0.3},
            "series": [{"name": "the record", "x": r(m, 0), "y": r([drift.c.allan_deg(p, int(k)) for k in m], 5)},
                       {"name": "noise alone", "x": r(m, 0), "y": r(drift.NOISE / np.sqrt(m), 5), "dash": True}]}


# ------------------------------------------------------------------ module 7
def warm_up():
    """Worst phase error of 8 channels in the first hour, for three ways of working."""
    series = []
    for name, kw in (("calibrated once", {"once": True}), ("tracked", {}), ("tracked, splitter ignored", {"tree_known": False})):
        rows, _ = align.run(**kw)
        series.append({"name": name, "x": r([v[0] / 60 for v in rows[1:]], 2), "y": r([v[2] for v in rows[1:]], 3)})
    return {"settings": "8 CHANNELS · 1800 TO 2200 MHZ · 25 C WARM-UP",
            "x": {"label": "Minutes after power-on"}, "y": {"label": "Worst phase error (degrees)", "min": 0, "max": 3.5},
            "series": series, "lines": [{"y": 1, "label": "limit"}]}


FIGURES = {"signatures": signatures, "degrees-to-db": degrees_to_db, "gap": gap, "runs": runs, "fd-error": fd_error,
           "equalized": equalized, "noise-phase": noise_phase, "scatter": scatter, "coherence": coherence,
           "allan": allan, "warm-up": warm_up}

if __name__ == "__main__":
    for name in sys.argv[1:] or FIGURES:
        path = HERE / f"{name}.json"
        path.write_text(json.dumps(FIGURES[name](), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{path.name}: {path.stat().st_size} bytes")
