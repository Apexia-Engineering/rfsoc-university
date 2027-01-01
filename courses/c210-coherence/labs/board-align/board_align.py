#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Measure, align and watch every RF-ADC channel of a ZCU208 (8) or ZCU216 (16).

    python3 board_align.py --board    [--save run1.json] [--freeze]
    python3 board_align.py --simulate [--shifted] [--cables 2] [--save run2.json]
    python3 board_align.py --board --separate                   move the leads between two runs
    python3 board_align.py --solve run1.json run2.json          the same from two saved runs
    python3 board_align.py --board --watch 60 --log drift.csv   a line every 10 s for 60 minutes

The board part uses the fine mixer overlay of https://github.com/strath-sdr/rfsoc_mts. All DACs play
one waveform memory, and one trigger captures every ADC: complex samples at 500 MSPS around the NCO.
We fill the memory with a comb of nine tones. The memory holds a whole number of cycles of each, so
every tone sits on one FFT bin of a capture. Channels without a cable are found and left out.

A capture sees DAC, wiring and ADC together. Two captures with the ADC leads moved one channel along
take them apart, exactly as for a splitter (module 5). --separate does both without reloading the
overlay, and silences the DACs while you move the leads.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB.parent), str(LAB.parent / "frac-delay")]
import c210lab  # noqa: E402
import fd  # noqa: E402

os.environ.setdefault("C210_SRC", "work")
aligner = c210lab.load(LAB.parent / "align" / "tests" / "x", "aligner")
calsig = c210lab.load(LAB.parent / "cal-signals" / "tests" / "x", "calsig")

CLIP = 0.5          # a real signal keeps half its amplitude in I/Q samples, so the ADC is full at 0.5
FC = 750.0                                                       # MHz: first zone on both boards
OFFSETS = np.array([-155.0, -125, -95, -65, -15, 25, 55, 115, 155])          # MHz from FC


def comb(n, fs, peak=16000, seed=7):
    """(samples, frequencies): one period of the comb, peak on I or Q of `peak` counts.

    Bins are odd, so no tone lands on FC itself, which is a multiple of fs/16 where the ADC's own
    calibration is blind.
    """
    k = np.array([2 * round((f / fs * n - 1) / 2) + 1 for f in OFFSETS])
    rng, best = np.random.default_rng(seed), None
    for _ in range(20):                                           # start phases with a low peak
        x = np.exp(2j * np.pi * (np.outer(np.arange(n), k) / n + rng.random(len(k)))).sum(axis=1)
        top = max(np.abs(x.real).max(), np.abs(x.imag).max())
        if best is None or top < best[0]:
            best = (top, x)
    return best[1] / best[0] * peak, FC + k * fs / n, k


class Board:
    """All ADC channels through the rfsoc_mts overlay."""

    def __init__(self, fc=FC):
        from rfsoc_mts.overlay import Overlay

        self.ol = Overlay(bitfile_name="mts-mixers.xsa", dac_mts_tiles=0b1111, adc_mts_tiles=0b1111,
                          sync_on_init=False)
        self.ol.configure_rfdcs(dac_freq=fc, adc_freq=fc)
        self.ol.mts.mts_sync()                     # tiles, then all NCOs on one SYSREF edge
        block = self.ol.adc_reftile.blocks[0]
        self.fs = block.BlockStatus["SamplingFreq"] * 1e3 / block.DecimationFactor
        self.names = [h.replace("adc_", "") for h in self.ol.signal_capture.bram_hierarchies]
        self.n = self.ol.signal_capture.length // 2
        self.ol.signal_player.disable()
        self.ol.signal_player.load_signal(comb(self.ol.signal_player.length // 2, self.fs)[0])
        self.ol.signal_player.enable()

    def move_leads(self):
        self.ol.signal_player.disable()
        input("DACs are silent. Move every ADC lead pair one channel along, the last one to the first. Enter: ")
        self.ol.signal_player.enable()
        time.sleep(0.1)

    def capture(self):
        return self.ol.signal_capture.capture_adc(iq=True) / 32768.0

    def freeze(self, on):
        tiles = self.ol.mts.adc_dict["Tiles"]
        blocks = [self.ol.rfdc.adc_tiles[t].blocks[b] for t, d in tiles.items() for b in d["Blocks"]]
        for b in blocks:
            b.CalFreeze = {"DisableFreezePin": 1, "FreezeCalibration": int(on)}
        time.sleep(0.01)
        print("calibration frozen:", [b.CalFreeze["CalFrozen"] for b in blocks])


class Simulated:
    """Stands in for a ZCU208. The sizes of its errors are choices, not measurements."""

    def __init__(self, shifted=False, channels=8, seed=3, connected=None):
        rng = np.random.default_rng(seed)
        self.fs, self.n = 500.0, 4096
        self.names = [f"{t}{b}" for t in range(channels // 2) for b in (0, 2)]
        self.chan = self._errors(rng, channels, 25.0, 0.3)
        self.wire = self._errors(rng, channels, 40.0, 0.4)            # DAC, leads and DC blocks
        self.rng = np.random.default_rng(seed + 10 + shifted)
        self.x = np.fft.fft(comb(self.n, self.fs)[0] / 32768.0) * 10 ** (-10 / 20)
        self.on = connected or channels                                # only the first ones have a cable
        if shifted:
            self.move_leads()

    def move_leads(self):
        n = self.on
        self.wire = [np.concatenate((np.roll(v[:n], -1), v[n:])) for v in self.wire]

    @staticmethod
    def _errors(rng, n, ps, db):
        return rng.uniform(-ps, ps, n), rng.normal(0, db, n)

    def capture(self):
        b = np.fft.fftfreq(self.n, 1 / self.fs)
        start = self.rng.integers(self.n)                              # the DAC memory runs freely
        out = []
        for i in range(len(self.names)):
            delay = self.chan[0][i] + self.wire[0][i] + self.rng.normal(0, 0.010)
            gain = self.chan[1][i] + self.wire[1][i]
            h = 10 ** (gain / 20) * np.exp(-2j * np.pi * (FC + b) * delay * 1e-6 + 2j * np.pi * b / self.fs * start)
            # DS926's -154 dBFS/Hz. We skip the 6 dB that tone and noise both lose in I/Q samples.
            noise = self.rng.normal(size=self.n) + 1j * self.rng.normal(size=self.n)
            level = 10 ** ((-154 + 10 * np.log10(self.fs * 1e6)) / 20) / np.sqrt(2)
            y = np.fft.ifft(self.x * h * (i < self.on)) + level * noise
            out.append((np.rint(y.real * 32768) + 1j * np.rint(y.imag * 32768)) / 32768)
        return np.array(out)

    def freeze(self, on):
        pass


def spectrum(y, k):
    """(tone amplitudes, noise power per bin) of each channel of one capture."""
    spec = np.fft.fft(y, axis=1) / y.shape[1]
    empty = np.setdiff1d(np.arange(20, int(0.4 * y.shape[1])), k % y.shape[1])
    return spec[:, k], np.mean(np.abs(spec[:, empty]) ** 2, axis=1)


def connected(source):
    """Indices of the channels in which every tone stands at least 20 dB above the noise of its bin."""
    tones, floor = spectrum(source.capture(), comb(source.n, source.fs)[2])
    live = np.flatnonzero((np.abs(tones) ** 2).min(axis=1) > 100 * floor)
    if len(live) < 2:
        raise ValueError(f"{len(live)} channels carry the comb. Two are needed to compare anything")
    return live


def measure(source, captures=32, live=None):
    """Average ratio of every connected channel to the first one, with scatter, noise limit and peak."""
    _, f, k = comb(source.n, source.fs)
    live = connected(source) if live is None else live
    names = [source.names[i] for i in live]
    mid = len(k) // 2
    ratios, limits, peak = [], [], 0.0
    for _ in range(captures):
        y = source.capture()[live]
        for i in range(1, len(y)):
            if np.array_equal(y[i], y[0]):
                raise ValueError(f"channels {names[0]} and {names[i]} hold the same samples")
        peak = np.maximum(peak, np.abs(y).max(axis=1))
        tones, floor = spectrum(y, k)
        ratios.append(tones / tones[0])
        snr = np.abs(tones[:, mid]) ** 2 / floor
        limits.append(np.sqrt(1 / (2 * snr) + 1 / (2 * snr[0])))
    ratios = np.array(ratios)
    mean = ratios.mean(axis=0)
    scatter = np.degrees(np.angle(ratios[:, :, mid] / mean[:, mid]).std(axis=0))
    return {"names": names, "missing": [n for n in source.names if n not in names], "live": live, "fs": source.fs,
            "f": f, "ratio": mean, "scatter": scatter, "limit": np.degrees(np.mean(limits, axis=0)), "peak": peak}


def report(r):
    print(f"{len(r['names'])} channels at {r['fs']:g} MSPS, {len(r['f'])} tones around {FC:g} MHz, against channel {r['names'][0]}")
    print(f"{'channel':>8s}{'phase':>11s}{'delay':>11s}{'gain':>9s}{'scatter':>11s}{'noise limit':>13s}")
    for i, name in enumerate(r["names"]):
        gain, _, phase, delay = aligner.describe(r["f"], r["ratio"][i], FC)
        turn = (phase + 180) % 360 - 180
        print(f"{name:>8s}{turn:9.2f} deg{delay * 1e6:8.2f} ps{gain:6.2f} dB{r['scatter'][i]:8.4f} deg{r['limit'][i] if i else 0:10.4f} deg")
    if r["missing"]:
        print("no comb in:", ", ".join(r["missing"]))
    low, high = 20 * np.log10(r["peak"].min() / CLIP), 20 * np.log10(r["peak"].max() / CLIP)
    print(f"peaks {low:.1f} to {high:.1f} dB from the level at which the ADC clips" + ("   TOO HIGH" if high > -1 else ""))


def apply(r, source):
    """Solve for shifts and taps, correct a NEW capture in software, and return its worst errors."""
    shifts, taps = aligner.solve(r["f"], r["ratio"], FC, r["fs"])
    _, _, k = comb(source.n, source.fs)
    y = source.capture()[r["live"]]
    nu = np.fft.fftfreq(source.n)
    fixed = []
    for i in range(len(y)):
        h = (taps[i][0] + 1j * taps[i][1]) / 2**fd.COEF_F
        fixed.append(np.fft.fft(y[i]) * fd.response(h, nu) * np.exp(-2j * np.pi * nu * shifts[i]))
    a = np.array(fixed)[:, k]
    w = a / a[0]
    return float(np.degrees(np.abs(np.angle(w))).max()), float(np.abs(20 * np.log10(np.abs(w))).max())


def save(r, path):
    flat = {**r, "f": list(map(float, r["f"])), "scatter": list(map(float, r["scatter"])),
            "limit": list(map(float, r["limit"])), "peak": list(map(float, r["peak"])),
            "live": list(map(int, r["live"])), "ratio": [[[z.real, z.imag] for z in row] for row in r["ratio"]]}
    Path(path).write_text(json.dumps(flat), encoding="utf-8")


def load(path):
    r = json.loads(Path(path).read_text(encoding="utf-8"))
    r["f"] = np.array(r["f"])
    r["ratio"] = np.array(r["ratio"])[..., 0] + 1j * np.array(r["ratio"])[..., 1]
    return r


def separate(run1, run2):
    """(channels, wiring): each relative to its first element, tone by tone."""
    pairs = [calsig.split_tree(run1["ratio"][:, t], run2["ratio"][:, t]) for t in range(len(run1["f"]))]
    return np.array([p[0] for p in pairs]).T, np.array([p[1] for p in pairs]).T


def report_parts(run1, run2):
    chan, wire = separate(run1, run2)
    print(f"{'channel':>8s}{'ADC phase':>13s}{'ADC delay':>12s}{'wiring phase':>15s}{'wiring delay':>14s}")
    for i, name in enumerate(run1["names"]):
        c, w = (aligner.describe(run1["f"], z[i], FC) for z in (chan, wire))
        print(f"{name:>8s}{c[2]:9.2f} deg{c[3] * 1e6:9.2f} ps{w[2]:11.2f} deg{w[3] * 1e6:11.2f} ps")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", action="store_true")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--shifted", action="store_true", help="simulation: every ADC lead moved one channel along")
    ap.add_argument("--cables", type=int, choices=(2, 4), default=4, help="simulation: 2 connect four channels, 4 all eight")
    ap.add_argument("--captures", type=int, default=32)
    ap.add_argument("--freeze", action="store_true", help="freeze the background calibration after half a second")
    ap.add_argument("--save")
    ap.add_argument("--separate", action="store_true", help="measure, wait while you move the ADC leads, measure again")
    ap.add_argument("--solve", nargs=2, metavar=("RUN1", "RUN2"))
    ap.add_argument("--watch", type=float, metavar="MINUTES")
    ap.add_argument("--log", default="drift.csv")
    a = ap.parse_args()
    if a.solve:
        report_parts(*(load(p) for p in a.solve))
        return
    if a.board == a.simulate:
        ap.error("choose --board or --simulate")
    source = Board() if a.board else Simulated(a.shifted, connected=2 * a.cables)
    source.capture()                                              # throw the first one away
    if a.freeze:
        time.sleep(0.5)                                           # many time constants of the calibration
        source.freeze(True)
    if a.watch:
        live = connected(source)
        with open(a.log, "w", encoding="utf-8") as log:
            log.write("seconds," + ",".join(source.names[i] for i in live) + "\n")
            start = time.time()
            while time.time() < start + 60 * a.watch:
                r = measure(source, 4, live)
                phase = np.degrees(np.angle(r["ratio"][:, len(r["f"]) // 2]))
                log.write(f"{time.time() - start:.1f}," + ",".join(f"{p:.4f}" for p in phase) + "\n")
                log.flush()
                time.sleep(10)
        return
    r = measure(source, a.captures)
    if a.separate:
        source.move_leads()
        report_parts(r, measure(source, a.captures, r["live"]))
        return
    report(r)
    deg, db = apply(r, source)
    print(f"after correction in software, new capture: worst phase {deg:.3f} deg, worst gain {db:.3f} dB")
    if a.save:
        save(r, a.save)


if __name__ == "__main__":
    main()
