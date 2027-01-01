#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""First transmit, as in 101 module 7: where the base overlay's tone comes out, how loud it
is for a given gain, and whether transmitter and receiver share one clock.

    python3 first_transmit.py --freq 3000                  what the driver does with 3000 MHz
    python3 first_transmit.py --simulate                   a simulated gain sweep and phase check
    python3 first_transmit.py --board                      gain sweep, DAC_A into ADC_A (as root)
    python3 first_transmit.py --board --coherence          phase check on the board

Frequencies in MHz. Needs NumPy, and first_capture.py from the lab next door.
"""
from __future__ import annotations

import argparse
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "first-capture"))
import first_capture as fc  # noqa: E402

FS_DAC = 4915.2                     # RF-DAC sample rate, MSPS
GAINS = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
TOL_DB = 0.5                        # a step this far from 20 log10 counts as off the line
# A real tone that fills the ADC reads -6.0 dBFS in complex samples, and a clipped one never reads
# higher than -3.9. So a capture this loud may be clipping in the ADC, not the DAC.
ADC_NEAR_FULL_DB = -7.0


# ---------------------------------------------------------------- what the driver and the DAC do
def gain_register(gain: float) -> int:
    """The 16-bit value the amplitude controller sends on both I and Q for this gain."""
    if not 0 <= gain <= 1:
        raise ValueError("gain must be in range 0 to 1")
    return int(gain * 0x7FFF)


def dac_fraction(gain: float) -> float:
    """Tone amplitude as a fraction of DAC full scale. I and Q both carry the gain, and the
    fine mixer (C2R, scale 1.0) turns I cos - Q sin into a tone of amplitude sqrt(I^2 + Q^2)."""
    return math.sqrt(2) * gain_register(gain) / 0x7FFF


def nco(freq: float, fs: float = FS_DAC, even_zone: bool = False) -> tuple[float, int, float]:
    """What the RF-DC driver does with a mixer frequency: wrap it into -fs/2..+fs/2, negate it in an
    even Nyquist zone, and truncate to a 48-bit word. Returns (wrapped MHz, word, exact MHz)."""
    f = freq
    if f < -fs / 2 or f > fs / 2:
        while f < -fs / 2 or f > fs / 2:
            f += fs if f < -fs / 2 else -fs
        if even_zone and f != 0:
            f = -f
    word = int(f * 2**48 / fs)          # C cast: truncates toward zero
    return f, word, word * fs / 2**48


def strongest_tone(freq: float, fs: float = FS_DAC) -> float:
    """Frequency of the strongest tone a real DAC output gives for this NCO setting (NRZ, zone 1)."""
    return abs(nco(freq, fs)[0])


# ---------------------------------------------------------------- gain sweep
def sweep_rows(levels: dict[float, float]) -> list[tuple[float, float, float, float]]:
    """(gain, measured dBFS, expected dBFS, error dB), with the smallest gain as the reference."""
    g0 = min(levels)
    rows = []
    for g in sorted(levels):
        expect = levels[g0] + 20 * math.log10(dac_fraction(g) / dac_fraction(g0))
        rows.append((g, levels[g], expect, levels[g] - expect))
    return rows


def linear_up_to(rows: list[tuple[float, float, float, float]], tol: float = TOL_DB) -> float:
    """Largest gain before the first step that misses 20 log10 by more than tol."""
    last = rows[0][0]
    for g, _, _, err in rows:
        if abs(err) > tol:
            break
        last = g
    return last


def simulated_level(gain: float, link_db: float = -9.0, cycles: int = 64, n: int = 4096) -> float:
    """Captured level of the fundamental when a DAC that saturates at full scale sends this gain.
    A model, not a measurement: it assumes the DAC path clips rather than wraps."""
    a = dac_fraction(gain)
    t = np.arange(n) / n
    y = np.clip(a * np.cos(2 * np.pi * cycles * t), -1, 1)
    fundamental = 2 * abs(np.dot(y, np.exp(-2j * np.pi * cycles * t))) / n
    return 20 * math.log10(max(fundamental, 1e-12)) + link_db


# ---------------------------------------------------------------- coherence
def phase_deg(x: np.ndarray) -> float:
    """Phase of a capture's average sample: for a tone at the ADC's NCO, the tone's phase."""
    return math.degrees(np.angle(np.mean(x)))


def spread_deg(phases: list[float]) -> float:
    """Largest distance of any phase from their circular mean, in degrees."""
    z = np.exp(1j * np.radians(phases))
    mean = np.angle(np.mean(z))
    return float(np.max(np.abs(np.degrees(np.angle(z * np.exp(-1j * mean))))))


def simulated_phases(offset_mhz: float, count: int = 10, seed: int = 2) -> list[float]:
    """Phases of `count` captures taken at random times (milliseconds apart), with the DAC
    offset_mhz away from the ADC's NCO."""
    rng = np.random.default_rng(seed)
    phases = []
    for t0 in np.cumsum(rng.uniform(1e-3, 5e-3, count)):      # capture start times, s
        n = 4096
        t = t0 + np.arange(n) / (fc.FS_OUT * 1e6)
        x = 0.3 * np.exp(1j * (2 * np.pi * offset_mhz * 1e6 * t + 0.7))
        x += 1e-3 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
        phases.append(phase_deg(x))
    return phases


# ---------------------------------------------------------------- board
def board(tx: int, rx: int):
    from pynq.overlays.base import BaseOverlay

    base = BaseOverlay("base.bit")
    base.init_rf_clks()
    tx_ch, rx_ch = base.radio.transmitter.channel, base.radio.receiver.channel
    for ch in tx_ch:
        ch.control.enable = False
    return tx_ch[tx], rx_ch[rx]


def board_sweep(tx: int, rx: int, freq: float, n: int = 4096) -> dict[float, float]:
    t, r = board(tx, rx)
    levels = {}
    try:
        t.dac_block.MixerSettings["Freq"] = freq
        t.control.enable = True
        for g in GAINS:
            t.control.gain = g
            r.transfer(n)
            f, level, _ = fc.peak(r.transfer(n))
            levels[g] = level
    finally:
        t.control.enable = False
    return levels


def board_phases(tx: int, rx: int, freq: float, offset: float, count: int = 10) -> list[float]:
    t, r = board(tx, rx)
    try:
        fc.set_adc_nco(r.adc_block, freq)
        t.dac_block.MixerSettings["Freq"] = freq + offset
        t.control.gain = 0.3
        t.control.enable = True
        r.transfer(4096)
        return [phase_deg(r.transfer(4096)) for _ in range(count)]
    finally:
        t.control.enable = False
        fc.set_adc_nco(r.adc_block, fc.NCO)


# ---------------------------------------------------------------- report
def sweep_report(levels: dict[float, float]) -> str:
    rows = sweep_rows(levels)
    out = ["  gain   DAC fraction   measured   expected   error"]
    for g, m, e, err in rows:
        out.append(f"  {g:4.2f}   {dac_fraction(g):12.3f}   {m:6.1f} dB  {e:6.1f} dB  {err:+5.1f} dB")
    out.append(f"follows 20 log10(gain) to within {TOL_DB} dB up to gain {linear_up_to(rows):.2f}")
    top = max(levels.values())
    if top > ADC_NEAR_FULL_DB:
        out.append(f"warning: the capture reached {top:.1f} dBFS, so the ADC may be the one clipping; "
                   "add DSA attenuation and run again")
    return "\n".join(out)


def phase_report(label: str, phases: list[float]) -> str:
    return f"{label}: " + " ".join(f"{p:6.1f}" for p in phases) + f"   spread {spread_deg(phases):.1f} deg"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freq", type=float, help="show what the driver does with this mixer frequency")
    mode.add_argument("--simulate", action="store_true")
    mode.add_argument("--board", action="store_true")
    ap.add_argument("--coherence", action="store_true", help="board: phase check instead of gain sweep")
    ap.add_argument("--tone", type=float, default=1500.0, help="board sweep frequency, MHz (default 1500)")
    ap.add_argument("--tx", type=int, default=1, help="transmitter channel (default 1, DAC_A)")
    ap.add_argument("--rx", type=int, default=3, help="receiver channel (default 3, ADC_A)")
    args = ap.parse_args(argv)

    if args.freq is not None:
        wrapped, word, exact = nco(args.freq)
        print(f"{args.freq:.1f} MHz asked: the driver sets {wrapped:.1f} MHz, 48-bit word {word}, "
              f"{(exact - wrapped) * 1e12:+.1f} uHz from it; the strongest tone comes out at "
              f"{strongest_tone(args.freq):.1f} MHz")
        return 0
    if args.simulate:
        print("Simulated gain sweep (a DAC that clips at full scale):")
        print(sweep_report({g: simulated_level(g) for g in GAINS}))
        print(phase_report("same frequency", simulated_phases(0.0)))
        print(phase_report("10 kHz apart  ", simulated_phases(0.01)))
        return 0
    if args.coherence:
        print(phase_report("same frequency", board_phases(args.tx, args.rx, 1000.0, 0.0)))
        print(phase_report("10 kHz apart  ", board_phases(args.tx, args.rx, 1000.0, 0.01)))
        return 0
    print(f"Gain sweep at {args.tone:.1f} MHz, transmitter {args.tx} into receiver {args.rx}:")
    print(sweep_report(board_sweep(args.tx, args.rx, args.tone)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
