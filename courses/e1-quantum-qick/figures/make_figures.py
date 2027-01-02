#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for E1, all computed on the simulated bench in ../labs/simboard. No QICK and no board needed.

    python3 figures/make_figures.py

Writes one JSON file per figure, for <Plot>. Nothing here was measured on hardware.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "labs"))
from simboard import experiments as ex  # noqa: E402
from simboard import judge  # noqa: E402
from simboard.chip import F_DECIMATED, Bench, Cable, Pulse, Qubit, Shot, Window, gaussian  # noqa: E402

Q = Qubit()
PI = ex.pi_gain(Q)


def save(name: str, settings: str, x: dict, y: dict, series: list[dict], **extra: object) -> None:
    def short(v: object) -> object:
        return [round(float(a), 4) for a in v] if isinstance(v, (np.ndarray, list)) else v
    body = {"settings": settings, "x": x, "y": y, "series": [{k: short(v) for k, v in s.items()} for s in series], **extra}
    (HERE / f"{name}.json").write_text(json.dumps(body, separators=(",", ":")) + "\n")


def levels() -> tuple[complex, complex]:
    b = Bench(Q, seed=90)
    return tuple(ex.singles(b, ex.shot(Q, g), 6000).mean() for g in (0.0, PI))


G, E = levels()


def scale(y: np.ndarray) -> np.ndarray:
    return np.real((y - G) * np.conj(E - G)) / abs(E - G) ** 2


def running_average() -> None:
    b = Bench(Q, seed=4)
    cal = judge.calibrate_readout(ex.singles(b, ex.shot(Q, 0.0), 2000), ex.singles(b, ex.shot(Q, PI), 2000))
    n = np.unique(np.geomspace(1, 10000, 160).astype(int))
    series = []
    for i in range(3):
        bits = np.real(ex.singles(b, ex.shot(Q, PI / 2), 10000) * np.exp(1j * cal.angle)) > cal.threshold
        series.append({"name": f"run {i + 1}", "x": n.astype(float), "y": np.cumsum(bits)[n - 1] / n})
    series += [{"name": "one standard error", "x": n.astype(float), "y": np.clip(0.49 + s * 0.5 / np.sqrt(n), 0, 1), "dash": True} for s in (1, -1)]
    series[-1]["name"] = "minus one standard error"
    save("running-average", "SIMULATED · QUARTER TURN · 2.5 US READOUT", {"label": "shots averaged", "log": True},
         {"label": "fraction read as excited", "min": 0, "max": 1}, series)


def rabi() -> None:
    gain = np.linspace(0, 1, 61)
    y = scale(ex.points(Bench(Q, seed=2), [ex.shot(Q, g) for g in gain], 400))
    fit = judge.fit_rabi(gain, y)
    fine = np.linspace(0, 1, 300)
    curve = (fit.high + fit.low) / 2 - (fit.high - fit.low) / 2 * np.cos(np.pi * fine / fit.pi)
    save("rabi-good", "SIMULATED · SIGMA 20 NS · 400 SHOTS PER POINT", {"label": "gain of the qubit pulse"},
         {"label": "0 idle, 1 turned over", "min": -0.2, "max": 1.4},
         [{"name": "data", "x": gain, "y": y, "style": "points"}, {"name": "fit", "x": fine, "y": curve}],
         marks=[{"x": round(fit.pi, 4), "y": round(fit.high, 3), "label": f"pi pulse, gain {fit.pi:.3f}"}])
    short = np.linspace(0, 1, 41)
    wrong = scale(ex.points(Bench(Q, seed=5), [ex.shot(Q, g) for g in short], 400)) * 1.35
    save("rabi-too-big", "SIMULATED · SIGMA 20 NS · 400 SHOTS PER POINT", {"label": "gain of the qubit pulse"},
         {"label": "0 idle, 1 turned over", "min": -0.2, "max": 1.5}, [{"name": "data", "x": short, "y": wrong, "style": "points"}],
         lines=[{"y": 0, "label": "idle"}, {"y": 1, "label": "excited, from single shots"}])
    print(f"rabi-good: pi at {fit.pi:.4f} +- {fit.pi_err:.4f}, from {fit.low:.2f} to {fit.high:.2f}")


def t1() -> None:
    def sweep(span: float, n: int, seed: int) -> tuple[np.ndarray, np.ndarray, judge.Decay]:
        wait = np.linspace(0.02, span, n)
        y = scale(ex.points(Bench(Q, seed=seed), [ex.shot(Q, PI, w) for w in wait], 400))
        return wait, y, judge.fit_decay(wait, y)
    wait, y, d = sweep(310.0, 32, 1)
    fine = np.linspace(0, 310, 200)
    save("t1-good", "SIMULATED · 32 DELAYS · 400 SHOTS PER POINT", {"label": "delay (us)"},
         {"label": "0 idle, 1 turned over", "min": -0.2, "max": 1.2},
         [{"name": "data", "x": wait, "y": y, "style": "points"},
          {"name": "fit", "x": fine, "y": d.floor + (d.start - d.floor) * np.exp(-fine / d.t1)}])
    print(f"t1-good: {d.t1:.1f} +- {d.t1_err:.1f} us, start {d.start:.2f}, floor {d.floor:.2f}")
    for seed in range(1, 60):
        wait, y, d = sweep(30.0, 21, seed)
        if 150 < d.t1 < 400:
            break
    save("t1-short", "SIMULATED · 21 DELAYS · 400 SHOTS PER POINT", {"label": "delay (us)"},
         {"label": "0 idle, 1 turned over", "min": -0.2, "max": 1.2},
         [{"name": "data", "x": wait, "y": y, "style": "points"},
          {"name": "fit", "x": wait, "y": d.floor + (d.start - d.floor) * np.exp(-wait / d.t1)}])
    print(f"t1-short: seed {seed}, {d.t1:.0f} +- {d.t1_err:.0f} us, start {d.start:.2f}, floor {d.floor:.2f}, chi {np.std(d.resid):.3f}")


def wrong_clock() -> None:
    """The table of gut check e1-gut-wrong-clock: T1 and a Ramsey fringe, with a true and with a stretched time axis."""
    offset, half = 0.15, gaussian(ex.SIGMA, ex.LENGTH, PI / 4)
    f_read, n = Q.f_r + Q.chi2 / 2, int(round(ex.READ * F_DECIMATED))

    def ramsey(wait: float) -> Shot:
        first, second = (Pulse(Q.qubit_ch, t, Q.f_q + offset, half, 0.002) for t in (0.0, ex.LENGTH + wait))
        start = second.end + 0.01
        probe = Pulse(0, start, f_read, np.array([ex.READ_GAIN], complex), ex.READ)
        return Shot((first, second, probe), (Window(0, start + Q.delay, n, f_read),), start + Q.delay + ex.READ + 300.0)

    def fringe(t: np.ndarray, f: float, t2: float, mid: float, size: float, phase: float) -> np.ndarray:
        return mid + size * np.exp(-t / t2) * np.cos(2 * np.pi * f * t + phase)

    for name, seed, stretch in (("old script", 1, 1.0), ("new script", 7, 614.4 / 409.6)):
        wait = np.linspace(0.02, 310.0, 32)
        d = judge.fit_decay(wait * stretch, scale(ex.points(Bench(Q, seed=seed), [ex.shot(Q, PI, w) for w in wait], 400)))
        short = np.linspace(0.02, 40.0, 61)
        y = scale(ex.points(Bench(Q, seed=seed), [ramsey(w) for w in short], 400))
        p, c = curve_fit(fringe, short * stretch, y, (offset / stretch, 50.0, 0.5, 0.5, 0.0))
        print(f"wrong-clock, {name}: T1 {d.t1:.1f} +- {d.t1_err:.1f} us, fringe {p[0]:.4f} +- {np.sqrt(c[0, 0]):.4f} MHz")


def clouds() -> None:
    b = Bench(Q, seed=7)
    g, e = (ex.singles(b, ex.shot(Q, v), 4000) for v in (0.0, PI))
    r = judge.calibrate_readout(g, e)
    save("clouds", "SIMULATED · 2.5 US READOUT · 1500 OF 4000 SHOTS", {"label": "I (ADC units)"}, {"label": "Q (ADC units)"},
         [{"name": n, "x": v[:1500].real, "y": v[:1500].imag, "style": "points"} for n, v in (("prepared ground", g), ("prepared excited", e))])
    def bars(name: str, g: np.ndarray, e: np.ndarray, note: str) -> None:
        r = judge.calibrate_readout(g, e)
        a, c = (np.real(v * np.exp(1j * r.angle)) - r.threshold for v in (g, e))
        edges = np.linspace(-26, 26, 66)
        mid = (edges[1:] + edges[:-1]) / 2
        save(name, note, {"label": "distance from the threshold, along the line (ADC units)"}, {"label": "shots per bin", "log": True, "min": 0.8},
             [{"name": n, "x": mid, "y": np.maximum(np.histogram(v, edges)[0], 0.8), "style": "step"}
              for n, v in (("prepared ground", a), ("prepared excited", c))], bands=[{"x0": -0.15, "x1": 0.15, "label": "threshold"}])
        floor = judge.floor_errors(r.snr, ex.READ, Q.t1, Q.p_th)
        print(f"{name}: {r.snr:.2f} sigma, P(e|g) {100 * r.p_eg:.2f} %, P(g|e) {100 * r.p_ge:.2f} %, fidelity {100 * r.fidelity:.1f} %, "
              f"overlap {100 * r.overlap:.2f} %, floors {100 * floor[0]:.1f} and {100 * floor[1]:.1f} %")
    bars("histogram-good", g, e, "SIMULATED · 4000 SHOTS EACH · LOG SCALE")
    q = replace(Q, noise=Q.noise / 1.8, t1=1e6, p_th=0.0)
    b = Bench(q, seed=8)
    bars("histogram-too-good", *(ex.singles(b, ex.shot(q, v, relax=5e6), 4000) for v in (0.0, PI)), "SIMULATED · 4000 SHOTS EACH · LOG SCALE")


def resonator() -> None:
    f = np.linspace(-4, 4, 321)
    lines = [1 / (1 + 2j * (f - s) / Q.kappa) for s in (0.0, Q.chi2)]
    save("resonator", f"SIMULATED · LINEWIDTH {Q.kappa} MHZ · SHIFT {Q.chi2} MHZ", {"label": "readout tone minus 5905 MHz (MHz)"},
         {"label": "amplitude, 1 at the peak", "min": 0, "max": 1.1},
         [{"name": "qubit in ground", "x": f, "y": np.abs(lines[0])}, {"name": "qubit excited", "x": f, "y": np.abs(lines[1])},
          {"name": "distance between the two, as I and Q", "x": f, "y": np.abs(lines[0] - lines[1]), "dash": True}])
    apart = np.abs(lines[0] - lines[1])
    print(f"resonator: furthest apart at {f[np.argmax(apart)]:.2f} MHz, {apart.max():.2f}; at the ground peak {apart[np.argmin(np.abs(f))]:.2f}")


def traces() -> None:
    def one(env: np.ndarray, dt: float, loss: float, noise: float = 12.0) -> tuple[np.ndarray, np.ndarray]:
        b = Bench(Cable(loss_db=loss, noise=noise), seed=3)
        shot = Shot((Pulse(0, 0.0, 500.0, env, dt),), (Window(0, 0.2, 360, 500.0),), 5.0)
        y = b.run([shot], 50, traces=True)[0][:, 0].mean(0) @ [1, 1j]
        return 0.2 + np.arange(360) / F_DECIMATED, np.abs(y)
    t, square = one(np.array([0.5 + 0j]), 0.2, 6.0)
    _, bell = one(gaussian(0.05, 0.2, 0.25, 0.001), 0.001, 6.0)
    save("loopback", "SIMULATED CABLE · 500 MHZ · 6 DB · 50 ROUNDS", {"label": "time since the start of the shot (us)"},
         {"label": "|I + jQ| (ADC units)", "min": 0}, [{"name": "const, gain 0.5", "x": t, "y": square}, {"name": "arb, gain 0.5", "x": t, "y": bell}])
    series = []
    for loss in (6.0, -6.0, -14.0):
        t, y = one(gaussian(0.05, 0.25, 0.5, 0.001), 0.001, loss)
        series.append({"name": f"{'loss' if loss > 0 else 'gain'} of {abs(loss):.0f} dB", "x": t, "y": y})
        print(f"clipped: {loss:+.0f} dB reaches {y.max():.0f}")
    save("clipped", "SIMULATED CABLE · GAUSSIAN, GAIN 1 · 50 ROUNDS", {"label": "time since the start of the shot (us)"},
         {"label": "|I + jQ| (ADC units)", "min": 0}, series)


def phase_runs() -> None:
    series = []
    for name, df in (("matched", 0.0), ("9.2 Hz apart", 9.155e-6)):
        b = Bench(Cable(), seed=6)
        shot = Shot((Pulse(0, 0.0, 500.0, np.array([0.3 + 0j]), 1.0),), (Window(0, 0.4, 500, 500.0 + df),), 5.0)
        series.append({"name": name, "x": np.arange(1, 21).astype(float), "style": "points",
                       "y": [float(np.angle(b.run([shot], 20)[0][:, 0].mean(0) @ [1, 1j], deg=True)) for _ in range(20)]})
    save("phase-runs", "SIMULATED CABLE · SAME PROGRAM, 20 TIMES", {"label": "run"}, {"label": "phase (degrees)", "min": -180, "max": 180}, series)


if __name__ == "__main__":
    for make in (running_average, rabi, t1, wrong_clock, clouds, resonator, traces, phase_runs):
        make()
