#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild every figure in F5: python3 figures/make_figures.py

Each function returns the JSON one <Plot> draws. All noise is seeded, so the files do not change
from run to run. The data is simulated with the labs' own models, or computed, or both; points
from AMD's DS926 come from labs/ds926.py. Needs NumPy.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
for p in (LABS, LABS / "analyzer", LABS / "dac", LABS / "receiver-plan", LABS / "jitter" / "solution", LABS / "cascade" / "solution"):
    sys.path.insert(0, str(p))
import analyzer  # noqa: E402
import cascade  # noqa: E402
import check_plan  # noqa: E402
import dac  # noqa: E402
import ds926  # noqa: E402
import jitter  # noqa: E402
import rfs  # noqa: E402

FS = rfs.FS


def r(x, nd=2):
    return [None if v is None or not np.isfinite(v) else round(float(v), nd) for v in np.asarray(x, dtype=object)]


def trace(x, n, averages, fs=FS):
    """A spectrum in dBFS per bin with its start and step in MHz."""
    _, p = rfs.spectrum(x[: n * averages], averages)
    return {"x0": 0, "dx": fs / n, "y": r(rfs.db(p), 1)}


def peaks_per_column(level, columns):
    """Keep the largest value in each group of bins, so narrow lines survive thinning."""
    m = len(level) // columns
    return level[: m * columns].reshape(columns, m).max(axis=1), m


# ------------------------------------------------------------------ module 1
def zone_sweep():
    """Where the peak appears as a generator steps from 2300 to 2600 MHz."""
    n = 4096
    gen = np.arange(2300, 2601, 10.0)
    seen = []
    for i, f in enumerate(gen):
        x = rfs.Adc(nsd=-154, seed=i).sample([(f, -10)], n)
        _, p = rfs.spectrum(x)
        seen.append(np.argmax(p) * FS / n)
    return {"settings": "4915.2 MSPS · N 4096 · generator stepped by 10 MHz",
            "x": {"label": "Generator frequency (MHz)"}, "y": {"label": "Peak in the capture (MHz)", "min": 2300, "max": 2480},
            "series": [{"name": "peak", "x": r(gen, 1), "y": r(seen, 1), "style": "points"}]}


# ------------------------------------------------------------------ module 2
def mirror_line():
    """A complex capture like the base overlay's, with a mirror image that is not I/Q imbalance."""
    n_adc = 1 << 16
    f = rfs.on_bin(1500, FS, n_adc)
    skews = 11.0 * np.array([1, -1] * 4) + 0.4 * np.array([3, -2, 1, 2, -3, 2, -1, -2])
    x = rfs.Adc(bits=14, nsd=-154, jitter_fs=55, skews_fs=skews, seed=2).sample([(f, -3)], n_adc)
    y = x * np.exp(-2j * np.pi * np.arange(n_adc) / 4)          # NCO at fs/4 = 1228.8 MHz
    spec = np.fft.fft(y)
    half = n_adc // 2                                           # an ideal decimate-by-2 filter
    kept = np.concatenate([spec[: half // 2], spec[-half // 2:]])
    z = np.fft.ifft(kept)                                       # half the points: this also doubles the level
    w = rfs.blackman_harris(half)
    level = np.fft.fftshift(20 * np.log10(np.abs(np.fft.fft(z * w)) / w.sum() + 1e-15))
    thin, m = peaks_per_column(level, 2048)
    return {"settings": "CF 1228.8 MHz · SPAN 2457.6 MHz · N 32768 · tone at 1500 MHz, -3 dBFS",
            "x": {"label": "RF frequency (MHz)", "min": 0, "max": 2457.6}, "y": {"label": "dBFS per bin", "min": -115, "max": 5},
            "series": [{"name": "capture", "x0": 0, "dx": FS / 2 / 2048, "y": r(thin, 1)}],
            "marks": [{"x": 1500, "y": -3, "label": "tone"}, {"x": 957.6, "y": float(round(thin[796:800].max(), 1)), "label": "mirror line"}]}


# ------------------------------------------------------------------ module 3
def ideal_and_real():
    n, a = 4096, 32
    f = rfs.on_bin(3500, FS, n * a)
    ideal = rfs.Adc(bits=14, seed=3).sample([(f, -1)], n * a)
    real = rfs.Adc(bits=14, nsd=ds926.NSD_IDLE, jitter_fs=51, hd2=-58, hd3=-69, seed=3).sample([(f, -1)], n * a)
    return {"settings": "4915.2 MSPS · N 4096 · 32 AVERAGES · 3500 MHz tone, -1 dBFS",
            "x": {"label": "Frequency in the first zone (MHz)", "min": 0, "max": FS / 2}, "y": {"label": "dBFS per bin", "min": -130, "max": 5},
            "series": [{"name": "Gen 3 model", **trace(real, n, a)}, {"name": "ideal 14-bit", **trace(ideal, n, a)}],
            "marks": [{"x": 1415.2, "y": -1, "label": "tone"}, {"x": 2084.8, "y": -60, "label": "HD2"}, {"x": 669.6, "y": -72, "label": "HD3"}]}


# ------------------------------------------------------------------ module 4
def snr_and_jitter():
    f = np.geomspace(100, 10000, 121)
    bw = 10 * math.log10(FS * 1e6 / 2)
    floor = -ds926.NSD_IDLE - bw
    s = [{"name": f"{t} fs", "x": r(f, 1), "y": r([jitter.total_snr_db(floor, jitter.jitter_snr_db(x * 1e6, t)) for x in f])}
         for t in (25, 50, 100, 200)]
    s.append({"name": "100 fs, no other noise", "x": r(f, 1), "y": r([jitter.jitter_snr_db(x * 1e6, 100) for x in f]), "dash": True})
    return {"settings": f"FULL-SCALE SINE · NOISE OVER {FS / 2:.1f} MHz · CONVERTER NOISE -154 dBFS/Hz",
            "x": {"label": "Input frequency (MHz)", "log": True, "min": 100, "max": 10000}, "y": {"label": "SNR (dB)", "min": 35, "max": 70}, "series": s}


def nsd_fit():
    f = np.linspace(100, 6000, 119)

    def model(t):
        bw = 10 * math.log10(ds926.FS_MSPS * 1e6 / 2)
        return [rfs.power_sum(ds926.NSD_IDLE, -1 - jitter.jitter_snr_db(x * 1e6, t) - bw) for x in f]
    pts = lambda t: {"x": list(t), "y": list(t.values()), "style": "points"}
    return {"settings": "DS926 TYPICAL · DUAL TILE, 5.0 GSPS · TONE AT -1 dBFS",
            "x": {"label": "Input frequency (MHz)", "min": 0, "max": 6000}, "y": {"label": "Noise density (dBFS/Hz)", "min": -155, "max": -143},
            "series": [{"name": "external clock", **pts(ds926.NSD_EXTERNAL_CLOCK)}, {"name": "internal PLL", **pts(ds926.NSD_INTERNAL_PLL)},
                       {"name": "-154 and 55 fs", "x": r(f, 1), "y": r(model(55))}, {"name": "-154 and 78 fs", "x": r(f, 1), "y": r(model(78)), "dash": True}]}


def phase_noise():
    m = ds926.PLL_PHASE_NOISE
    up = 20 * math.log10(FS / 1000)
    return {"settings": "DS926 TYPICAL · RF-ADC PLL · 245.76 MHz REFERENCE",
            "x": {"label": "Offset from the carrier (Hz)", "log": True, "min": 1e5, "max": 1e7}, "y": {"label": "Phase noise (dBc/Hz)", "min": -155, "max": -105},
            "series": [{"name": "at 1 GHz", "x": [p[0] for p in m], "y": [p[1] for p in m]},
                       {"name": "the same jitter at 4.9152 GHz", "x": [p[0] for p in m], "y": r([p[1] + up for p in m]), "dash": True}]}


# ------------------------------------------------------------------ module 5
def spur_map():
    """Spectra while the tone steps from 1180 to 1420 MHz: every family of spur has its own slope."""
    n, cols = 1 << 14, 384
    rng = np.random.default_rng(5)
    adc = dict(nsd=-154, hd2=-58, hd3=-55, offsets=5e-4 * rng.standard_normal(8), gains=1 + 9e-4 * rng.standard_normal(8))
    rows = []
    for i, f in enumerate(np.linspace(1180, 1420, 61)):
        x = rfs.Adc(seed=i, **adc).sample([(rfs.on_bin(f, FS, n), -3), (2140.0, -60)], n)
        _, p = rfs.spectrum(x)
        level, _ = peaks_per_column(rfs.db(p[: n // 2]), cols)
        rows.append([int(round(v)) for v in level])
    return {"settings": "4915.2 MSPS · N 16384 · tone stepped from 1180 to 1420 MHz",
            "x": {"label": "Frequency in the capture (MHz)"}, "y": {"label": "Input tone (MHz)"},
            "heat": {"z": rows, "x0": 0, "x1": FS / 2, "y0": 1180, "y1": 1420, "zmin": -105, "zmax": -45, "label": "dBFS per bin"}}


def im3_levels():
    level = [-26, -16, -9, -7]
    dbc = [-75, -81, -76, -72]                  # DS926 typical, 3.5 GHz, two tones 20 MHz apart
    line = np.linspace(-30, 0, 31)
    return {"settings": "DS926 TYPICAL · DUAL TILE, 5.0 GSPS · 3.5 GHz · TWO EQUAL TONES",
            "x": {"label": "Level of each tone (dBFS)", "min": -30, "max": 0}, "y": {"label": "IM3 product (dBFS)", "min": -140, "max": -50},
            "series": [{"name": "data sheet", "x": level, "y": [a + b for a, b in zip(level, dbc)], "style": "points"},
                       {"name": "3 dB per dB", "x": r(line, 1), "y": r(3 * line - 58, 1)}]}


# ------------------------------------------------------------------ module 6
def band_filter():
    f = np.linspace(0, 6000, 1201)
    s = [{"name": f"{k} resonators", "x": r(f, 1), "y": r([-min(check_plan.Setting("", (3300, 4200), k, 0, 1, True).rejection_db(x), 130) for x in f], 1)}
         for k in (3, 5)]
    return {"settings": "3300 to 4200 MHz · CHEBYSHEV, 0.1 dB RIPPLE · 4915.2 MSPS",
            "x": {"label": "Input frequency (MHz)", "min": 0, "max": 6000}, "y": {"label": "Filter response (dB)", "min": -100, "max": 5}, "series": s,
            "bands": [{"x0": 715.2, "x1": 1615.2, "label": "folds onto it"}, {"x0": 3300, "x1": 4200, "label": "wanted"}, {"x0": 5630.4, "x1": 6000, "label": "folds"}],
            "lines": [{"y": -60, "label": "60 dB"}]}


# ------------------------------------------------------------------ module 7
def dac_shapes():
    f = np.linspace(10, 9820, 491)
    flat = [dac.nrz_db(x) + dac.inverse_sinc_db(x) if x <= FS / 2 else None for x in f]
    clip = lambda v: [max(a, -45) for a in v]
    return {"settings": "4915.2 MSPS · LEVEL AGAINST A DAC WITH NO ROLL-OFF",
            "x": {"label": "Output frequency (MHz)", "min": 0, "max": 9830.4}, "y": {"label": "Level (dB)", "min": -40, "max": 3},
            "series": [{"name": "NRZ", "x": r(f, 1), "y": r(clip([dac.nrz_db(x) for x in f]))},
                       {"name": "mix mode", "x": r(f, 1), "y": r(clip([dac.mix_db(x) for x in f]))},
                       {"name": "NRZ with inverse sinc", "x": r(f, 1), "y": r(flat), "dash": True}],
            "bands": [{"x0": 0, "x1": 2457.6, "label": "zone 1"}, {"x0": 2457.6, "x1": 4915.2, "label": "zone 2"}]}


def dac_screen():
    """What an analyzer shows at the output: 1800 MHz samples, NRZ, plus a noise floor."""
    rng = np.random.default_rng(6)
    f = np.linspace(0, 8000, 1601)
    y = -78 + 10 * np.log10(rng.exponential(size=f.size) * 0.5 + 0.5)
    got = dac.simulate(1800)
    for line, level in got.items():
        y = np.maximum(y, -3 + level - (2 * (f - line) / 12) ** 2 * 3)
    return {"settings": "START 0 · STOP 8 GHz · RBW 3 MHz · REF 0 dBm",
            "x": {"label": "Frequency (MHz)", "min": 0, "max": 8000}, "y": {"label": "dBm", "min": -90, "max": 5},
            "series": [{"name": "trace", "x": r(f, 1), "y": r(y, 1)}]}


# ------------------------------------------------------------------ module 8
def gain_tradeoff():
    front = np.arange(0, 51, 1.0)
    adc_nf = cascade.adc_noise_figure(1, ds926.NSD_IDLE)
    nf = [cascade.friis([cascade.Stage("front end", g, 3), cascade.Stage("RF-ADC", 0, adc_nf)]) for g in front]
    dr = [1 - g - cascade.sensitivity_dbm(n, 1e6, 0) for g, n in zip(front, nf)]
    return {"settings": "FRONT END NF 3 dB · RF-ADC NF 21 dB · FULL SCALE +1 dBm · 1 MHz CHANNEL",
            "x": {"label": "Gain in front of the RF-ADC (dB)", "min": 0, "max": 50}, "y": {"label": "dB", "min": 0, "max": 100},
            "series": [{"name": "noise figure of the receiver", "x": r(front, 0), "y": r(nf)},
                       {"name": "full scale above the noise, 1 MHz", "x": r(front, 0), "y": r(dr)}]}


# ------------------------------------------------------------------ module 9
def sa_trace(**kw):
    sa = analyzer.Analyzer(**kw)
    f = np.linspace(*analyzer.SPAN, analyzer.POINTS)
    return {"x": r(f, 3), "y": r(10 * np.log10(sa.sweep(20).mean(axis=1)), 1)}


def sa_rbw():
    return {"settings": "CF 2400.5 MHz · SPAN 11 MHz · ATT 10 dB · RMS DETECTOR",
            "x": {"label": "Frequency (MHz)", "min": 2395, "max": 2406}, "y": {"label": "dBm", "min": -115, "max": 0},
            "series": [{"name": "RBW 100 kHz", **sa_trace(rbw_khz=100)}, {"name": "RBW 10 kHz", **sa_trace(rbw_khz=10)}]}


def sa_attenuator():
    return {"settings": "CF 2400.5 MHz · SPAN 11 MHz · RBW 10 kHz · RMS DETECTOR",
            "x": {"label": "Frequency (MHz)", "min": 2395, "max": 2406}, "y": {"label": "dBm", "min": -115, "max": 0},
            "series": [{"name": "attenuator 0 dB", **sa_trace(rbw_khz=10, atten_db=0)}, {"name": "attenuator 20 dB", **sa_trace(rbw_khz=10, atten_db=20)}]}


# ------------------------------------------------------------------ module 10
def capstone_ghost():
    """The output of a one-filter plan with the right gain: five lines, and only three signals."""
    p = check_plan.Plan(LABS / "receiver-plan" / "solution" / "plan.json")
    s = check_plan.Setting("whole band", (3290, 4210), 6, 1165.2, 4, True)
    n, a = 1 << 14, 16
    to_dbfs = p.gain - ds926.FULL_SCALE_DBM
    tones = [(f, dbm - s.rejection_db(f) + to_dbfs, 0.3 + i) for i, (f, dbm, _) in enumerate(check_plan.SCENE)]
    nsd = rfs.power_sum(cascade.dbv(cascade.lin(cascade.friis(p.stages)) + p.folded_noise()) + cascade.KT_DBM_HZ + to_dbfs, ds926.NSD_IDLE)
    x = rfs.Adc(bits=14, nsd=nsd, jitter_fs=75, hd2=ds926.at(ds926.HD2, 4150) + 1, hd3=ds926.at(ds926.HD3, 4150) + 2,
                ref_spur=(p.ref, ds926.PLL_REF_SPUR_NEAR), seed=8).sample(tones, n * a)
    _, pw = rfs.spectrum(x, a)
    f = FS - np.arange(n // 2 + 1) * FS / n
    level = rfs.db(pw) - to_dbfs
    keep = (f >= 3300) & (f <= 4200)
    fk, lv = f[keep][::-1], level[keep][::-1]
    m = len(lv) // 1000
    lv = lv[: m * 1000].reshape(1000, m)
    at = fk[: m * 1000].reshape(1000, m)
    pick = lv.argmax(axis=1)
    return {"settings": "3300 to 4200 MHz · LEVEL AT THE CONNECTOR · 300 kHz BINS · 16 AVERAGES",
            "x": {"label": "RF frequency (MHz)", "min": 3300, "max": 4200}, "y": {"label": "dBm per bin", "min": -125, "max": -25},
            "series": [{"name": "receiver output", "x": r(at[np.arange(1000), pick], 1), "y": r(lv.max(axis=1), 1)}]}


FIGURES = {"zone-sweep": zone_sweep, "mirror-line": mirror_line, "ideal-and-real": ideal_and_real, "snr-and-jitter": snr_and_jitter,
           "nsd-fit": nsd_fit, "phase-noise": phase_noise, "spur-map": spur_map, "im3-levels": im3_levels, "band-filter": band_filter,
           "dac-shapes": dac_shapes, "dac-screen": dac_screen, "gain-tradeoff": gain_tradeoff, "sa-rbw": sa_rbw,
           "sa-attenuator": sa_attenuator, "capstone-ghost": capstone_ghost}

if __name__ == "__main__":
    for name, make in FIGURES.items():
        path = HERE / f"{name}.json"
        path.write_text(json.dumps(make(), separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{path.name:<24}{path.stat().st_size / 1024:7.1f} kB")
