#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 5, on hardware: does board B stay in phase with board A?

Board B only plays a 500 MHz tone. Board A plays the same tone into its own ADC, receives board B's
tone on a second ADC, and captures both at once. The phase between the two channels is the phase
between the boards, whatever moment the capture happened to start.

    on board B:   python3 board_phase.py --play
    on board A:   python3 board_phase.py --measure --own 0 --other 1 --minutes 30
    anywhere:     python3 board_phase.py --simulate

It uses the University of Strathclyde's MTS overlay, which the lesson says how to install, and writes
phase.csv for clocks.py --judge.
"""
from __future__ import annotations

import argparse
import os
import sys
import time

import numpy as np

# 500 MHz fits the overlay's 8192-sample buffer exactly, at 4 GSPS and at the ZCU216's 2 GSPS. It is also
# the fabric clock, so a player that starts a clock sooner or later gives the same tone.
TONE = 500e6


def tone_phase(x: np.ndarray, f: float, fs: float) -> tuple[float, float]:
    """Amplitude and phase (degrees) of a real tone at f in the real samples x."""
    n = np.arange(len(x))
    w = np.hanning(len(x) + 1)[:-1]
    z = np.sum(x * w * np.exp(-2j * np.pi * f / fs * n)) / w.sum() * 2
    return float(np.abs(z)), float(np.degrees(np.angle(z)))


def between(own: np.ndarray, other: np.ndarray, f: float, fs: float) -> tuple[float, float, float]:
    """Amplitude of each channel, and the phase of `other` against `own` in degrees."""
    a, pa = tone_phase(own, f, fs)
    b, pb = tone_phase(other, f, fs)
    return a, b, (pb - pa + 180) % 360 - 180


def choose_input(regs: list[int], external: bool) -> list[int]:
    """The LMK04828's registers with its input chosen by hand: CLKin0 is the SMA connector, CLKin1 the
    board's own oscillator. The file's own 0x4A lets the chip choose, so it could take the 10 MHz on the
    connector even when you asked for the internal one."""
    where = [i for i, r in enumerate(regs) if r >> 8 == 0x0147]
    assert len(where) == 1, "this clock file does not look like the one the lab was written for"
    out = list(regs)
    out[where[0]] = 0x01470A if external else 0x01471A
    return out


def freeze_calibration(ol) -> None:
    """Stop the background calibration of every ADC. 500 MHz is fs/8 here, a frequency at which AMD's gain
    calibration cannot use the signal, so left running it would adjust to noise (210 module 2)."""
    for t, tile in ol.mts.adc_dict["Tiles"].items():
        for b in tile["Blocks"]:
            ol.rfdc.adc_tiles[t].blocks[b].CalFreeze = {"DisableFreezePin": 1, "FreezeCalibration": 1}


def load_overlay(external: bool):
    """Load the overlay, with the clock chip's input set by hand: the SMA connector, or the board's own."""
    import xrfclk
    import xrfclk.xrfclk as clk

    clk._find_devices()                                # fill the register tables before the overlay does
    clk._read_tics_output()
    clk._Config["lmk04828"][500.0] = choose_input(clk._Config["lmk04828"][500.0], external)
    from rfsoc_mts.overlay import Overlay

    tiles = 0b0101 if os.getenv("BOARD") == "RFSoC4x2" else 0b1111      # as in the overlay's own notebooks
    ol = Overlay(bitfile_name="mts-bypass.xsa", dac_mts_tiles=tiles, adc_mts_tiles=tiles, sync_on_init=True)
    ol.signal_player.disable()
    ol.signal_player.load_signal((2 ** 14 - 1) * ol.generate_sinusoid(frequency=TONE))
    ol.signal_player.enable()
    return ol


def simulate(t: np.ndarray, kind: str, seed: int = 1):
    """Pairs of 8192-sample captures at 4 GSPS, as the overlay would return them."""
    rng = np.random.default_rng(seed)
    fs, n = 4e9, np.arange(8192)
    drift = {"locked": 0 * t, "warming": 9e-12 * (1 - np.exp(-t / 300)), "free": 7.137e-7 * (t + rng.uniform(0, 0.01, t.size))}[kind]
    for d in drift:
        t0 = rng.uniform(0, 1e-3)
        out = [amp * np.sin(2 * np.pi * TONE * (n / fs + t0 + late)) + rng.normal(0, 40, n.size)
               for amp, late in ((9000, 0.0), (5200, 0.31e-9 + d))]
        yield np.round(out[0]), np.round(out[1]), fs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--play", action="store_true", help="board B: play the tone until stopped")
    ap.add_argument("--measure", action="store_true", help="board A")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--internal", action="store_true", help="stay on the board's own oscillator, to see what unlocked looks like")
    ap.add_argument("--own", type=int, default=0, help="capture channel cabled to this board's DAC")
    ap.add_argument("--other", type=int, default=1, help="capture channel cabled to board B")
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--every", type=float, default=5, help="seconds between captures")
    ap.add_argument("--out", default="phase.csv")
    a = ap.parse_args()
    if a.simulate:
        t = np.arange(0, 1800, 60.0)
        for kind in ("locked", "warming", "free"):
            ph = [between(x, y, TONE, fs)[2] for x, y, fs in simulate(t, kind)]
            print(f"{kind:8s}", " ".join(f"{p:6.1f}" for p in ph[:10]))
        return 0
    if not (a.play or a.measure):
        ap.print_help()
        return 2
    ol = load_overlay(external=not a.internal)
    if a.play:
        input("playing 500 MHz; press Enter to stop ")
        ol.signal_player.disable()
        return 0
    freeze_calibration(ol)
    fs = ol.adc_reftile.blocks[0].BlockStatus["SamplingFreq"] * 1e9
    print("channels:", ol.signal_capture.bram_hierarchies)
    start = time.time()
    with open(a.out, "w") as f:
        f.write("# seconds, degrees, own amplitude, other amplitude\n")
        while time.time() - start < a.minutes * 60:
            x = ol.signal_capture.capture_adc(iq=False).astype(float)
            own, other, ph = between(x[a.own], x[a.other], TONE, fs)
            now = time.time() - start
            f.write(f"{now:.1f},{ph:.2f},{own:.0f},{other:.0f}\n")
            print(f"{now:7.1f} s   own {own:6.0f}   other {other:6.0f}   phase {ph:7.1f} deg")
            time.sleep(a.every)
    return 0


if __name__ == "__main__":
    sys.exit(main())
