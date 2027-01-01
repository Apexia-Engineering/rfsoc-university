#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild the figures of modules 1 to 5: python3 figures/make_figures_a.py. Needs NumPy.

shift-schedules.json, shift-cliff.json: the integer model of labs/casper-dsp.
late-snapshots.json: two snapshots of the simulated board of labs/sim-spec, triggered apart.
half-words.json: the BRAM words of the same board, read as 32-bit numbers.
four-and-four.json: q1 to q4 from one accumulation, q5 to q8 from the next, with 1.5 dB more noise.
clock-error.json: the clock search of labs/platform-clock for every whole megahertz.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / d) for d in ("casper-dsp", "decode", "decode/solution", "sim-spec", "platform-clock")]
import casper_dsp as dsp  # noqa: E402
from clockplan import plan  # noqa: E402


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, separators=(",", ":")) + "\n", encoding="utf-8")


def rounded(v, digits: int = 1) -> list:
    return [round(float(x), digits) for x in v]


def shift_schedules() -> None:
    """One tone and quiet noise through an 18-bit, 2048-point FFT. Levels referred to the input."""
    show = slice(0, 700)
    names = {0b00000000000: "never halve", 0b11111111111: "halve at every stage", 0b10101010101: "halve at every second stage"}
    series = []
    for sched, name in names.items():
        spec = np.maximum(dsp.report(sched, tone_dbfs=-36.0, noise_dbfs=-82.0, bits=18, frames=32)["spectrum"], -139)
        series.append({"name": name, "x0": 0, "dx": 1, "y": rounded(spec[show]), "style": "line"})
    save("shift-schedules", {
        "settings": "2048-POINT FFT · 18 BITS · TONE -36 dBFS · NOISE -82 dBFS · 32 SPECTRA",
        "x": {"label": "Channel", "min": 0, "max": 700},
        "y": {"label": "Level, referred to the input (dBFS)", "min": -140, "max": -30}, "series": series})


def spread(ones: int, stages: int = 11) -> int:
    """`ones` halvings, spread evenly over the stages."""
    return sum(1 << int((i + 0.5) * stages / ones) for i in range(ones)) if ones else 0


def shift_cliff() -> None:
    rng, series = np.random.default_rng(3), []
    for level in (-20, -40, -60):
        x = (rng.standard_normal((32, 2048)) + 1j * rng.standard_normal((32, 2048))) / np.sqrt(2) * 10 ** (level / 20)
        re, im, y = dsp.quantize(x.real, 18), dsp.quantize(x.imag, 18), []
        for ones in range(12):
            xr, xi, _ = dsp.fft(re, im, spread(ones), 18)
            want = dsp.ideal(re, im, spread(ones))
            y.append(10 * np.log10((abs(want) ** 2).mean() / (abs(xr + 1j * xi - want) ** 2).mean()))
        series.append({"name": f"noise at {level} dBFS".replace("-", "−"), "x0": 0, "dx": 1, "y": rounded(np.maximum(y, -2)), "style": "line"})
    save("shift-cliff", {
        "settings": "2048-POINT FFT · 18 BITS · NOISE IN · HALVINGS SPREAD EVENLY",
        "x": {"label": "Stages that halve (ones in the shift word)", "min": 0, "max": 11},
        "y": {"label": "Signal to arithmetic error (dB)", "min": -5, "max": 90}, "series": series})


def late_snapshots() -> None:
    import decode
    from mistakes import running_board, snapshots
    series = []
    for together, name in ((False, "triggered one after the other"), (True, "one trigger for both")):
        board, fpga = running_board()
        x = decode.iq(*snapshots(board, fpga, together))[:65536]
        power = np.abs(np.fft.fft(x * np.hanning(65536))) ** 2
        level = 10 * np.log10(power.reshape(512, 128).max(axis=1) / (np.hanning(65536).sum() ** 2))      # keep the peaks
        mhz = 983.04 + (np.fft.fftfreq(512) + 0.5 / 512) * 1966.08
        at = np.argsort(mhz)
        series.append({"name": name, "x": rounded(mhz[at], 2), "y": rounded(level[at]), "style": "line"})
    save("late-snapshots", {
        "settings": "65,536 SAMPLES · 1966.08 MSPS · HANN · PEAK OF 128 BINS",
        "x": {"label": "Frequency (MHz)", "min": 0, "max": 1966}, "y": {"label": "Level (dBFS)", "min": -110, "max": -10}, "series": series})


def half_words() -> None:
    import struct

    from mistakes import running_board
    _, fpga = running_board()
    ports = [struct.unpack(">512I", fpga.read(f"q{i}", 2048)) for i in range(1, 9)]
    joined = np.array(ports, float).T.reshape(-1)
    save("half-words", {
        "settings": "THE EIGHT BRAMS READ AS 32-BIT WORDS · CHANNELS DEALT OUT",
        "x": {"label": "Point number", "min": 0, "max": 96}, "y": {"label": "Value (millions)", "min": 0, "max": 10},
        "series": [{"name": "as plotted by the script", "x0": 0, "dx": 1, "y": rounded(joined[:96] / 1e6, 3), "style": "line"}]})


def four_and_four() -> None:
    import decode
    from mistakes import running_board
    _, fpga = running_board()
    _, old = decode.spectrum(fpga)
    new = old * 10 ** 0.15
    lane = np.arange(2048) % 8
    level = 10 * np.log10(np.where(lane < 4, old, new) * 2.0**-34 / 0.252 / 2**18)
    save("four-and-four", {
        "settings": "ONE READ OF q1 TO q8 · INTERLEAVED · 262,144 SPECTRA",
        "x": {"label": "Channel", "min": 600, "max": 648}, "y": {"label": "Level (dBFS)", "min": -83, "max": -78},
        "series": [{"name": "as read", "x": list(range(600, 649)), "y": rounded(level[600:649], 2), "style": "points"}]})


def clock_error() -> None:
    asked = list(range(150, 401))
    save("clock-error", {
        "settings": "INPUT 122.88 MHz · EVERY WHOLE MEGAHERTZ",
        "x": {"label": "User IP Clock Rate you type (MHz)", "min": 150, "max": 400},
        "y": {"label": "Error of the clock you get (%)", "min": -2, "max": 2},
        "series": [{"name": "nearest clock", "x": asked, "y": rounded([plan(122.88, f).error_percent for f in asked], 3), "style": "line"}],
        "marks": [{"x": 250, "y": round(plan(122.88, 250).error_percent, 2), "label": "250: +1.58 %"}]})


if __name__ == "__main__":
    shift_schedules()
    shift_cliff()
    late_snapshots()
    half_words()
    four_and_four()
    clock_error()
