#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Measure the delay between two channels, and say how far to trust the answer.

    python3 skew.py --simulate                    1 sample of skew, 11 tones, 60 dB SNR
    python3 skew.py --simulate --skew 8 --invert  one fabric word late, and upside down
    python3 skew.py capture.npy --fs 4000 --tones 211 229 1171     a (channels, samples) array

Two independent methods. They must agree:

  phase slope        fit each tone in both channels; delay is the slope of phase against frequency,
                     and the intercept at 0 Hz says whether something other than delay is going on
  cross-correlation  slide one channel over the other; whole samples from the peak, the rest from
                     the phase of the cross spectrum

Sign: a positive skew means the second channel is late. b(t) = a(t - skew), so its phase falls by
360 x f x skew degrees.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

C_MM_PER_PS = 0.299792458  # light in vacuum


# ------------------------------------------------------------------ units
def sample_ps(fs_msps: float) -> float:
    return 1e6 / fs_msps


def degrees(skew_ps: float, f_mhz: float) -> float:
    """Phase a delay of skew_ps makes at f_mhz, in degrees."""
    return 360.0 * f_mhz * skew_ps * 1e-6


def cable_mm(skew_ps: float, velocity: float = 0.7) -> float:
    """Length of cable with this much delay. velocity is the cable's velocity factor."""
    return skew_ps * C_MM_PER_PS * velocity


# ------------------------------------------------------------------ one tone
def tone(x: np.ndarray, f_mhz: float, fs_msps: float) -> complex:
    """Least-squares amplitude and phase of a tone of known frequency (with a DC term).

    Fitting all tones at once (see tones()) is better when they are close together."""
    return tones(x, [f_mhz], fs_msps)[0]


@lru_cache(maxsize=8)
def _fit(n: int, freqs: tuple, fs_msps: float, is_complex: bool) -> np.ndarray:
    """The matrix that turns n samples into tone amplitudes. Kept, because captures come in batches."""
    w = 2 * np.pi * np.asarray(freqs) / fs_msps
    k = np.arange(n)[:, None]
    if is_complex:
        basis = np.hstack([np.exp(1j * k * w), np.ones((n, 1))])
    else:
        basis = np.hstack([np.cos(k * w), -np.sin(k * w), np.ones((n, 1))])
    return np.linalg.solve(basis.conj().T @ basis, basis.conj().T)


def tones(x: np.ndarray, freqs_mhz, fs_msps: float) -> np.ndarray:
    """Least-squares complex amplitude of several known tones in one real or complex capture."""
    x = np.asarray(x)
    f = tuple(float(v) for v in freqs_mhz)
    c = _fit(x.size, f, float(fs_msps), bool(np.iscomplexobj(x))) @ x
    return c[: len(f)] if np.iscomplexobj(x) else c[: len(f)] + 1j * c[len(f) : 2 * len(f)]


def wrap(deg):
    """Into (-180, 180]."""
    return -((-np.asarray(deg, float) + 180.0) % 360.0 - 180.0)


def phase_difference(a, b, freqs_mhz, fs_msps) -> np.ndarray:
    """Phase of b minus phase of a at each tone, degrees, wrapped."""
    return wrap(np.degrees(np.angle(tones(b, freqs_mhz, fs_msps) * np.conj(tones(a, freqs_mhz, fs_msps)))))


# ------------------------------------------------------------------ phase slope
@dataclass
class Slope:
    skew_ps: float
    intercept_deg: float
    residual_deg: float  # rms distance of the points from the line


def phase_slope(freqs_mhz, dphi_deg, max_skew_ps: float) -> Slope:
    """Delay from phase against frequency.

    Phase is only known to a whole turn. Every delay up to max_skew_ps is tried on a fine grid. Around
    each one where the tones nearly agree a straight line is fitted, and the line with the smallest
    scatter wins. If the closest pair of tones is more than 1/(2 max_skew) apart, two delays can fit
    equally well, and this refuses to guess.
    """
    f = np.asarray(freqs_mhz, float)
    p = np.asarray(dphi_deg, float)
    if f.size < 3:
        raise ValueError("need 3 or more tones to fit a slope and check it")
    gap = np.min(np.diff(np.sort(f)))
    if gap > 1e6 / (2 * max_skew_ps):
        raise ValueError(f"closest tones are {gap:g} MHz apart: ambiguous beyond +-{1e6 / (2 * gap):.0f} ps")
    step = 1e6 / (np.ptp(f) * 8)
    grid = np.arange(-max_skew_ps, max_skew_ps + step, step)
    score = np.abs(np.exp(1j * np.radians(p[None, :] + 360e-6 * f[None, :] * grid[:, None])).sum(axis=1))
    best = None
    # The grid is up to half a step off the true delay, which costs a score of less than 5 %.
    for coarse in grid[score > 0.9 * score.max()]:
        rest = p + degrees(coarse, f)
        centre = np.degrees(np.angle(np.exp(1j * np.radians(rest)).sum()))
        unwrapped = centre + wrap(rest - centre)
        m, c = np.polyfit(f, unwrapped, 1)
        res = float(np.sqrt(np.mean((unwrapped - (m * f + c)) ** 2)))
        delay = coarse - m / 360e-6
        if abs(delay) <= max_skew_ps + step and (best is None or res < best.residual_deg):
            best = Slope(delay, float(wrap(c)), res)
    if best is None:
        raise ValueError("no delay within the limit fits these phases")
    return best


# ------------------------------------------------------------------ cross-correlation
def correlate(a, b, max_lag: int = 64) -> tuple[np.ndarray, np.ndarray]:
    """Lags and cross-correlation of b against a. A positive lag means b is late.

    The search stops at +-max_lag on purpose. Tones on a common grid repeat, so the correlation has
    more peaks nearly as tall as the real one further out, and noise or a fraction of a sample can
    make the wrong one win. Search only the skews your hardware could produce."""
    a, b = np.asarray(a) - np.mean(a), np.asarray(b) - np.mean(b)
    n = a.size
    m = 2 ** math.ceil(math.log2(2 * n))
    r = np.fft.ifft(np.fft.fft(b, m) * np.conj(np.fft.fft(a, m)))
    r = r if np.iscomplexobj(a) else r.real
    lags = np.arange(-max_lag, max_lag + 1)
    return lags, r[lags % m]


def whole_samples(a, b, max_lag: int = 64) -> int:
    """The lag of the correlation peak. A negative peak (an inverted channel) counts too."""
    lags, r = correlate(a, b, max_lag)
    return int(lags[int(np.argmax(np.abs(r)))])


def parabola(a, b) -> float:
    """Skew in samples from three points round the peak. Quick, popular, and biased."""
    lags, r = correlate(a, b)
    i = int(np.argmax(np.abs(r)))
    if np.iscomplexobj(r):
        r = np.abs(r)
    y0, y1, y2 = (r[i - 1], r[i], r[i + 1])
    return float(lags[i] + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2))


def cross_spectrum(a, b, fs_msps: float, keep: float = 0.05) -> float:
    """Skew in samples from the phase of the cross spectrum, weighted by its power.

    First remove the whole samples, so the phase cannot wrap. Then fit a line through 0 Hz using
    only bins within `keep` of the strongest one: the rest hold noise and no signal."""
    k = whole_samples(a, b)
    a, b = np.asarray(a) - np.mean(a), np.asarray(b) - np.mean(b)
    a, b = (a[: a.size - k], b[k:]) if k >= 0 else (a[-k:], b[: b.size + k])
    w = np.hanning(a.size)
    fa, fb = np.fft.fft(a * w), np.fft.fft(b * w)
    g = fb * np.conj(fa)
    f = np.fft.fftfreq(a.size)  # cycles per sample
    use = np.abs(g) > keep * np.abs(g).max()
    if not np.iscomplexobj(a):
        use &= f > 0
    f, g = f[use], g[use]
    if g.real.sum() < 0:  # inverted channel
        g = -g
    phase = np.angle(g) / (2 * np.pi)  # turns
    weight = np.abs(g)
    return float(k - np.sum(weight * f * phase) / np.sum(weight * f * f))


# ------------------------------------------------------------------ how good can it be
def sigma_phase_deg(n: int, snr_db: float) -> float:
    """Best standard deviation of a phase difference between two channels, one tone, degrees.

    Each channel's phase has a variance of at least 1/(N x SNR) rad^2 for a real tone of known
    frequency (the Cramer-Rao bound), and two independent channels add."""
    return math.degrees(math.sqrt(2.0 / (n * 10 ** (snr_db / 10))))


def sigma_skew_tone_ps(f_mhz: float, n: int, snr_db: float) -> float:
    """Best standard deviation of a skew from one tone at f_mhz."""
    return sigma_phase_deg(n, snr_db) / 360.0 / f_mhz * 1e6


def sigma_skew_slope_ps(freqs_mhz, n: int, snr_db_per_tone: float) -> float:
    """Best standard deviation of a skew from a straight-line fit with a free intercept."""
    f = np.asarray(freqs_mhz, float)
    return sigma_phase_deg(n, snr_db_per_tone) / 360.0 / math.sqrt(np.sum((f - f.mean()) ** 2)) * 1e6


def jump_bound(trials: int, jumps: int = 0, confidence: float = 0.95) -> float:
    """Highest jump probability still consistent with seeing `jumps` or fewer in `trials` restarts."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        p = (lo + hi) / 2
        tail = sum(math.comb(trials, k) * p**k * (1 - p) ** (trials - k) for k in range(jumps + 1))
        lo, hi = (p, hi) if tail > 1 - confidence else (lo, p)
    return hi


def trials_for(p: float, confidence: float = 0.95) -> int:
    """Clean restarts needed before you may say the jump probability is below p."""
    return math.ceil(math.log(1 - confidence) / math.log(1 - p))


def separate(m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Split loopback delays m[dac, adc] into a DAC part and an ADC part, each relative to its first.

    Every path is DAC(i) + cable + ADC(j). Patch every DAC to every ADC with the SAME cable and the
    average over a row removes the ADCs, the average over a column removes the DACs."""
    m = np.asarray(m, float)
    d, a = m.mean(axis=1), m.mean(axis=0)
    return d - d[0], a - a[0]


# ------------------------------------------------------------------ a capture to practise on
def simulate(skew_samples: float, freqs_mhz, fs_msps: float, n: int = 16384, snr_db: float = 60.0,
             extra_ps: float = 0.0, invert: bool = False, phase_deg: float = 0.0, seed: int = 1,
             bits: int = 14) -> np.ndarray:
    """Two channels hearing the same tones. snr_db is per tone. extra_ps is cable, skew is samples."""
    rng = np.random.default_rng(seed)
    f = np.asarray(freqs_mhz, float)
    start = rng.uniform(0, 2 * np.pi, f.size)
    amp = 0.9 / f.size
    t = np.arange(n) / fs_msps  # us
    tau = skew_samples / fs_msps + extra_ps * 1e-6
    x = []
    for ch in range(2):
        arg = 2 * np.pi * f[:, None] * (t - ch * tau) + start[:, None] + ch * math.radians(phase_deg)
        y = amp * np.cos(arg).sum(axis=0) * (-1 if ch and invert else 1)
        y = y + rng.normal(0, amp / math.sqrt(2) / 10 ** (snr_db / 20), n)
        x.append(np.round(y * 2 ** (bits - 1)) / 2 ** (bits - 1))
    return np.array(x)


# Primes, so they share no grid but 1 MHz; 18 MHz apart at the bottom, so +-27 ns is unambiguous;
# 1222 MHz from first to last, so the slope is sharp.
DEFAULT_TONES = [211.0, 229.0, 313.0, 449.0, 587.0, 733.0, 887.0, 1031.0, 1171.0, 1307.0, 1433.0]


def report(a, b, freqs, fs, max_skew_samples: float = 64.0) -> Slope:
    t1 = sample_ps(fs)
    dphi = phase_difference(a, b, freqs, fs)
    print("   tone MHz   phase difference")
    for f, p in zip(freqs, dphi):
        print(f"   {f:8.1f}   {p:+9.3f} deg")
    s = phase_slope(freqs, dphi, max_skew_samples * t1)
    x = cross_spectrum(a, b, fs) * t1
    print(f"phase slope        {s.skew_ps:+10.3f} ps = {s.skew_ps / t1:+.4f} samples of {t1:.2f} ps")
    print(f"cross-correlation  {x:+10.3f} ps = {x / t1:+.4f} samples")
    print(f"intercept at 0 Hz  {s.intercept_deg:+10.3f} deg, points within {s.residual_deg:.3f} deg rms of the line")
    k = round(s.skew_ps / t1)
    left = s.skew_ps - k * t1
    print(f"reads as           {k:+d} whole samples and {left:+.2f} ps ({cable_mm(left):+.2f} mm of cable at 0.7 c)")
    if abs(abs(s.intercept_deg) - 180) < 20:
        print("                   180 deg at 0 Hz: one channel is inverted. That is wiring, not time")
    elif abs(s.intercept_deg) > 5:
        print("                   the line misses 0 Hz: an NCO phase or a network that is not pure delay")
    return s


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help=".npy array of shape (channels, samples)")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--fs", type=float, default=4915.2, help="sample rate, MSPS")
    ap.add_argument("--tones", type=float, nargs="+", default=DEFAULT_TONES, help="MHz")
    ap.add_argument("--skew", type=float, default=1.0, help="simulated skew, samples")
    ap.add_argument("--cable", type=float, default=0.0, help="simulated extra cable, ps")
    ap.add_argument("--invert", action="store_true", help="simulate swapped P and N")
    ap.add_argument("--snr", type=float, default=60.0, help="simulated SNR per tone, dB")
    ap.add_argument("-n", type=int, default=16384, help="samples")
    a = ap.parse_args(argv)
    if a.simulate:
        x = simulate(a.skew, a.tones, a.fs, a.n, a.snr, a.cable, a.invert)
        print(f"SIMULATED: {a.fs:g} MSPS, {a.n} samples, {len(a.tones)} tones at {a.snr:g} dB SNR each")
    elif a.file:
        x = np.load(a.file)
    else:
        ap.error("give a .npy file, or --simulate")
    for ch in range(1, x.shape[0]):
        if x.shape[0] > 2:
            print(f"--- channel {ch} against channel 0")
        report(x[0], x[ch], a.tones, a.fs)
    if a.simulate:
        print(f"noise limit        {sigma_skew_slope_ps(a.tones, a.n, a.snr):.4f} ps rms from the slope")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
