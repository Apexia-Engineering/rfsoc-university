#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Measuring what you see, as in 101 module 8: name the lines in a capture and measure SNR,
THD, SINAD, SFDR and ENOB, and turn dBFS into dBm with a signal generator.

    python3 measure.py --simulate                      a simulated 1500 MHz tone with harmonics
    python3 measure.py --board --tone 1500             DAC_A into ADC_A (PYNQ image, as root)
    python3 measure.py --calibrate 0 -29.1 --cable-loss 20.5   generator dBm, measured dBFS: the offset

Frequencies in MHz. Needs NumPy, and the first-capture and nyquist labs next door.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from dataclasses import dataclass, field

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "first-capture"))
sys.path.insert(0, os.path.join(HERE, "..", "nyquist"))
import first_capture as fc  # noqa: E402
import nyquist as nq  # noqa: E402

FS_ADC = 4915.2
PASSBAND = 0.8 * fc.FS_OUT / 2         # 983.04 MHz either side of the NCO
GUARD = 5                               # bins either side of a line that belong to it (window lobe is +-4)
HARMONICS = range(2, 6)


def harmonic_lines(f: float, nco: float = fc.NCO, fs: float = FS_ADC) -> list[tuple[int, float]]:
    """(k, RF frequency as captured) for each harmonic k*f that lands inside the passband."""
    out = []
    for k in HARMONICS:
        a, _ = nq.alias(k * f, fs)
        if abs(a - nco) <= PASSBAND:
            out.append((k, a))
    return out


@dataclass
class Result:
    tone_mhz: float
    tone_dbfs: float
    snr_db: float
    thd_dbc: float
    sinad_db: float
    sfdr_dbc: float
    worst_spur_mhz: float
    harmonics: list[tuple[int, float, float | None]] = field(default_factory=list)  # (k, MHz, dBc or None)
    others: list[tuple[float, float]] = field(default_factory=list)                 # (MHz, dBc)

    @property
    def enob(self) -> float:
        return (self.sinad_db - 1.76) / 6.02


def analyze(x: np.ndarray, f: float, nco: float = fc.NCO, fs_out: float = fc.FS_OUT) -> Result:
    """Split the passband of a capture into the tone, its harmonics, other lines and noise."""
    n = len(x)
    level = fc.spectrum_dbfs(x)
    p = 10 ** (level / 10)                                  # power per bin, window-scaled
    freqs = fc.freq_axis(n, fs_out, nco)
    inband = np.abs(freqs - nco) <= PASSBAND

    def lobe(f_rf: float) -> np.ndarray:
        k = int(np.argmin(np.abs(freqs - f_rf)))
        return np.arange(max(k - GUARD, 0), min(k + GUARD + 1, n))

    k0 = lobe(f)
    k0 = lobe(freqs[k0[np.argmax(p[k0])]])                 # centre on the strongest nearby bin
    p_tone = p[k0].sum()
    used = ~inband
    used[k0] = True
    lobes = []
    for k, a in harmonic_lines(f, nco):
        idx = lobe(a)
        idx = idx[~used[idx]]
        if len(idx):
            used[idx] = True
            lobes.append((k, a, idx))
    noise_bins = inband & ~used
    density = p[noise_bins].mean()                          # noise power per bin
    harms, p_harm = [], 0.0
    for k, a, idx in lobes:
        ph = p[idx].sum()
        if ph > 2 * density * len(idx):                     # at least 3 dB above the noise it sits in
            p_harm += ph - density * len(idx)
            harms.append((k, a, 10 * math.log10(ph / p_tone)))
        else:
            harms.append((k, a, None))
    p_noise = density * inband.sum()                        # noise under the lines counted too
    peak_tone = level[k0].max()
    # Other lines: local maxima in the leftover bins, 13 dB or more above the mean noise per bin.
    rest = np.where(noise_bins, level, -np.inf)
    others = []
    for k in np.argsort(rest)[::-1]:
        if rest[k] < 10 * math.log10(density) + 13 or len(others) == 3:
            break
        if all(abs(k - j) > GUARD for j, _ in others):
            others.append((int(k), float(rest[k])))
    spur = np.where(inband & ~np.isin(np.arange(n), k0), level, -np.inf)
    ks = int(np.argmax(spur))
    return Result(
        tone_mhz=float(freqs[k0[np.argmax(p[k0])]]),
        tone_dbfs=float(peak_tone),
        snr_db=10 * math.log10(p_tone / p_noise),
        thd_dbc=10 * math.log10(p_harm / p_tone) if p_harm > 0 else float("-inf"),
        sinad_db=10 * math.log10(p_tone / (p_noise + p_harm)),
        sfdr_dbc=float(peak_tone - level[ks]),
        worst_spur_mhz=float(freqs[ks]),
        harmonics=harms,
        others=[(float(freqs[k]), float(lv - peak_tone)) for k, lv in others],
    )


def full_band_snr(snr_passband_db: float, fs_out: float = fc.FS_OUT) -> float:
    """SNR over the whole first Nyquist zone (fs/2 = the capture's span), from SNR in the passband,
    assuming flat noise: the zone holds fs_out / (2 * PASSBAND) times more of it."""
    return snr_passband_db - 10 * math.log10(fs_out / (2 * PASSBAND))


def calibrate(gen_dbm: float, measured_dbfs: float, cable_loss_db: float = 0.0) -> float:
    """dB to add to a capture's dBFS to get dBm at the SMA, at this frequency."""
    return (gen_dbm - cable_loss_db) - measured_dbfs


def simulate(f: float = 1500.0, amp: float = 0.25, harmonics_dbc: dict[int, float] | None = None,
             spur: tuple[float, float] | None = (1700.0, -70.0), noise_dbfs: float = -60.0,
             n: int = 16384, nco: float = fc.NCO, seed: int = 4) -> np.ndarray:
    """A capture of a tone at f with harmonics (dBc, at their aliases), one other spur
    (MHz, dBc) and white noise, rounded like transfer()."""
    harmonics_dbc = {2: -62.0, 3: -58.0} if harmonics_dbc is None else harmonics_dbc
    rng = np.random.default_rng(seed)
    t = np.arange(n) / fc.FS_OUT
    x = amp * np.exp(2j * np.pi * (f - nco) * t)
    for k, dbc in harmonics_dbc.items():
        a, _ = nq.alias(k * f, FS_ADC)
        x = x + amp * 10 ** (dbc / 20) * np.exp(2j * np.pi * ((a - nco) * t + 0.1 * k))
    if spur:
        x = x + amp * 10 ** (spur[1] / 20) * np.exp(2j * np.pi * (spur[0] - nco) * t)
    sigma = math.sqrt(10 ** (noise_dbfs / 10) / 2)
    x = x + sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    q = lambda v: np.clip(np.round(v * 2**15), -2**15, 2**15 - 1) * 2**-15
    return q(x.real) + 1j * q(x.imag)


def report(r: Result) -> str:
    lines = [f"tone {r.tone_mhz:.1f} MHz at {r.tone_dbfs:.1f} dBFS"]
    for k, a, dbc in r.harmonics:
        size = f"{dbc:.1f} dBc" if dbc is not None else "in the noise"
        lines.append(f"  harmonic {k}: {k} x tone lands at {a:.1f} MHz, {size}")
    for a, dbc in r.others:
        lines.append(f"  not a harmonic: {a:.1f} MHz, {dbc:.1f} dBc")
    lines.append(f"  largest line besides the tone: {r.worst_spur_mhz:.1f} MHz, SFDR {r.sfdr_dbc:.1f} dBc")
    lines.append(f"SNR {r.snr_db:.1f} dB in the passband ({full_band_snr(r.snr_db):.1f} dB over fs/2), "
                 f"THD {r.thd_dbc:.1f} dBc, SINAD {r.sinad_db:.1f} dB, ENOB {r.enob:.1f} bits at this level")
    return "\n".join(lines)


def capture_board(tx: int, rx: int, f: float, gain: float, n: int) -> np.ndarray:
    from pynq.overlays.base import BaseOverlay

    base = BaseOverlay("base.bit")
    base.init_rf_clks()
    tx_ch, rx_ch = base.radio.transmitter.channel, base.radio.receiver.channel
    try:
        for ch in tx_ch:
            ch.control.enable = False
        tx_ch[tx].dac_block.MixerSettings["Freq"] = f
        tx_ch[tx].control.gain = gain
        tx_ch[tx].control.enable = True
        rx_ch[rx].transfer(n)
        return rx_ch[rx].transfer(n)
    finally:
        for ch in tx_ch:
            ch.control.enable = False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--simulate", action="store_true")
    mode.add_argument("--board", action="store_true")
    mode.add_argument("--calibrate", nargs=2, type=float, metavar=("GEN_DBM", "MEASURED_DBFS"))
    ap.add_argument("--cable-loss", type=float, default=0.0, help="dB lost between generator and SMA")
    ap.add_argument("--tone", type=float, default=1500.0)
    ap.add_argument("--gain", type=float, default=0.25)
    ap.add_argument("--n", type=int, default=16384)
    ap.add_argument("--tx", type=int, default=1)
    ap.add_argument("--rx", type=int, default=3)     # ADC_A
    args = ap.parse_args(argv)
    if args.calibrate:
        off = calibrate(*args.calibrate, cable_loss_db=args.cable_loss)
        print(f"add {off:+.1f} dB to dBFS for dBm at the SMA, at this frequency")
        return 0
    if args.board:
        x = capture_board(args.tx, args.rx, args.tone, args.gain, args.n)
    else:
        x = simulate(args.tone, n=args.n)
    print(report(analyze(x, args.tone)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
