# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Fits for the standard calibrations, and for each one the questions an experienced person asks of the result.

Every judge_ function returns a list of complaints. An empty list means "nothing here contradicts anything else",
which is not the same as "true". NumPy and SciPy only: the functions work on data from any instrument.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import curve_fit
from scipy.stats import norm


def centre(iq: np.ndarray) -> complex:
    """Median of I and median of Q. np.median of complex numbers sorts by I and returns a random Q."""
    return complex(np.median(np.real(iq)), np.median(np.imag(iq)))


# ---- one exponential ---------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Decay:
    t1: float
    t1_err: float
    start: float          # the fitted value at zero delay
    floor: float          # and after a very long one
    resid: np.ndarray     # data minus fit


def fit_decay(t: np.ndarray, y: np.ndarray) -> Decay:
    """y = floor + (start - floor) exp(-t / t1). Any units for y."""
    t, y = np.asarray(t, float), np.asarray(y, float)
    span = np.ptp(t)
    def model(t: np.ndarray, t1: float, start: float, floor: float) -> np.ndarray:
        return floor + (start - floor) * np.exp(-t / t1)
    guess = (span / 3, y[0], y[-1])
    try:
        best, cov = curve_fit(model, t, y, guess, maxfev=20000)
        err = float(np.sqrt(cov[0, 0]))
    except RuntimeError:
        best, err = guess, np.inf
    return Decay(float(best[0]), err, float(best[1]), float(best[2]), y - model(t, *best))


def judge_decay(t: np.ndarray, d: Decay, expect: tuple[float, float] | None = None, tol: float = 0.05) -> list[str]:
    """`expect`: what the curve must start and end at, from the readout calibration, in the same units as y."""
    span, says = float(np.ptp(t)), []
    if not 0 < d.t1 < np.inf or d.t1 > span:
        says.append(f"T1 = {d.t1:.3g} us is longer than the {span:.3g} us sweep: the data hold a slope, not a decay")
    elif span < 3 * d.t1:
        says.append(f"the sweep covers only {span / d.t1:.1f} T1, so the floor is a guess: sweep to 3 to 5 T1")
    if d.t1_err > 0.2 * abs(d.t1):
        says.append(f"the error bar is {100 * d.t1_err / abs(d.t1):.0f} % of T1")
    if 0 < d.t1 < 2 * float(np.median(np.diff(t))):
        says.append("the whole decay fits between two points: take shorter steps")
    if expect is not None:
        size = abs(expect[0] - expect[1])
        for name, got, want in (("start", d.start, expect[0]), ("floor", d.floor, expect[1])):
            if abs(got - want) > tol * size:
                says.append(f"the {name} is {got:.3g}, the calibration says {want:.3g}")
    runs = np.sum(np.diff(np.sign(d.resid)) != 0) + 1
    n = len(d.resid)
    if n >= 12 and runs < n / 2 - 1.96 * np.sqrt(n) / 2:
        says.append("the residuals come in long runs of one sign: this is not one exponential")
    return says


# ---- one sine ----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Rabi:
    pi: float             # the setting that turns the qubit over once
    pi_err: float
    low: float            # the extremes of the fitted sine
    high: float
    start: float          # the fitted value at zero
    resid: np.ndarray


def fit_rabi(x: np.ndarray, y: np.ndarray) -> Rabi:
    """y = middle - half cos(pi x / x_pi), with no decay. x is the gain, or the length of a square pulse."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    def model(x: np.ndarray, pi: float, middle: float, half: float) -> np.ndarray:
        return middle - half * np.cos(np.pi * x / pi)
    def slopes(x: np.ndarray, pi: float, _middle: float, half: float) -> np.ndarray:
        """Exact derivatives. SciPy's numerical ones fail for a parameter that starts at 0."""
        u = np.pi * x / pi
        return np.column_stack([-half * np.sin(u) * u / pi, np.ones(len(x)), -np.cos(u)])
    best, cov, cost = None, None, np.inf
    for turns in np.geomspace(0.3, len(x) / 4, 40):                        # half turns in the sweep; a sine fit needs a start
        guess = (np.ptp(x) / turns, y.mean(), np.sign(y.mean() - y[0]) * np.ptp(y) / 2)
        try:
            p, c = curve_fit(model, x, y, guess, jac=slopes, maxfev=2000)
        except RuntimeError:
            continue
        r = float(np.sum((y - model(x, *p)) ** 2))
        if p[0] > 0 and r < cost:
            best, cov, cost = p, c, r
    if best is None:
        raise ValueError("no sine fits")
    pi, middle, half = best
    return Rabi(float(pi), float(np.sqrt(cov[0, 0])), float(middle - abs(half)), float(middle + abs(half)),
                float(middle - half), y - model(x, *best))


def judge_rabi(x: np.ndarray, r: Rabi, expect: tuple[float, float] | None = None, tol: float = 0.07) -> list[str]:
    """`expect`: the readings of an idle qubit and of one that a perfect pi pulse has turned over, from single shots."""
    says = []
    if r.pi > np.max(x):
        says.append("the sweep ends before the first maximum: the pi setting is an extrapolation")
    if r.pi < 4 * float(np.median(np.diff(x))):
        says.append("fewer than 4 points per half turn: the curve may be an alias")
    if expect is not None:
        ground, excited = expect
        size = (r.high - r.low) / abs(excited - ground)
        if size > 1 + tol:
            says.append(f"the contrast is {size:.2f} times what the two states allow: impossible for a qubit")
        elif size < 1 - tol:
            says.append(f"the contrast is only {size:.2f} of what the two states allow: detuned drive, decay, or warm qubit")
        if abs(r.start - ground) > tol * abs(excited - ground):
            says.append("at zero drive the reading is not that of an idle qubit")
    runs, n = np.sum(np.diff(np.sign(r.resid)) != 0) + 1, len(r.resid)
    if n >= 12 and runs < n / 2 - 1.96 * np.sqrt(n) / 2:
        says.append("the residuals come in long runs of one sign: this is not one sine")
    return says


# ---- two clouds --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Readout:
    angle: float          # rotate by this (radians) and the difference between the states lies along I
    threshold: float      # on the rotated I
    sigma: float          # of one shot, along the rotated axis, in the units of the data
    separation: float     # between the two centres, in the same units
    p_eg: float           # read "excited" although prepared in the ground state
    p_ge: float           # read "ground" although prepared excited
    smear: float          # spread along the line between the centres over sigma, for the worse of the two clouds

    @property
    def snr(self) -> float:
        """Distance between the clouds in units of one cloud's sigma."""
        return self.separation / self.sigma

    @property
    def overlap(self) -> float:
        """The error that two Gaussian clouds this far apart must make, each way."""
        return float(norm.sf(self.snr / 2))

    @property
    def fidelity(self) -> float:
        """1 - P(e|g) - P(g|e). Some papers divide the errors by two, which gives a nicer number."""
        return 1 - self.p_eg - self.p_ge


def calibrate_readout(g: np.ndarray, e: np.ndarray) -> Readout:
    """From single shots after preparing ground and excited, as complex I + jQ."""
    lo, hi = centre(g), centre(e)
    angle = -float(np.angle(hi - lo))
    gr, er = np.real(g * np.exp(1j * angle)), np.real(e * np.exp(1j * angle))
    across = np.concatenate([np.imag(g * np.exp(1j * angle)) - np.median(np.imag(g * np.exp(1j * angle))),
                             np.imag(e * np.exp(1j * angle)) - np.median(np.imag(e * np.exp(1j * angle)))])
    sigma = 1.4826 * float(np.median(np.abs(across)))                      # across the line: decay does not widen it
    mid = (np.median(gr) + np.median(er)) / 2
    return Readout(angle, float(mid), sigma, float(abs(hi - lo)), float(np.mean(gr > mid)), float(np.mean(er <= mid)),
                   float(max(np.std(gr), np.std(er))) / sigma)


def floor_errors(snr: float, window: float, t1: float, p_idle: float) -> tuple[float, float]:
    """The smallest (P(e|g), P(g|e)) that physics allows with a threshold half way and a perfect pi pulse."""
    blur = float(norm.sf(snr / 2))
    lost = window / (2 * t1)                     # an excited qubit that decays in the first half of the window reads g
    return p_idle + (1 - 2 * p_idle) * blur, p_idle + lost + (1 - 2 * p_idle - lost) * blur


def judge_readout(r: Readout, shots: int, window: float, t1: float, p_idle: float = 0.0) -> list[str]:
    """`p_idle`: how often an idle qubit is found excited. Leave it at 0 if nobody has measured it."""
    says = []
    for name, got, least in zip(("P(e|g)", "P(g|e)"), (r.p_eg, r.p_ge), floor_errors(r.snr, window, t1, p_idle),
                                strict=True):
        spread = np.sqrt(max(least, 1 / shots) / shots)
        if got < least - 3 * spread:
            says.append(f"{name} = {100 * got:.2g} %, but no less than {100 * least:.2g} % is possible: too good to be true")
        elif got > 2.5 * least + 0.02:
            says.append(f"{name} = {100 * got:.2g} %, where {100 * least:.2g} % is possible: idle population, preparation or threshold")
    if r.smear > 1.7:
        says.append(f"a cloud is {r.smear:.1f} times wider along the line than across it: each preparation makes both states")
    if r.snr < 2:
        says.append(f"the clouds are {r.snr:.1f} sigma apart: single shots mean little")
    return says
