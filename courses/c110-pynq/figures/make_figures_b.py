#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild the figures of 110 modules 7 to 13: python3 figures/make_figures_b.py

Each function returns the JSON one <Plot> draws, made with the code of the labs: the RF-DC model,
the sample-order faults, the clock arithmetic, the frame watch and the capstone's golden model.
Everything here is computed or simulated. Nothing was measured on a board. Noise is seeded.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / d) for d in ("rfdc-model", "capture-overlay", "clock-files", "dashboard",
                                         "dashboard/solution", "spectrum-analyzer")]
import clock_error  # noqa: E402
import fake_core  # noqa: E402
import frames  # noqa: E402
import rfdc_model as rm  # noqa: E402
import thin  # noqa: E402
from rfsocu_capture import samples  # noqa: E402

import acceptance  # noqa: E402  capstone/model


def r(x, nd=2):
    return [round(float(v), nd) for v in np.asarray(x)]


def peaks(x, y, columns=600):
    """Thin a long spectrum for the page, keeping every line."""
    a, b = thin.thin_peak(x, y, columns)
    return r(a, 3), r(b)


def stored_not_applied():
    """The 1000 MHz tone on an axis built from MixerSettings['Freq'], before and after the event."""
    b = rm.Rfdc().adc_tiles[2].blocks[1]
    b.MixerSettings["Freq"] = -1228.8
    b.UpdateEvent(rm.EVENT_MIXER)
    out = []
    for name, event in (("Freq written, no event", False), ("after UpdateEvent", True)):
        b.MixerSettings["Freq"] = -1600.0
        if event:
            b.UpdateEvent(rm.EVENT_MIXER)
        x = b.capture([(1000.0, 0.5)])
        f, y = samples.spectrum(x)
        px, py = peaks(-b.MixerSettings["Freq"] + f * 2457.6, y)
        out.append({"name": name, "x": px, "y": py})
    return {
        "settings": "FREQ = -1600 · 2457.6 MSPS I/Q · 4096 SAMPLES · SIMULATED",
        "x": {"label": "RF frequency, from MixerSettings (MHz)", "min": 400, "max": 2800},
        "y": {"label": "dBFS", "min": -120, "max": 0},
        "series": out,
        "marks": [{"x": 1000, "label": "where the tone really is"}],
    }


def sample_order():
    """A +40 MHz tone with three faults in the order of the samples. A quarter of full scale, because
    a real tone at an RF-ADC keeps only half its amplitude in the I/Q samples."""
    x = 0.25 * samples.tone(40 / samples.FS, 8192, seed=1)
    out = []
    for fault in ("mirrored", "half-band", "pair-swap"):
        f, y = samples.spectrum(samples.break_it(x, fault))
        px, py = peaks(f * samples.FS, y, 512)
        out.append({"name": fault, "x": px, "y": py})
    return {
        "settings": "ONE TONE AT +40 MHZ · 307.2 MSPS I/Q · 8192 SAMPLES · SIMULATED",
        "x": {"label": "Offset from the centre (MHz)", "min": -153.6, "max": 153.6},
        "y": {"label": "dBFS", "min": -130, "max": 5},
        "series": out,
        "marks": [{"x": 40, "label": "the tone"}],
    }


def two_lines():
    """The evidence of a gut check: a 20 MHz tone whose pairs of samples are exchanged."""
    f, y = samples.spectrum(samples.break_it(0.25 * samples.tone(20 / samples.FS, 8192, seed=2), "pair-swap"))
    px, py = peaks(f * samples.FS, y, 1024)
    return {
        "settings": "1 TONE SENT · 307.2 MSPS I/Q · 8192 SAMPLES · SIMULATED",
        "x": {"label": "Offset from the centre (MHz)", "min": -153.6, "max": 153.6},
        "y": {"label": "dBFS", "min": -130, "max": 5},
        "series": [{"name": "capture", "x": px, "y": py}],
    }


def reference_error():
    """How far off a generator's tone reads when the tile's reference is not the assumed one."""
    f = np.linspace(0, 2400, 121)
    series = [{"name": name, "x": r(f, 1), "y": r([clock_error.reading(x, clock_error.true_rate(ref)) - x for x in f], 4)}
              for name, ref in (("500 MHz instead of 491.52", 500.0), ("491.52 MHz, 10 ppm high", 491.52 * (1 + 10e-6)))]
    return {
        "settings": "ASSUMED 4915.2 MSPS · GENERATOR IS RIGHT · COMPUTED",
        "x": {"label": "Generator frequency (MHz)", "min": 0, "max": 2400},
        "y": {"label": "Reading minus truth (MHz)", "min": -45, "max": 5},
        "series": series,
    }


def thinning():
    """The same spectrum drawn with one bin in four, and with the strongest of each four."""
    core, an = fake_core.fake_analyzer(tones=[(1300.05, 0.25)])
    mhz, db, _ = an.frame(64)
    near = np.abs(mhz - 1300) < 6
    ax, ay = thin.every_nth(mhz, db, 1024)
    bx, by = thin.thin_peak(mhz, db, 1024)
    ka, kb = np.abs(ax - 1300) < 6, np.abs(bx - 1300) < 6
    return {
        "settings": "4096 BINS · 64 AVERAGES · 1024 COLUMNS · SIMULATED",
        "x": {"label": "RF frequency (MHz)", "min": 1294, "max": 1306},
        "y": {"label": "dBFS", "min": -115, "max": 0},
        "series": [
            {"name": "all bins", "x": r(mhz[near], 3), "y": r(db[near]), "style": "points"},
            {"name": "every 4th bin", "x": r(ax[ka], 3), "y": r(ay[ka])},
            {"name": "strongest of 4", "x": r(bx[kb], 3), "y": r(by[kb])},
        ],
    }


def same_or_not():
    """The evidence of a gut check: two live averages of 1024 frames, one after the other."""
    rng = np.random.default_rng(11)
    a, b = (10 * np.log10(frames.noise_average(rng, 1024, 400) / 2**30) - 104 for _ in range(2))
    k = np.arange(400)
    return {
        "settings": "1024 AVERAGES A FRAME · 400 BINS OF FLOOR · SIMULATED",
        "x": {"label": "Bin", "min": 0, "max": 400},
        "y": {"label": "dBFS per bin", "min": -120, "max": -90},
        "series": [{"name": "frame 500", "x": r(k, 0), "y": r(a, 3)}, {"name": "frame 501", "x": r(k, 0), "y": r(b, 3)}],
    }


def analyzer_tone():
    """What the finished instrument shows for the acceptance tone."""
    core, an = fake_core.fake_analyzer(tones=[(acceptance.TONE_MHZ, 0.25)])
    mhz, db, _ = an.frame(256)
    px, py = peaks(mhz, db, 1024)
    return {
        "settings": "CF 1228.8 MHZ · SPAN 307.2 MHZ · RBW 112.5 KHZ · 256 AVERAGES · SIMULATED",
        "x": {"label": "RF frequency (MHz)", "min": 1075.2, "max": 1382.4},
        "y": {"label": "dBFS", "min": -115, "max": 0},
        "series": [{"name": "power window", "x": px, "y": py}],
        "bands": [{"x0": 1105.92, "x1": 1351.68, "label": "passband"}],
    }


def leak_shape():
    """The evidence of a gut check: a clean tone halfway between two bins, close up."""
    core, an = fake_core.fake_analyzer(tones=[(1300.0125, 0.25)])
    mhz, db, _ = an.frame(256)
    near = np.abs(mhz - 1300) < 1.2
    return {
        "settings": "CF 1228.8 MHZ · BIN 75 KHZ · HANN · 256 AVERAGES · SIMULATED",
        "x": {"label": "RF frequency (MHz)", "min": 1298.8, "max": 1301.2},
        "y": {"label": "dBFS", "min": -115, "max": 0},
        "series": [{"name": "power window", "x": r(mhz[near], 4), "y": r(db[near]), "style": "stem"}],
    }


FIGURES = {
    "stored-not-applied": stored_not_applied, "sample-order": sample_order, "two-lines": two_lines,
    "reference-error": reference_error, "thinning": thinning, "same-or-not": same_or_not,
    "analyzer-tone": analyzer_tone, "leak-shape": leak_shape,
}

if __name__ == "__main__":
    for name, make in FIGURES.items():
        (HERE / f"{name}.json").write_text(json.dumps(make(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(name)
