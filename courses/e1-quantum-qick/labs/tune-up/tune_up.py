#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 5: find the resonator and the qubit, calibrate pulse and readout, measure T1.

    python3 tune_up.py                         the whole chain on fridge A
    python3 tune_up.py --fridge B              on a device you know nothing about
    python3 tune_up.py --relax 30              hurry: 30 us between shots instead of 300
    python3 tune_up.py --detune 8              pretend the qubit was found 8 MHz away from where it is
    python3 tune_up.py --t1-span 40            stop the T1 sweep early

Each step prints what it found and what judge.py thinks of it. The data go to out/, as .npz files.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fridges import FRIDGES  # noqa: E402
from programs import DEFAULTS, Experiment, sweep  # noqa: E402
from simboard import judge  # noqa: E402
from simboard.qicksim import SimSoc  # noqa: E402


@dataclass
class Session:
    """One afternoon at one fridge: the board, what has been calibrated so far, and the data."""
    soc: SimSoc
    relax: float = 300.0
    cfg: dict = field(default_factory=lambda: dict(DEFAULTS))
    data: dict = field(default_factory=dict)
    said: dict = field(default_factory=dict)

    def run(self, reps: int, **change: object) -> tuple[Experiment, np.ndarray]:
        """(the compiled program, mean I + jQ per step)"""
        prog = Experiment(self.soc, reps=reps, final_delay=self.relax, cfg={**self.cfg, **change})
        return prog, prog.acquire(self.soc, progress=False)[0][0] @ [1, 1j]

    def note(self, name: str, text: str, complaints: list[str], **data: np.ndarray) -> None:
        print(f"{name:10s} {text}")
        for c in complaints:
            print(f"{'':10s} CHECK: {c}")
        self.data[name], self.said[name] = data, complaints

    # ---- the steps, in order -----------------------------------------------------------------------------------
    def resonator(self, low: float = 5890.0, high: float = 5945.0) -> None:
        """Sweep the readout tone with the qubit idle. Transmission peaks where the resonator is."""
        prog, y = self.run(200, f_res=sweep(low, high), steps=221)
        f = prog.get_pulse_param("read", "freq", as_array=True)
        size = np.abs(y)
        top = int(np.argmax(size))
        near = np.abs(f - f[top]) < 1.2
        a, b, _ = np.polyfit(f[near] - f[top], 1 / size[near] ** 2, 2)        # 1/|S|^2 of a resonance is a parabola
        peak = float(f[top] - b / 2 / a)
        says = [] if size[top] > 5 * np.median(size) else ["no clear peak: wrong range, or no signal"]
        self.cfg["f_res"] = peak
        self.note("resonator", f"peak at {peak:.2f} MHz", says, f=f, y=y)

    def qubit(self, low: float = 4150.0, high: float = 4450.0) -> None:
        """A long weak pulse at each frequency. Where it hits the qubit, the readout moves."""
        for width, steps, gain, square in ((high - low, 601, 0.02, 2.0), (6.0, 121, 0.002, 10.0)):
            mid = (low + high) / 2 if steps == 601 else self.cfg["f_qubit"]
            prog, y = self.run(200, f_qubit=sweep(mid - width / 2, mid + width / 2), steps=steps, shape="square",
                               square=square, g_qubit=gain)
            f = prog.get_pulse_param("drive", "freq", as_array=True)
            move = np.abs(y - judge.centre(y))
            line = move > move.max() / 2
            self.cfg["f_qubit"] = float(np.sum(f[line] * move[line]) / np.sum(move[line]))
        says = [] if move.max() > 6 * np.median(move) else ["no clear line: wrong range, or too little drive"]
        self.note("qubit", f"line at {self.cfg['f_qubit']:.2f} MHz", says, f=f, y=y)

    def tone(self) -> None:
        """Where is the distance between the two states largest? Sweep the readout tone with and without the pi pulse."""
        lines = []
        for gain in (0.0, self.cfg["pi"]):
            prog, y = self.run(400, g_qubit=gain, f_res=sweep(self.cfg["f_res"] - 3, self.cfg["f_res"] + 3), steps=61)
            lines.append(y)
        f = prog.get_pulse_param("read", "freq", as_array=True)
        apart = np.abs(lines[1] - lines[0])
        near = apart > 0.7 * apart.max()
        self.cfg["f_res"] = float(np.sum(f[near] * apart[near]) / np.sum(apart[near]))
        self.note("tone", f"states furthest apart at {self.cfg['f_res']:.2f} MHz", [], f=f, g=lines[0], e=lines[1])

    def readout(self, name: str = "readout", shots: int = 4000, t1: float = np.inf) -> judge.Readout:
        """Single shots with and without the pi pulse: angle, threshold and error rates."""
        prog, _ = self.run(shots, g_qubit=sweep(0.0, self.cfg["pi"]), steps=2)
        iq = prog.get_raw()[0][:, :, 0] @ [1, 1j] / prog.ro_chs[0]["length"]
        r = judge.calibrate_readout(iq[:, 0], iq[:, 1])
        turn = np.exp(1j * r.angle)
        self.levels = tuple(float(np.real(v * turn)) for v in iq.mean(0))
        self.cal = r
        self.note(name, f"clouds {r.snr:.1f} sigma apart, P(e|g) {100 * r.p_eg:.1f} %, P(g|e) {100 * r.p_ge:.1f} %, "
                  f"fidelity {100 * r.fidelity:.1f} %", judge.judge_readout(r, shots, self.cfg["window"], t1), g=iq[:, 0],
                  e=iq[:, 1])
        return r

    def along(self, y: np.ndarray) -> np.ndarray:
        """The readings along the line between the two states: 0 for the idle qubit, 1 after the pi pulse."""
        g, e = self.levels
        return (np.real(y * np.exp(1j * self.cal.angle)) - g) / (e - g)

    def rabi(self, name: str = "rabi") -> None:
        """Sweep the gain of the drive. Before the readout is calibrated, look along the longest direction."""
        prog, y = self.run(300, g_qubit=sweep(0.0, 1.0), steps=61)
        gain = prog.get_pulse_param("drive", "gain", as_array=True)
        if hasattr(self, "cal"):
            line, expect = self.along(y), (0.0, 1.0)
        else:
            d = y - y.mean()
            axis = np.sqrt(np.sum(d * d))                                     # the direction in which the data spread most
            line, expect = np.real(d * np.conj(axis / abs(axis))), None
        r = judge.fit_rabi(gain, line)
        self.cfg["pi"] = r.pi
        self.note(name, f"pi pulse at gain {r.pi:.4f} +- {r.pi_err:.4f}", judge.judge_rabi(gain, r, expect), x=gain, y=line)

    def t1(self, span: float = 310.0) -> judge.Decay:
        prog, y = self.run(400, g_qubit=self.cfg["pi"], wait=sweep(0.02, span), steps=32)
        told = prog.get_time_param("wait", "t", as_array=True)                # an auto delay reports pulse + wait
        wait = told - told[0] + 0.02
        line = self.along(y)
        d = judge.fit_decay(wait, line)
        self.note("t1", f"T1 = {d.t1:.1f} +- {d.t1_err:.1f} us", judge.judge_decay(wait, d, (1.0, 0.0)), x=wait, y=line)
        return d


def tune(fridge: str, relax: float = 300.0, detune: float = 0.0, span: float = 310.0, seed: int = 1) -> Session:
    s = Session(SimSoc(FRIDGES[fridge], seed=seed), relax)
    s.resonator()
    s.qubit()
    s.cfg["f_qubit"] += detune
    s.rabi()
    s.tone()
    s.readout()
    s.rabi("rabi again")
    d = s.t1(span)
    s.readout("again", t1=d.t1)
    return s


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fridge", choices=list(FRIDGES), default="A")
    ap.add_argument("--relax", type=float, default=300.0)
    ap.add_argument("--detune", type=float, default=0.0)
    ap.add_argument("--t1-span", type=float, default=310.0)
    args = ap.parse_args()
    s = tune(args.fridge, args.relax, args.detune, args.t1_span)
    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    for name, data in s.data.items():
        np.savez(out / f"{name.replace(' ', '-')}.npz", **data)


if __name__ == "__main__":
    main()
