#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A virtual spectrum analyzer with the faults of a real one, as in F5 module 9.

    python3 analyzer.py                            markers at 10 dB attenuation, 30 kHz RBW
    python3 analyzer.py --atten 20 --rbw 10        change the attenuator (dB) and the RBW (kHz)
    python3 analyzer.py --attenuator-test          every marker at 0, 10, 20 and 30 dB
    python3 analyzer.py --detectors                the same noise through five detector settings
    python3 analyzer.py --answers                  which lines belong to the instrument

The device under test sends two tones, and some spurs of its own. The analyzer adds noise and
distortion made in its mixer, which sits after its attenuator. Its numbers are round examples, not
any real model's. Frequencies in MHz, powers in dBm at the input connector. Needs NumPy.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass

import numpy as np

SPAN = (2395.0, 2406.0)
POINTS = 1101
# The device under test: (MHz, dBm, phase). Two tones, their IM3, and a lone spur.
TONES = [(2400.0, -10.0, 0.0), (2401.0, -10.0, 0.0)]
DUT_SPURS = [(2399.0, -75.0, 0.0), (2402.0, -75.0, 0.0), (2404.5, -82.0, 1.0)]
MARKERS = [("tone 1", 2400.0), ("tone 2", 2401.0), ("IM3, low side", 2399.0), ("IM3, high side", 2402.0),
           ("line at 2404.5", 2404.5), ("line at 2396.7", 2396.7), ("noise, no line", 2397.7)]


@dataclass
class Analyzer:
    atten_db: float = 10.0
    rbw_khz: float = 30.0
    preamp: bool = False
    danl_dbm_hz: float = -150.0         # mixer noise, 0 dB attenuation, preamp off
    toi_dbm: float = 15.0               # third-order intercept at the mixer
    residual: tuple[float, float] = (2396.7, -98.0)     # a line the instrument makes by itself: MHz, dBm at the mixer
    preamp_gain_db: float = 20.0
    preamp_nf_floor_dbm_hz: float = -165.0              # noise at the preamp's input
    seed: int = 1

    @property
    def to_mixer_db(self) -> float:
        """Gain from the connector to the mixer. The display takes this back out of every reading."""
        return -self.atten_db + (self.preamp_gain_db if self.preamp else 0.0)

    def noise_dbm_hz(self) -> float:
        """Displayed noise density at the connector."""
        mixer = 10 ** ((self.danl_dbm_hz - self.to_mixer_db) / 10)
        front = 10 ** ((self.preamp_nf_floor_dbm_hz + self.atten_db) / 10) if self.preamp else 0.0
        return 10 * math.log10(mixer + front)

    def lines(self) -> list[tuple[float, float, float]]:
        """Everything the display shows, as (MHz, dBm at the connector, phase)."""
        g = self.to_mixer_db
        (f1, p1, _), (f2, p2, _) = TONES
        own = []
        for f, a, b in ((2 * f1 - f2, p1, p2), (2 * f2 - f1, p2, p1)):
            at_mixer = 2 * (a + g) + (b + g) - 2 * self.toi_dbm
            own.append((f, at_mixer - g, math.pi))      # opposite in phase to this device's IM3
        own.append((self.residual[0], self.residual[1] - g, 0.0))
        return TONES + DUT_SPURS + own

    def sweep(self, samples_per_point: int = 1, freqs: np.ndarray | None = None) -> np.ndarray:
        """Power in mW behind the RBW filter: one row per frequency, one column per sample."""
        rng = np.random.default_rng(self.seed)
        f = np.linspace(*SPAN, POINTS) if freqs is None else np.asarray(freqs, float)
        rbw = self.rbw_khz * 1e-3
        v = np.zeros(len(f), complex)
        for f0, dbm, phase in self.lines():
            v += 10 ** (dbm / 20) * np.exp(1j * phase) * 2.0 ** (-0.5 * (2 * (f - f0) / rbw) ** 2)
        noise_bw = self.rbw_khz * 1e3 * math.sqrt(math.pi / (4 * math.log(2)))      # Gaussian filter: 1.064 RBW
        sigma = math.sqrt(10 ** (self.noise_dbm_hz() / 10) * noise_bw / 2)
        shape = (len(f), samples_per_point)
        n = sigma * (rng.standard_normal(shape) + 1j * rng.standard_normal(shape))
        return np.abs(v[:, None] + n) ** 2

    def marker(self, f: float) -> float:
        """Average power at f in dBm: RMS detector, many samples."""
        return float(10 * np.log10(self.sweep(4000, np.array([f])).mean()))


def detect(power: np.ndarray, how: str) -> float:
    """The mean reading in dBm of a noise trace under one detector or averaging choice."""
    dbm = 10 * np.log10(power)
    if how == "peak detector":
        return float(dbm.max(axis=1).mean())
    if how == "sample detector":
        return float(10 * np.log10(power[:, 0].mean()))
    if how == "RMS detector":
        return float(10 * np.log10(power.mean()))
    if how == "log (video) average":
        return float(dbm.mean())
    if how == "negative peak":
        return float(dbm.min(axis=1).mean())
    raise ValueError(how)


DETECTORS = ["RMS detector", "sample detector", "log (video) average", "peak detector", "negative peak"]


def attenuator_test(**kw) -> dict[str, list[float]]:
    return {name: [Analyzer(atten_db=a, **kw).marker(f) for a in (0, 10, 20, 30)] for name, f in MARKERS}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--atten", type=float, default=10.0, help="input attenuator, dB")
    ap.add_argument("--rbw", type=float, default=30.0, help="resolution bandwidth, kHz")
    ap.add_argument("--preamp", action="store_true")
    ap.add_argument("--attenuator-test", action="store_true")
    ap.add_argument("--detectors", action="store_true")
    ap.add_argument("--answers", action="store_true")
    args = ap.parse_args(argv)
    if args.attenuator_test:
        print(f"{args.rbw:.0f} kHz RBW. Readings in dBm at the connector:")
        print("attenuator             0 dB    10 dB    20 dB    30 dB")
        for name, row in attenuator_test(rbw_khz=args.rbw).items():
            print(f"{name:<18}" + "".join(f"{v:9.1f}" for v in row))
        return 0
    sa = Analyzer(args.atten, args.rbw, args.preamp)
    if args.detectors:
        quiet = np.full(2000, 2397.7)
        p = sa.sweep(10, quiet)
        true = sa.noise_dbm_hz() + 10 * math.log10(args.rbw * 1e3)
        print(f"noise of {sa.noise_dbm_hz():.1f} dBm/Hz in a {args.rbw:.0f} kHz RBW: {true:.1f} dBm expected")
        for how in DETECTORS:
            v = detect(p, how)
            print(f"  {how:<20} {v:7.1f} dBm   {v - true:+5.1f} dB")
        return 0
    if args.answers:
        print("2400 and 2401 MHz: the device's tones.\n2399 and 2402 MHz: both. The device's IM3 is -75 dBm. At low "
              "attenuation the analyzer's own IM3 hides it.\n2404.5 MHz: the device. It never moves with the attenuator.\n"
              "2396.7 MHz: the analyzer. It rises with the attenuator, as its noise does.")
        return 0
    print(f"attenuator {args.atten:.0f} dB, RBW {args.rbw:.0f} kHz, preamp {'on' if args.preamp else 'off'}")
    for name, f in MARKERS:
        print(f"  {f:8.1f} MHz  {sa.marker(f):7.1f} dBm   {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
