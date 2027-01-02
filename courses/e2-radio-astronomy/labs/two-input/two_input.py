#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Correlate two inputs of an RFSoC 4x2 that hear the same noise through cables of different length.

    python3 two_input.py --simulate --mm 100                   a simulated bench, cable b 100 mm longer
    python3 two_input.py --simulate --terminated               both inputs closed with 50 ohms
    python3 two_input.py --simulate --mm 79 --no-filter        a noise source wider than the first zone
    python3 two_input.py --simulate --mm 100 --bare-source     a noise diode without an amplifier
    python3 two_input.py --board --pair a b --mm 100           the board, with your own noise source
    python3 two_input.py --board --pair a b --mm 100 --dac     the board, with DAC_A as the noise source

On the board this needs root, a PYNQ image of release 4.1.0 or newer, and the overlay from
https://github.com/strath-sdr/rfsoc_mts. It captures all four RF-ADCs at once, 8192 real samples each at
4000 MSPS, into memory. The correlator itself runs in Python, after the captures: F, then 4 bits, then X.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB.parent / "fx-correlator" / "solution"), str(LAB.parent / "xengine")]
import correlate as fx  # noqa: E402   the reference answer, so that this runs whatever state yours is in
import model  # noqa: E402

FS = 4000e6                                   # RF-ADC sample rate of the overlay, Hz
DEPTH = 8192                                  # samples in one capture
NFFT = 1024                                   # 512 channels of 3.90625 MHz
C = 299792458.0
NAMES = "abcd"
NOISE_DBFS_HZ = -154.0                        # DS926, typical, small signal: used by the simulation
FULL_SCALE_DBM = 1.0                          # DS926, at 0 dB of attenuation


# ------------------------------------------------------------------ the two benches
class Simulated:
    """Noise source, filter, splitter, two cables and two RF-ADCs. Every size here is a choice, except
    the RF-ADC's noise density and the size of its offset spurs, which are typical data sheet values."""

    def __init__(self, extra_mm=100.0, vf=0.70, pair="ab", source_dbm_hz=-105.0, lowpass=True, seed=1):
        self.rng = np.random.default_rng(seed)
        self.source, self.lowpass = source_dbm_hz, lowpass
        d = dict(zip(NAMES, (0.0, 4e-12, -9e-12, 11e-12)))               # skew of the four inputs
        self.delay = {pair[0]: d[pair[0]], pair[1]: d[pair[1]] + extra_mm * 1e-3 / (vf * C)}
        self.sign = {n: -1 if n in "cd" else 1 for n in NAMES}            # P and N swapped on the board
        self.gain = dict(zip(NAMES, (1.0, 0.94, 1.03, 0.97)))
        # Each ADC is built from slower ones with unequal offsets: a pattern that repeats every 8 samples.
        # Scaled so that a line at a multiple of fs/8 has -86 dBFS on average. 0 Hz gets as much again.
        r = np.random.default_rng(99)
        self.offsets = {n: (r.normal(0, np.sqrt(2), 8) + r.normal(0, 1)) * 10 ** (-86 / 20) for n in NAMES}

    def capture(self):
        """Real samples of every input, as a fraction of full scale. Inputs without a cable hear nothing."""
        over = 2                                                          # enough to hold zones 1 and 2
        n = DEPTH * over
        f = np.fft.rfftfreq(n, 1 / (FS * over))
        full = 10 ** ((self.source - FULL_SCALE_DBM) / 10)                # dBm/Hz to full scale sines per Hz
        shape = 1 / (1 + (400e6 / np.maximum(f, 1)) ** 8)                 # the source starts near 400 MHz
        shape = shape / (1 + (f / (1700e6 if self.lowpass else 3000e6)) ** 24)
        df = f[1]
        amp = np.sqrt(shape * full / 2 * df / 2) * n / np.sqrt(2)
        s = amp * (self.rng.standard_normal(len(f)) + 1j * self.rng.standard_normal(len(f)))
        own = np.sqrt(0.5 * 10 ** (NOISE_DBFS_HZ / 10) * FS / 2)
        out = {}
        for name in NAMES:
            y = self.rng.normal(0, own, DEPTH) + np.tile(self.offsets[name], DEPTH // 8)
            if name in self.delay:
                late = np.fft.irfft(s * np.exp(-2j * np.pi * f * self.delay[name]), n)
                y = y + self.sign[name] * self.gain[name] * late[::over]
            out[name] = np.clip(np.round(y * 2 ** 13), -2 ** 13, 2 ** 13 - 1) / 2 ** 13       # 14 bits
        return out


class Board:
    def __init__(self, dac=False):
        from rfsoc_mts.overlay import Overlay

        self.ol = Overlay(bitfile_name="mts-bypass.xsa", sync_on_init=True)    # tiles 224 and 226 in step
        self.names = [h.replace("adc_", "") for h in self.ol.signal_capture.bram_hierarchies]
        self.ol.signal_player.disable()
        if dac:
            self.ol.signal_player.load_signal(np.round(player_noise(self.ol.signal_player.length) * (2 ** 14 - 1)))
            self.ol.signal_player.enable()

    def capture(self):
        x = self.ol.signal_capture.capture_adc(iq=False).astype(float) / 2 ** 15
        return dict(zip(self.names, x))


def player_noise(n, low=100e6, high=1900e6, seed=5):
    """One period of noise for the DAC's memory, peak 1. It repeats, so its spectrum is a fine comb."""
    rng = np.random.default_rng(seed)
    f = np.fft.rfftfreq(n, 1 / FS)
    s = np.exp(2j * np.pi * rng.random(len(f))) * ((f > low) & (f < high))
    x = np.fft.irfft(s, n)
    return x / np.abs(x).max()


# ------------------------------------------------------------------ the correlator
def f_engine(x):
    """Frames x channels: windowed FFT of real samples. Channel k is k x 3.90625 MHz."""
    w = np.hanning(NFFT)
    return np.fft.rfft(x[: len(x) // NFFT * NFFT].reshape(-1, NFFT) * w, axis=1)[:, :-1] / np.sqrt(np.sum(w ** 2))


def correlate(source, pair, captures, bits=4):
    """Cross power and both powers per channel, summed over all frames, and the input levels."""
    total, level, peak = None, np.zeros(2), 0.0
    scale = None
    for _ in range(captures):
        raw = source.capture()
        x = [raw[n] for n in pair]
        level += [np.mean(v ** 2) for v in x]
        peak = max(peak, max(np.abs(v).max() for v in x))
        a, b = (f_engine(v) for v in x)
        if bits:
            if scale is None:                       # one gain per channel, set once, from the first capture
                target = 2.83 if bits == 4 else 2 ** (bits - 1) / 4          # rms in steps
                scale = [target / np.sqrt(np.mean(np.abs(v) ** 2, axis=0) / 2 + 1e-30) for v in (a, b)]
            a, b = (model.requant(np.round(v * s * 256), 256, 16, bits)[0] for v, s in zip((a, b), scale))
        one = np.array([np.sum(a * np.conj(b), axis=0), np.sum(np.abs(a) ** 2, axis=0), np.sum(np.abs(b) ** 2, axis=0)])
        total = one if total is None else total + one
    return dict(v=total[0], pa=total[1].real, pb=total[2].real, frames=captures * (DEPTH // NFFT),
                rms_dbfs=10 * np.log10(2 * level / captures), peak=peak, f=np.arange(NFFT // 2) * FS / NFFT)


def analyse(r, low=600e6, high=1500e6):
    """Delay, phase at 0 Hz and how straight the line is, over the part of the band with signal."""
    rho = fx.coefficient(r["v"], r["pa"], r["pb"])
    spur = np.abs(r["f"] / (FS / 8) - np.round(r["f"] / (FS / 8))) < 1.5 / (NFFT / 8)
    use = (r["f"] >= low) & (r["f"] < high)
    f, v = r["f"][use], np.where(spur, 0, rho)[use]                       # leave out the clock's own lines
    edge = len(v) // 10
    tau, mid = fx.fit_delay(v, f)
    zero = np.angle(np.exp(1j * (mid - 2 * np.pi * f.mean() * tau)))
    line = np.exp(1j * (zero + 2 * np.pi * f * tau))
    rest = np.degrees(np.angle(v * np.conj(line)))[edge:-edge]
    rest = rest[np.abs(v[edge:-edge]) > 0]
    return dict(rho=rho, tau=tau, zero_deg=np.degrees(zero), residual_deg=np.std(rest), mean_rho=np.abs(v[v != 0]).mean(), spur=spur)


def report(r, a, pair, extra_mm=None, vf=0.70):
    print(f"inputs {pair[0].upper()} and {pair[1].upper()}: {r['rms_dbfs'][0]:.1f} and {r['rms_dbfs'][1]:.1f} dBFS, "
          f"highest sample {100 * r['peak']:.1f} % of full scale")
    floor = 1 / np.sqrt(r["frames"])
    print(f"{r['frames']} frames of {NFFT}: noise of the coefficient {floor:.3f}")
    strong = np.flatnonzero(np.abs(a["rho"]) > 5 * floor)
    print(f"correlated channels: {len(strong)} of {len(a['rho'])}, mean coefficient from 600 to 1500 MHz {a['mean_rho']:.3f}")
    if a["mean_rho"] < 3 * floor:
        for k in strong:
            print(f"  {r['f'][k] / 1e6:8.2f} MHz   {abs(a['rho'][k]):.2f}")
        return
    print(f"{pair[1].upper()} is later than {pair[0].upper()} by {1e12 * a['tau']:+.1f} ps, phase at 0 Hz {a['zero_deg']:+.1f} deg, "
          f"scatter about the line {a['residual_deg']:.2f} deg")
    if extra_mm is not None:
        print(f"expected from {extra_mm:.0f} mm of cable at {vf:.2f} c: {1e9 * extra_mm / (vf * C):+.1f} ps")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--simulate", action="store_true")
    where.add_argument("--board", action="store_true")
    ap.add_argument("--pair", nargs=2, default=["a", "b"], choices=list(NAMES))
    ap.add_argument("--mm", type=float, default=None, help="how much longer the second cable is")
    ap.add_argument("--vf", type=float, default=0.70, help="velocity factor of the cable")
    ap.add_argument("--captures", type=int, default=250)
    ap.add_argument("--bits", type=int, default=4, help="bits after the F-engine, 0 for no limit")
    ap.add_argument("--dac", action="store_true", help="board: play noise from DAC_A")
    ap.add_argument("--terminated", action="store_true", help="simulation: no source")
    ap.add_argument("--no-filter", action="store_true", help="simulation: let the second zone in")
    ap.add_argument("--bare-source", action="store_true", help="simulation: 15 dB ENR and no amplifier")
    ap.add_argument("--save", metavar="FILE.npz")
    a = ap.parse_args()
    pair = "".join(a.pair)
    if a.board:
        source = Board(a.dac)
    else:
        level = -300.0 if a.terminated else -162.5 if a.bare_source else -105.0
        source = Simulated(a.mm or 0.0, a.vf, pair, level, not a.no_filter)
        print("simulated bench")
    r = correlate(source, pair, a.captures, a.bits)
    out = analyse(r)
    report(r, out, pair, a.mm, a.vf)
    if a.save:
        np.savez(a.save, f=r["f"], rho=out["rho"], pa=r["pa"], pb=r["pb"])


if __name__ == "__main__":
    main()
