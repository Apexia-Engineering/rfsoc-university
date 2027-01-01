#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Phase, delay and scatter between ADC channels of a ZCU208, from simultaneous captures.

    python3 board_align.py --board [--pair A C] [--save run1.json]
    python3 board_align.py --simulate [--swapped] [--save run1.json]
    python3 board_align.py --solve run1.json run2.json      cables as they were, then swapped
    python3 board_align.py --board --watch 60 --log drift.csv   one line every 10 s for 60 minutes

It uses AMD's RFSoC-MTS overlay, which plays one waveform memory on the DACs and captures three
ADC channels on one trigger at 4.0 GSPS, real samples, 65536 per channel:

    A = ADC tile 224, channel 0      B = ADC tile 224, channel 2      C = ADC tile 225, channel 0

Send one DAC through a splitter to two of them. The comb is played from the DAC memory, which holds
a whole number of cycles of every tone, so each tone sits on one FFT bin of a capture.
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np

FS = 4000.0                                    # MSPS, converters and memories
N = 65536                                      # samples in the DAC memory and in each capture
TONES = [1605.0, 1635, 1665, 1695, 1725, 1785, 1815, 1845, 1905]     # clear of 1750 = 7 fs/16
NAMES = "ABC"


# ------------------------------------------------------------------------------- signal
def tone_bins(tones=TONES):
    """Odd bins near the tones: never a multiple of fs/16, where the calibration is blind."""
    return np.array([2 * round((f / FS * N - 1) / 2) + 1 for f in tones])


def waveform(peak=16000, seed=7):
    """One period of the comb as int16. Start phases are searched for a low peak."""
    t, best = np.arange(N), None
    k = tone_bins()
    rng = np.random.default_rng(seed)
    for _ in range(12):
        x = np.sum([np.cos(2 * np.pi * b * t / N + p) for b, p in zip(k, rng.uniform(0, 2 * np.pi, len(k)))], axis=0)
        if best is None or np.abs(x).max() < np.abs(best).max():
            best = x
    return np.rint(best / np.abs(best).max() * peak).astype(np.int16)


# ------------------------------------------------------------------------------- sources
class Board:
    """The RFSoC-MTS overlay. Import and wiring: see that repository's notebooks."""

    def __init__(self, sync=True):
        from rfsoc_mts import mtsOverlay

        self.ol = mtsOverlay("mts.bit")
        self.ol.dac_player[:] = waveform()
        self.ol.init_tile_sync()
        self.ol.verify_clock_tree()
        if sync:
            self.ol.sync_tiles()

    def capture(self):
        y = np.zeros((3, N), dtype=np.int16)
        self.ol.internal_capture(y)
        return y

    def freeze(self, on: bool):
        """Freeze or release the background calibration of both channels of tiles 224 and 225."""
        blocks = [b for tile in self.ol.xrfdc.adc_tiles[:2] for b in tile.blocks[:2]]
        for block in blocks:
            block.CalFreeze = {"DisableFreezePin": 1, "FreezeCalibration": int(on)}
        time.sleep(0.01)
        print("calibration frozen:", [block.CalFreeze["CalFrozen"] for block in blocks])


class Simulated:
    """Stands in for the board. The sizes of its errors are choices, not measurements."""

    def __init__(self, swapped=False, seed=1):
        self.rng = np.random.default_rng(seed)
        self.x = np.fft.rfft(waveform() / 32768.0)
        self.f = np.arange(N // 2 + 1) * FS / N
        self.delay = np.array([0.0, 21.0, -37.0])          # ps, converter, balun and leads
        self.cable = np.array([0.0, 6.0, 9.0])             # ps, splitter port and its cable
        if swapped:
            self.cable = self.cable[[2, 1, 0]]             # A and C trade cables
        self.gain_db = np.array([0.0, -0.3, 0.4])
        self.start = 0.0

    def capture(self):
        # the DAC memory runs freely, so every capture starts at a random point of the waveform
        slip = int(self.rng.integers(N))
        scatter = self.rng.normal(0, 0.010, 3)             # 10 fs from capture to capture
        out = []
        for d, g in zip(self.delay + self.cable + scatter, self.gain_db):
            spec = self.x * 10 ** ((g - 20) / 20) * np.exp(-2j * np.pi * self.f * (d * 1e-6 - slip / FS))
            noise = self.rng.normal(0, 10 ** ((-154 + 10 * np.log10(FS / 2 * 1e6)) / 20) / np.sqrt(2), N)
            out.append(np.rint((np.fft.irfft(spec, N) + noise) * 8192) * 4)          # 14 bits, left-aligned
        return np.array(out).astype(np.int16)

    def freeze(self, on: bool):
        pass


# ------------------------------------------------------------------------------- analysis
def analyse(captures, pair=("A", "C")):
    """Phase and delay of the second channel against the first, over several captures.

    The fitted delay and phase come from the average of all captures. `scatter` is the standard
    deviation of one capture's phase at the middle tone, and `limit` what the noise alone allows:
    sqrt(1 / (2 SNR_a) + 1 / (2 SNR_c)) with the SNR measured in the tone's FFT bin.
    """
    i, j = (NAMES.index(p) for p in pair)
    k, f = tone_bins(), tone_bins() * FS / N
    ratios, limits = [], []
    for y in captures:
        if np.array_equal(y[i], y[j]):
            raise ValueError(f"{pair[0]} and {pair[1]} hold the same samples: this is one channel read twice")
        s = np.fft.rfft(y.astype(float), axis=1) / N
        ratios.append(s[j, k] / s[i, k])
        floor = np.median(np.abs(s[:, k[0] : k[-1]]) ** 2, axis=1) / np.log(2)      # median to mean, for noise
        snr = np.abs(s[:, k[len(k) // 2]]) ** 2 / floor
        limits.append(np.sqrt(1 / (2 * snr[i]) + 1 / (2 * snr[j])))
    ratios = np.array(ratios)
    mean = ratios.mean(axis=0)
    mid = float(f[len(k) // 2])
    slope, at_mid = np.polyfit(f - mid, np.unwrap(np.angle(mean)), 1)
    line = slope * (f - mid) + at_mid
    one = ratios[:, len(k) // 2] / mean[len(k) // 2]
    return {
        "pair": "".join(pair), "captures": len(captures), "f_mid": mid,
        "phase_deg": float(np.degrees(np.angle(np.exp(1j * at_mid)))),
        "delay_ps": float(-slope / (2 * np.pi) * 1e6),
        "gain_db": float(20 * np.log10(np.abs(mean)).mean()),
        "misfit_deg": float(np.degrees(np.sqrt(np.mean((np.unwrap(np.angle(mean)) - line) ** 2)))),
        "scatter_deg": float(np.degrees(np.std(np.angle(one)))),
        "limit_deg": float(np.degrees(np.mean(limits))),
        "ratio": [[float(z.real), float(z.imag)] for z in mean],
    }


def solve(run1, run2):
    """Separate channels from cables: run1 as wired, run2 with the two cables swapped.

    run1 = chan * cable and run2 = chan / cable, tone by tone. The square root has two answers 180
    degrees apart; the one with the cable ratio nearest to 1 is taken, so cables may differ by up to
    90 degrees.
    """
    a, b = (np.array([complex(*z) for z in r["ratio"]]) for r in (run1, run2))
    cable = np.sqrt(a / b)                     # numpy returns the root with the smaller angle
    chan = a / cable
    return chan, cable


def report(r):
    print(f"{r['pair'][1]} against {r['pair'][0]}, {r['captures']} captures, {len(TONES)} tones, middle {r['f_mid']:.1f} MHz")
    print(f"  phase   {r['phase_deg']:9.3f} deg at the middle tone")
    print(f"  delay   {r['delay_ps']:9.3f} ps from the slope, misfit {r['misfit_deg']:.3f} deg rms")
    print(f"  gain    {r['gain_db']:9.3f} dB")
    print(f"  scatter {r['scatter_deg']:9.4f} deg rms per capture; noise alone allows {r['limit_deg']:.4f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", action="store_true")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--swapped", action="store_true", help="simulation: the two cables change places")
    ap.add_argument("--pair", nargs=2, default=["A", "C"], choices=list(NAMES))
    ap.add_argument("--captures", type=int, default=32)
    ap.add_argument("--freeze", action="store_true", help="freeze the background calibration while measuring")
    ap.add_argument("--save")
    ap.add_argument("--solve", nargs=2, metavar=("RUN1", "RUN2"))
    ap.add_argument("--watch", type=float, metavar="MINUTES")
    ap.add_argument("--log", default="drift.csv")
    a = ap.parse_args()
    if a.solve:
        runs = [json.load(open(p, encoding="utf-8")) for p in a.solve]
        chan, cable = solve(*runs)
        f = tone_bins() * FS / N
        for name, z in (("channels", chan), ("cables", cable)):
            slope = np.polyfit(f, np.unwrap(np.angle(z)), 1)[0]
            print(f"{name:9s} phase {np.degrees(np.angle(z[len(f) // 2])):8.3f} deg, delay {-slope / (2 * np.pi) * 1e6:8.3f} ps")
        return
    if a.board == a.simulate:
        ap.error("choose --board or --simulate")
    source = Board() if a.board else Simulated(a.swapped)
    source.capture()                                       # throw one away after a change
    if a.freeze:
        time.sleep(0.5)                                    # let the calibration learn from the comb first
        source.freeze(True)
    if a.watch:
        end = time.time() + 60 * a.watch
        with open(a.log, "w", encoding="utf-8") as log:
            log.write("seconds,phase_deg,delay_ps\n")
            start = time.time()
            while time.time() < end:
                r = analyse([source.capture() for _ in range(4)], a.pair)
                log.write(f"{time.time() - start:.1f},{r['phase_deg']:.4f},{r['delay_ps']:.4f}\n")
                log.flush()
                time.sleep(10)
        return
    r = analyse([source.capture() for _ in range(a.captures)], a.pair)
    report(r)
    if a.save:
        with open(a.save, "w", encoding="utf-8") as out:
            json.dump(r, out)


if __name__ == "__main__":
    main()
