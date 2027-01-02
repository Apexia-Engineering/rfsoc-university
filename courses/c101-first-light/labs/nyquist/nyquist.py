#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Nyquist zones, aliases and DAC images for RF sampling, as in 101 module 4.

    python3 nyquist.py 3000            where a 3000 MHz input lands at 4915.2 MSPS
    python3 nyquist.py 3000 --fs 3932.16
    python3 nyquist.py --sweep         the module's DAC sweep, with predicted roll-off
    python3 nyquist.py --loopback      the same tones in a DAC to ADC loopback at equal rates

Frequencies are in MHz. Pure Python: no NumPy needed.
"""
from __future__ import annotations

import argparse
import cmath
import math

FS = 4915.2           # the base overlay's converter sample rate, MHz
NCO = 1228.8          # the base overlay's receive mixer moves this to 0 Hz
DECIMATION = 2


def zone(f: float, fs: float = FS) -> int:
    """Nyquist zone of a real signal at f: zone 1 is 0 to fs/2, zone 2 is fs/2 to fs, and so on."""
    if f < 0:
        raise ValueError("frequency must be zero or positive")
    return int(f // (fs / 2)) + 1


def alias(f: float, fs: float = FS) -> tuple[float, bool]:
    """Where a real signal at f appears after sampling at fs, and whether its spectrum is flipped.

    Every zone folds onto 0 to fs/2. Odd zones keep their orientation; even zones arrive
    mirrored, so a signal's upper edge becomes its lower edge.
    """
    r = math.fmod(f, fs)
    if r <= fs / 2:
        return r, zone(f, fs) % 2 == 0
    return fs - r, zone(f, fs) % 2 == 0


def dac_images(f: float, fs: float = FS, count: int = 3) -> list[float]:
    """The first few images a DAC makes of a tone at f (0 < f < fs/2): k*fs - f and k*fs + f."""
    out = []
    k = 1
    while len(out) < count:
        out += [k * fs - f, k * fs + f]
        k += 1
    return sorted(out)[:count]


def nrz_droop_db(f: float, fs: float = FS) -> float:
    """Level of a DAC tone at f relative to DC, for a normal (non-return-to-zero) DAC output.

    Holding each sample for one clock period shapes the output by |sin(pi f/fs) / (pi f/fs)|,
    which falls to -3.92 dB at fs/2 and to nothing at fs.
    """
    x = math.pi * f / fs
    if x == 0:
        return 0.0
    s = abs(math.sin(x) / x)
    return -math.inf if s == 0 else 20 * math.log10(s)


def loopback_db(f: float, delay: float, fs: float = FS, bandwidth: float = 6000.0) -> float:
    """Level of a DAC tone at f, relative to a slow one, read by an ADC that runs at the same rate.

    The ADC folds every image k*fs + f back onto f, so all of them add up there. Each has the DAC's
    NRZ weight, one pole at `bandwidth` for the DAC and one for the ADC (DS926: 6 GHz each), and a
    phase set by the delay around the loop, in sample periods."""
    total = 0j
    for k in range(-60, 61):
        g = f + k * fs
        weight = 1.0 if g == 0 else math.sin(math.pi * g / fs) / (math.pi * g / fs)
        total += weight * cmath.exp(-1j * math.pi * g / fs * (1 + 2 * delay)) / (1 + 1j * g / bandwidth) ** 2
    return 20 * math.log10(abs(total))


def loopback_range_db(f: float, fs: float = FS, bandwidth: float = 6000.0) -> tuple[float, float]:
    """(lowest, highest) level over every possible loop delay. With an unlimited bandwidth they are
    20 log10(cos(pi f / fs)), the ADC sampling on the edge between two steps, and 0 dB, sampling on
    the flat part of a step."""
    levels = [loopback_db(f, d / 100, fs, bandwidth) for d in range(100)]
    return min(levels), max(levels)


def cal_mode_hint(f: float, fs: float = FS) -> int:
    """AMD's rule for the Gen 3 RF-ADC calibration mode: mode 1 when the signal, folded into
    the first zone, sits within 10 % of fs of fs/2 (0.4 fs to 0.5 fs); mode 2 otherwise.
    AutoCal (0) chooses by itself."""
    a, _ = alias(f, fs)
    return 1 if a >= 0.4 * fs else 2


def capture_offset(f: float, fs: float = FS, nco: float = NCO) -> float:
    """Where the base overlay's complex capture shows a real input at f: the alias, minus
    the receive mixer frequency. The capture cannot tell which zone the input came from."""
    a, _ = alias(f, fs)
    return a - nco


def in_passband(f: float, fs: float = FS, nco: float = NCO, decimation: int = DECIMATION) -> bool:
    """True if the capture offset is inside the decimation filter's passband: 80 % of the
    new Nyquist band, which for complex output at fs/decimation is +/-0.4 * fs/decimation."""
    return abs(capture_offset(f, fs, nco)) <= 0.8 * (fs / decimation) / 2


SWEEP = [300.0, 1000.0, 1800.0, 2200.0, 2400.0]


def sweep_table(fs: float = FS) -> str:
    lines = [f"{'DAC tone':>9}  {'offset':>9}  {'NRZ droop':>9}  passband"]
    for f in SWEEP:
        lines.append(f"{f:7.1f} MHz {capture_offset(f, fs):+8.1f} MHz {nrz_droop_db(f, fs):7.2f} dB  "
                     f"{'yes' if in_passband(f, fs) else 'NO, filter edge'}")
    return "\n".join(lines)


def loopback_table(fs: float = FS) -> str:
    lines = [f"{'DAC tone':>9}  {'NRZ alone':>9}  {'highest':>8}  {'lowest':>8}"]
    for f in SWEEP:
        lo, hi = loopback_range_db(f, fs)
        lines.append(f"{f:7.1f} MHz {nrz_droop_db(f, fs):7.2f} dB {hi:6.1f} dB {lo:6.1f} dB")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("freq", nargs="?", type=float, help="input frequency, MHz")
    ap.add_argument("--fs", type=float, default=FS, help=f"sample rate, MHz (default {FS})")
    ap.add_argument("--sweep", action="store_true", help="print the module's DAC sweep prediction")
    ap.add_argument("--loopback", action="store_true", help="what an equal-rate loopback can read for the sweep")
    args = ap.parse_args(argv)
    if args.loopback:
        print(loopback_table(args.fs))
        return 0
    if args.sweep:
        print(sweep_table(args.fs))
        return 0
    if args.freq is None:
        ap.error("give a frequency in MHz, --sweep or --loopback")
    a, flipped = alias(args.freq, args.fs)
    print(f"{args.freq} MHz at {args.fs} MSPS: zone {zone(args.freq, args.fs)}, appears at {a:.1f} MHz"
          f"{' (spectrum flipped)' if flipped else ''}, calibration mode {cal_mode_hint(args.freq, args.fs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
