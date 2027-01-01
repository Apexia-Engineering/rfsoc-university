#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 5: twelve records from a simulated lab, good and bad ones mixed.

    python3 judge_it.py show          print all records
    python3 judge_it.py show 4        print one
    python3 judge_it.py score         compare my_calls.txt with the truth, and explain

Every record is computed when you ask for it. All of them come from a qubit with T1 near 62 us, unless the text says so.
"""
from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simboard import experiments as ex  # noqa: E402
from simboard import judge  # noqa: E402
from simboard.chip import Bench, Qubit  # noqa: E402

Q = Qubit()
PI = ex.pi_gain(Q)


@dataclass(frozen=True)
class Record:
    title: str
    text: str                        # what the person at the bench tells you
    make: Callable[[], dict]         # x and y, or g and e
    good: bool
    why: str


def levels(q: Qubit = Q, seed: int = 90) -> tuple[complex, complex]:
    b = Bench(q, seed=seed)
    return tuple(ex.singles(b, ex.shot(q, g), 4000).mean() for g in (0.0, ex.pi_gain(q)))


def scale(y: np.ndarray, q: Qubit = Q) -> np.ndarray:
    """0 for the idle qubit, 1 after a pi pulse, by projection on the line between the two."""
    g, e = levels(q)
    return np.real((y - g) * np.conj(e - g)) / abs(e - g) ** 2


def t1(seed: int, span: float = 310.0, n: int = 32, stretch: float = 1.0, relax: float = 300.0, q: Qubit = Q) -> dict:
    wait = np.linspace(0.02, span, n)
    y = ex.points(Bench(q, seed=seed), [ex.shot(q, ex.pi_gain(q), w, relax) for w in wait], 400)
    return {"x": wait * stretch, "y": scale(y, replace(q, t1=Q.t1))}


def rabi(seed: int, n: int = 41, df: float = 0.0, leak: float = 0.0, top: float = np.inf) -> dict:
    gain = np.linspace(0, 1, n)
    y = ex.points(Bench(Q, seed=seed), [ex.shot(Q, min(g, top), df=df) for g in gain], 400)
    return {"x": gain, "y": scale(y) * (1 + leak)}


def clouds(seed: int, n: int = 4000, q: Qubit = Q, read: float = ex.READ) -> dict:
    b, rest = Bench(q, seed=seed), 5 * q.t1
    return {k: ex.singles(b, ex.shot(q, g, read=read, relax=rest), n) for k, g in (("g", 0.0), ("e", ex.pi_gain(q)))}


def two_rates(seed: int) -> dict:
    a, b = t1(seed, n=41), t1(seed + 1, n=41, q=replace(Q, t1=6.0))
    return {"x": a["x"], "y": (a["y"] + b["y"]) / 2}


QUIET = replace(Q, noise=Q.noise / 2.2, t1=1e6, p_th=0.0)
RECORDS = [
    Record("T1", "Delay sweep to 310 us, 400 shots per point.", lambda: t1(1), True,
           "Starts at 1, ends at 0, five T1 long, fit 62 us within its error."),
    Record("Rabi", "Gain sweep, sigma 20 ns.", lambda: rabi(2, leak=0.35), False,
           "The curve swings 1.35 times as far as the two states allow. No qubit does that. Here the scale was wrong."),
    Record("T1", "A new chip. The fit says it is the best one we have ever had.", lambda: t1(6, span=40.0, n=21, relax=1500.0, q=replace(Q, t1=210.0)), False,
           "40 us of a decay this slow is a straight line. The fit returns 357 us with an error bar five times as large."),
    Record("Readout", "4000 shots of each state, 2.5 us window, T1 is 62 us.", lambda: clouds(4), True,
           "Errors of 4 to 7 %, and decay, idle population and overlap add up to just that."),
    Record("Readout", "4000 shots of each state, 2.5 us window, T1 is 62 us. New record!",
           lambda: clouds(5, q=QUIET), False,
           "With T1 = 62 us, one excited qubit in 50 decays in the first half of the window. Almost none did."),
    Record("Rabi", "Gain sweep with few points, in a hurry.", lambda: rabi(6, n=17), True,
           "17 points for 2.4 half turns is thin but enough, and start, swing and pi gain all fit."),
    Record("T1", "Same qubit as record 1, one day later, new script.", lambda: t1(7, stretch=614.4 / 409.6), False,
           "About 92 us instead of 62: a ratio of 1.5, which is 614.4 / 409.6 MHz. The delays were converted with the wrong clock."),
    Record("Rabi", "Gain sweep. The qubit had been found with a fast coarse scan.", lambda: rabi(8, df=9.0), False,
           "The swing is well short of 1 and grows with the gain: the drive is not on the qubit's frequency."),
    Record("T1", "Repeated every 40 us to save time.", lambda: t1(9, relax=40.0, span=250.0), False,
           "It ends near 0 but starts well below 1: shots that follow each other too fast find the qubit still excited."),
    Record("Readout", "4000 shots of each state, short window of 1.2 us, T1 is 62 us.", lambda: clouds(10, read=1.2), True,
           "Poor, but honestly so: clouds this close overlap by just this much. Being bad is not being wrong."),
    Record("Rabi", "Gain sweep, sigma 20 ns, new amplifier in the drive line.", lambda: rabi(11, top=0.55), False,
           "Above a gain of 0.55 nothing changes any more: the amplifier is at its limit and the pulse is clipped."),
    Record("T1", "Delay sweep to 310 us, 400 shots per point.", lambda: two_rates(12), False,
           "A fast drop and then a slow tail: two rates. One exponential misses both."),
]


def draw(x: np.ndarray, y: np.ndarray, label: str, rows: int = 15, cols: int = 64) -> str:
    low, high = min(y.min(), 0.0), max(y.max(), 1.0)
    grid = [[" "] * cols for _ in range(rows)]
    for a, b in zip(x, y, strict=True):
        c = int((a - x[0]) / (x[-1] - x[0]) * (cols - 1))
        grid[rows - 1 - int((b - low) / (high - low) * (rows - 1))][c] = "o"
    lines = [f"{high - i * (high - low) / (rows - 1):6.2f} |" + "".join(r) for i, r in enumerate(grid)]
    return "\n".join([*lines, "       +" + "-" * cols, f"        {x[0]:<10.3g}{label:^{cols - 20}}{x[-1]:>10.3g}"])


def facts(r: Record) -> tuple[str, list[str]]:
    """(the numbers a fit gives, what judge.py objects to)"""
    d = r.make()
    if r.title == "Readout":
        c = judge.calibrate_readout(d["g"], d["e"])
        window = 1.2 if "1.2 us" in r.text else 2.5
        return (f"clouds {c.snr:.1f} sigma apart   P(e|g) {100 * c.p_eg:.2f} %   P(g|e) {100 * c.p_ge:.2f} %",
                judge.judge_readout(c, len(d["g"]), window, Q.t1, Q.p_th))
    if r.title == "Rabi":
        f = judge.fit_rabi(d["x"], d["y"])
        return f"pi pulse at gain {f.pi:.3f} +- {f.pi_err:.3f}", judge.judge_rabi(d["x"], f, (0.0, 1.0))
    f = judge.fit_decay(d["x"], d["y"])
    return f"T1 = {f.t1:.3g} +- {f.t1_err:.2g} us", judge.judge_decay(d["x"], f, (1.0, 0.0))


def histogram(d: dict) -> str:
    c = judge.calibrate_readout(d["g"], d["e"])
    a, b = (np.real(d[k] * np.exp(1j * c.angle)) for k in "ge")
    bins = np.linspace(min(a.min(), b.min()), max(a.max(), b.max()), 25)
    na, nb = np.histogram(a, bins)[0], np.histogram(b, bins)[0]
    top = max(na.max(), nb.max())
    return "\n".join(["   I        prepared ground            prepared excited"] + [
        f"{m:6.1f}  {i:5d} {'#' * int(20 * i / top):20s} {j:5d} {'#' * int(20 * j / top)}"
        for m, i, j in zip((bins[1:] + bins[:-1]) / 2, na, nb, strict=True)])


def show(number: int) -> None:
    r = RECORDS[number - 1]
    d = r.make()
    print(f"\n=== record {number}: {r.title}. {r.text}\n    {facts(r)[0]}\n")
    print(histogram(d) if "g" in d else draw(d["x"], d["y"], "delay (us)" if r.title == "T1" else "gain"))


def score(path: Path) -> int:
    calls = {int(w[0]): w[1] for w in (line.split() for line in path.read_text().splitlines() if line[:1] != "#") if len(w) > 1}
    right = 0
    for i, r in enumerate(RECORDS, 1):
        truth = "believe" if r.good else "doubt"
        mine = calls.get(i, "no call")
        right += mine == truth
        print(f"{i:3d} {mine:8s} {'right' if mine == truth else 'WRONG'}  ({truth}) {r.why}")
    print(f"\n{right} of {len(RECORDS)}")
    return right


def main() -> None:
    if sys.argv[1:2] == ["score"]:
        score(Path(__file__).parent / "my_calls.txt")
    else:
        for i in [int(a) for a in sys.argv[2:]] or range(1, len(RECORDS) + 1):
            show(i)


if __name__ == "__main__":
    main()
