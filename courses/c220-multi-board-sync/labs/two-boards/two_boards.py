#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 5: two boards as one array, on a laptop.

    python3 two_boards.py --clocks free          each board on its own oscillator
    python3 two_boards.py --clocks ref           a shared 10 MHz reference and nothing else
    python3 two_boards.py --clocks gpsdo         a GPS-disciplined oscillator at each board
    python3 two_boards.py --clocks sysref        shared reference, SYSREF and trigger
    python3 two_boards.py --clocks slip          the same, and one board slips a 10 MHz cycle half way
    python3 two_boards.py --all                  one line for each
    python3 two_boards.py --load a.npz b.npz     captures you saved from two real boards

Both boards see the same noise-like signal at 1000 MHz, buried in noise of their own. Each run takes
40 captures of 4096 complex samples at 307.2 MSPS, 15 seconds apart. The same functions work on
captures from real boards: see measure() and combine().
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "clocks"))
import clocks as ck  # noqa: E402

FS, N, RF = 307.2e6, 4096, 1000e6
BAND = 200e6                       # the common signal fills this much of the 307.2 MHz
MODES = ("free", "ref", "gpsdo", "sysref", "slip")


# ---------------------------------------------------------------- the two boards
@dataclass
class Pair:
    """What one way of sharing clocks does to board B, compared with board A."""

    time_error: np.ndarray         # seconds: how far B's sample clock is ahead of A's at each capture
    start_offset: np.ndarray       # samples: difference in when the two captures began
    phase0: float = 0.0            # radians: B's NCO phase against A's


def make_pair(mode: str, t: np.ndarray, rng: np.random.Generator) -> Pair:
    zero = np.zeros(t.size)
    cable = 0.22e-9                                                 # 45 mm of extra coax to board B
    warm = 6e-12 * np.sin(2 * np.pi * t / 420 + 0.5)                # a few ps as the air conditioning cycles
    if mode == "free":
        y = rng.uniform(-1e-6, 1e-6, 2)                             # two TCXOs, each within 1 ppm
        return Pair((y[1] - y[0]) * (t + 2.0), zero, rng.uniform(0, 2 * np.pi))
    if mode == "ref":                                               # same frequency; a software trigger starts each capture
        return Pair(zero + cable + warm, np.round(rng.uniform(-900, 900, t.size)), rng.uniform(0, 2 * np.pi))
    if mode == "gpsdo":
        n = int(t[-1]) + 20001
        xs = []
        for _ in range(2):
            o = ck.Osc(ck.OCXO.white_fm, ck.OCXO.random_walk, rng.normal(0, 1e-9))
            x = ck.discipline(ck.oscillator(o, n, 1.0, rng), ck.gps_pps(n, 1.0, rng), 1.0, 1000.0)
            xs.append(x[20000 + t.astype(int)])                     # after it has settled for five hours
        return Pair(xs[1] - xs[0], zero, rng.uniform(0, 2 * np.pi))
    x = zero + cable + warm
    if mode == "slip":
        x = x + np.where(np.arange(t.size) >= t.size // 2, 100e-9, 0.0)
    return Pair(x, zero, 0.0)


def captures(pair: Pair, i: int, rng: np.random.Generator, snr_db: float = 0.0):
    """Capture i on both boards. Returns a, b and the signal alone as board A saw it."""
    L = 1 << 15
    f = np.fft.fftfreq(L, 1 / FS)
    s_f = np.fft.fft(rng.standard_normal(L) + 1j * rng.standard_normal(L)) * (np.abs(f) < BAND / 2)
    s_f /= np.sqrt(np.mean(np.abs(np.fft.ifft(s_f)) ** 2))
    x = float(pair.time_error[i])
    late = pair.start_offset[i] / FS - x                            # B's sample 0 is the signal this much later
    if abs(late) * FS < L / 2 - N:
        b = np.fft.ifft(s_f * np.exp(2j * np.pi * f * late))        # the envelope moves
    else:                                                           # no overlap at all: a different stretch of signal
        b = np.fft.ifft(np.fft.fft(rng.standard_normal(L) + 1j * rng.standard_normal(L)) * (np.abs(f) < BAND / 2))
        b /= np.sqrt(np.mean(np.abs(b) ** 2))
    b = b * np.exp(-2j * np.pi * RF * x + 1j * pair.phase0)         # and so does the carrier
    at = slice(L // 2, L // 2 + N)
    s = np.fft.ifft(s_f)[at]
    sigma = 10 ** (-snr_db / 20) / np.sqrt(2)
    noise = sigma * (rng.standard_normal((2, N)) + 1j * rng.standard_normal((2, N)))
    return s + noise[0], b[at] + noise[1], s


# ---------------------------------------------------------------- the measurement: works on real captures too
@dataclass
class Match:
    lag: float                     # seconds: how far b is behind a (positive: b's samples come later)
    phase: float                   # degrees: b against a at the band centre, once the lag is removed
    coherence: float               # 0 to 1
    found: bool                    # False when the best match is no better than chance


def measure(a: np.ndarray, b: np.ndarray, fs: float = FS, band: float = BAND) -> Match:
    """Find b's delay and phase against a. First a correlation peak to the nearest sample, then the slope
    of the phase across the band for the rest."""
    n = len(a)
    spec = np.fft.fft(b, 2 * n) * np.conj(np.fft.fft(a, 2 * n))
    corr = np.fft.ifft(spec)
    k = int(np.argmax(np.abs(corr)))
    scale = np.sqrt(np.sum(np.abs(a) ** 2) * np.sum(np.abs(b) ** 2))
    whole = k if k < n else k - 2 * n
    overlap = (n - abs(whole)) / n
    found = np.abs(corr[k]) / scale > 5 / np.sqrt(n)               # chance gives about 3 / sqrt(n)
    f = np.fft.fftfreq(2 * n, 1 / fs)
    use = np.abs(f) < 0.45 * band
    cross = spec * np.exp(2j * np.pi * f * whole / fs)              # take the whole samples out
    # Average over blocks of bins before taking angles, so that noise does not wrap the phase.
    order = np.argsort(f[use])
    blocks = np.array_split(cross[use][order], 32)
    fb = np.array([b_.mean() for b_ in np.array_split(f[use][order], 32)])
    z = np.array([b_.sum() for b_ in blocks])
    ref = np.sum(z)
    ang = np.angle(z * np.conj(ref))
    w = np.abs(z)
    slope = np.sum(w * fb * ang) / np.sum(w * fb * fb)
    frac = -slope / (2 * np.pi)
    total = np.sum(z * np.exp(2j * np.pi * fb * frac))
    return Match(whole / fs + frac, float(np.degrees(np.angle(total))),
                 float(np.abs(corr[k]) / scale / max(overlap, 1e-3)), bool(found))


def align(b: np.ndarray, lag: float, phase_deg: float, fs: float = FS) -> np.ndarray:
    """Undo a delay and a phase."""
    f = np.fft.fftfreq(len(b), 1 / fs)
    return np.fft.ifft(np.fft.fft(b) * np.exp(2j * np.pi * f * lag)) * np.exp(-1j * np.radians(phase_deg))


def snr(y: np.ndarray, s: np.ndarray) -> float:
    """SNR of y in dB, knowing the clean signal s."""
    g = np.vdot(s, y) / np.vdot(s, s)
    return float(10 * np.log10(np.abs(g) ** 2 * np.mean(np.abs(s) ** 2) / np.mean(np.abs(y - g * s) ** 2)))


def combine(a, b, s, cal: Match) -> float:
    """SNR gained by adding the two boards with a fixed correction, over board A alone, in dB."""
    return snr(a + align(b, cal.lag, cal.phase), s) - snr(a, s)


def judge_lag(t: np.ndarray, lag: np.ndarray, rf: float = RF) -> str:
    """Name what the lag does. It is steady only if it stays well inside one cycle of the RF."""
    ns = lag * 1e9
    step = np.diff(ns)
    cycle = 1e9 / rf
    if np.ptp(ns) < cycle:
        return f"steady at {np.median(ns):.2f} ns"
    k = int(np.argmax(np.abs(step)))
    others = np.delete(step, k)
    if np.abs(others).max() < cycle:
        if abs(step[k]) > cycle:
            return f"steps by {step[k]:+.1f} ns at {t[k + 1]:.0f} s"
        return f"slides, {np.polyfit(t, ns, 1)[0] * 1e3:+.1f} ps/s on average"
    return "different in every capture"


# ---------------------------------------------------------------- one run
@dataclass
class Run:
    t: np.ndarray
    match: list[Match]
    gain_held: list[float]         # correct with the first capture's numbers and never again
    phase: tuple[str, str]         # from clocks.judge()
    lag: str                       # from judge_lag()


def run(mode: str, n_caps: int = 40, every: float = 15.0, seed: int = 220) -> Run:
    rng = np.random.default_rng([seed, MODES.index(mode)])
    t = np.arange(n_caps) * every
    pair = make_pair(mode, t, rng)
    match, gain = [], []
    for i in range(n_caps):
        a, b, s = captures(pair, i, rng)
        m = measure(a, b)
        match.append(m)
        gain.append(combine(a, b, s, match[0]))
    if sum(m.found for m in match) < n_caps // 2:
        return Run(t, match, gain, ("none", "nothing to compare"), "no match: the captures are of different moments")
    phase = ck.judge(t, np.array([m.phase for m in match]), RF)
    return Run(t, match, gain, phase, judge_lag(t, np.array([m.lag for m in match])))


def report(mode: str, r: Run, full: bool) -> None:
    if full:
        print(f"{mode}: board B against board A at 1000 MHz")
        print(f"{'t (s)':>6s} {'lag (ns)':>10s} {'phase (deg)':>12s} {'coherence':>10s} {'gain (dB)':>10s}")
        for i in range(0, len(r.t), 4):
            m = r.match[i]
            row = f"{m.lag * 1e9:10.2f} {m.phase:12.1f} {m.coherence:10.2f}" if m.found else f"{'none':>10s} {'-':>12s} {'-':>10s}"
            print(f"{r.t[i]:6.0f} {row} {r.gain_held[i]:10.1f}")
        print(f"  lag    {r.lag}\n  phase  {r.phase[0]}: {r.phase[1]}\n  gain   {np.mean(r.gain_held):.1f} dB on average; two equal boards can give 3.0")
    else:
        print(f"{mode:7s} gain {np.mean(r.gain_held):5.1f} dB   lag {r.lag:44s} phase {r.phase[0]}")


def compare_files(file_a: str, file_b: str) -> None:
    """Two files from two boards, each with x (captures by samples, complex), fs, and for every capture the
    time of its first sample as sec and tick, with tick_hz."""
    a, b = np.load(file_a), np.load(file_b)
    fs = float(a["fs"])
    for i in range(min(len(a["x"]), len(b["x"]))):
        late = float(int(b["sec"][i]) - int(a["sec"][i])) + (int(b["tick"][i]) - int(a["tick"][i])) / float(a["tick_hz"])
        m = measure(a["x"][i], b["x"][i], fs, 0.65 * fs)
        whole = round(late)
        note = ""
        if m.found and whole:
            note = f"   the captures overlap, so a label is wrong by {abs(whole)} s"
        print(f"capture {i}: labels say B started {late * 1e9:+.1f} ns after A; "
              + (f"lag {m.lag * 1e9:+.2f} ns, phase {m.phase:+.1f} deg, coherence {m.coherence:.2f}" if m.found else "no match") + note)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clocks", choices=MODES, default="sysref")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--load", nargs=2, metavar=("A", "B"), help="captures from two boards, as .npz files")
    ap.add_argument("--seed", type=int, default=220)
    a = ap.parse_args()
    if a.load:
        compare_files(*a.load)
        return 0
    for mode in MODES if a.all else (a.clocks,):
        report(mode, run(mode, seed=a.seed), full=not a.all)
    return 0


if __name__ == "__main__":
    sys.exit(main())
