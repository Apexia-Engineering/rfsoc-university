#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild every figure in 250: python3 figures/make_figures.py

Each function returns the JSON one <Plot> draws. Everything is computed with the labs' own models and the
data sheet numbers they hold, or is synthetic S-parameter data made by the labs. Nothing here was measured.
Needs NumPy and SciPy.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path.insert(0, str(LABS))
import touchstone  # noqa: E402


def load(name, path):
    """Import one file by path. Several labs use the name parts.py, so each lab's folder is used and dropped."""
    folder = str((LABS / path).parent.parent if "solution" in path else (LABS / path).parent)
    sys.path.insert(0, folder)
    sys.modules.pop("parts", None)
    spec = importlib.util.spec_from_file_location(name, LABS / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.path.remove(folder)
    return mod


chain = load("chain", "front-end/solution/chain.py")
balun = load("balun", "balun/solution/balun.py")
clock = load("clock", "clock-chain/solution/clock.py")
power = load("power", "power/solution/power.py")
lines = load("lines", "pcb-lines/lines.py")
thermal = load("thermal", "thermal/solution/thermal.py")
deembed = load("deembed", "fixture/solution/deembed.py")
shielding = load("shielding", "shielding/shielding.py")

db = lambda x: 20 * np.log10(np.abs(x) + 1e-12)
r = lambda x, nd=2: [round(float(v), nd) for v in np.asarray(x)]


def bandpass():
    n = touchstone.read(LABS / "s-params/data/bandpass.s2p")
    f = r(n.f / 1e6, 1)
    return {"settings": "SYNTHETIC S2P · 1000 TO 6000 MHz · 201 POINTS",
            "x": {"label": "Frequency (MHz)", "min": 1000, "max": 6000}, "y": {"label": "dB", "min": -70, "max": 5},
            "series": [{"name": "S21, through", "x": f, "y": r(np.maximum(db(n.s[:, 1, 0]), -75))}, {"name": "S11, reflected", "x": f, "y": r(db(n.s[:, 0, 0]))}],
            "bands": [{"x0": 3300, "x1": 4200, "label": "passband"}]}


def overload():
    p = np.arange(-20, 35.01, 0.5)
    lim, lna = chain.parts.LIMITER, chain.parts.LNA
    return {"settings": "SKY16603-632LF CURVE READ FROM ITS DATA SHEET · HMC8411 MODEL FROM P1dB AND PSAT",
            "x": {"label": "Level at the antenna connector (dBm)", "min": -20, "max": 35}, "y": {"label": "Level at the output (dBm)", "min": -25, "max": 35},
            "series": [{"name": "after the limiter", "x": r(p), "y": r([lim.out(x) for x in p])}, {"name": "after limiter and LNA", "x": r(p), "y": r([lna.out(lim.out(x)) for x in p])}],
            "lines": [{"y": 20, "label": "LNA input maximum, +20 dBm"}, {"y": 14.6, "label": "RF-ADC maximum, +14.6 dBm"}],
            "marks": [{"x": 30, "y": round(lim.out(30), 1), "label": "+16.9 dBm at +30"}]}


def hd2_balance():
    ph = np.linspace(0, 15, 151)
    out = []
    for a in (0.0, 0.5, 1.0, 2.0):
        y = [20 * np.log10(abs(1 - balun.leg_ratio(a, x)) + 1e-9) for x in ph]
        out.append({"name": f"{a:g} dB amplitude error", "x": r(ph), "y": r(np.maximum(y, -60), 1)})
    return {"settings": "COMPUTED · 0 dB IS THE SECOND HARMONIC OF ONE SIDE ALONE",
            "x": {"label": "Phase error (degrees)", "min": 0, "max": 15}, "y": {"label": "Second harmonic left (dB)", "min": -50, "max": 0},
            "series": out, "marks": [{"x": 1.5, "y": -23.7, "label": "AMD's balun limits"}, {"x": 12, "y": -11.9, "label": "MABA-011118 typical, 2 to 4 GHz"}]}


def skew_cmrr():
    f = np.geomspace(0.5, 10, 101)
    return {"settings": "COMPUTED · AMPLITUDES EQUAL, ONLY SKEW",
            "x": {"label": "Frequency (GHz)", "min": 0.5, "max": 10, "log": True, "ticks": [0.5, 1, 2, 5, 10]}, "y": {"label": "Common-mode rejection (dB)", "min": 15, "max": 60},
            "series": [{"name": f"{ps:g} ps", "x": r(f, 3), "y": r([balun.cmrr_db(0, 360 * x * 1e9 * ps * 1e-12) for x in f], 1)} for ps in (0.5, 2, 5)],
            "lines": [{"y": 30, "label": "AMD asks 30 dB of a balun"}]}


def clock_budget():
    o = np.geomspace(1e3, 2e7, 121)
    rows = [clock.budget(x) for x in o]
    s = [{"name": k, "x": r(o, 0), "y": r(np.maximum([q[k] for q in rows], -180), 1), "dash": True} for k in rows[0]]
    s.append({"name": "total", "x": r(o, 0), "y": r([clock.power_sum(*q.values()) for q in rows], 1)})
    return {"settings": "MODEL · LMX2594 AT 491.52 MHz · PFD 24.576 MHz · LOOP 32.7 kHz · DATA SHEET TYPICALS",
            "x": {"label": "Offset from the carrier (Hz)", "log": True, "min": 1e3, "max": 2e7}, "y": {"label": "Phase noise (dBc/Hz)", "min": -175, "max": -105}, "series": s}


def decoupling():
    f = np.geomspace(1e5, 1e9, 401)
    return {"settings": "COMPUTED · REGULATOR 1 mOhm, 20 nH · INDUCTANCES INCLUDE MOUNTING",
            "x": {"label": "Frequency (Hz)", "log": True, "min": 1e5, "max": 1e9}, "y": {"label": "Impedance (ohm)", "log": True, "min": 1e-4, "max": 1},
            "series": [{"name": "ten 10 µF", "x": r(f, 0), "y": [float(f"{abs(power.network(x, False)):.4g}") for x in f]},
                       {"name": "and ten 10 nF", "x": r(f, 0), "y": [float(f"{abs(power.network(x, True)):.4g}") for x in f]}],
            "lines": [{"y": 0.025, "label": "target in the example, 25 milliohms"}]}


def coupling():
    s = np.linspace(1, 20, 77)
    w = lines.width_for(50, lambda w: lines.stripline(w, 2.0, 3.1))
    strip = [lines.coupling_db(*lines.coupled_stripline(w, x, 2.0, 3.1)) for x in s]
    fr4 = [(2, -24), (4, -32), (6, -37), (8, -40), (10, -43), (20, -54)]         # lines.py --isolation
    return {"settings": "COMPUTED · LONG PARALLEL 50 OHM TRACES · NEAR END, WORST FREQUENCY",
            "x": {"label": "Gap between traces, in dielectric heights", "min": 0, "max": 20}, "y": {"label": "Coupling (dB)", "min": -100, "max": 0},
            "series": [{"name": "AMD's rule", "x": r(s), "y": r([lines.amd_rule_db(x, 1) for x in s], 1)},
                       {"name": "microstrip on FR-4, field solver", "x": [a for a, _ in fr4], "y": [b for _, b in fr4], "style": "points"},
                       {"name": "ideal stripline", "x": r(s), "y": [round(v, 1) if v > -102 else None for v in strip]}],
            "lines": [{"y": -70, "label": "AMD's target for converter pairs"}]}


def isolation_sweep():
    f = np.linspace(0.05, 6, 239)
    k, ee = -37.6, lines.microstrip(1.8, 1.0, 4.4)[1]                             # k from lines.py --board
    return {"settings": "COMPUTED · TWO 50 OHM TRACES ON 1.5 mm FR-4 · 10 mm APART · 70 mm LONG",
            "x": {"label": "Frequency (GHz)", "min": 0, "max": 6}, "y": {"label": "Near-end crosstalk (dB)", "min": -80, "max": -30},
            "series": [{"name": "trace to trace", "x": r(f, 3), "y": r(np.maximum([lines.near_end_db(k, 0.070, x * 1e9, ee) for x in f], -80), 1)}]}


def die_flow():
    q = np.linspace(8, 40, 65)
    def t(room, k):
        return [None if (v := thermal.estimates(room, x)[k][1]) is None or v > 125 else round(v, 1) for x in q]
    return {"settings": "MODEL · CHIP 43 W AT 25 C, BOARD 40 W · NUMBERS FROM THE LAB",
            "x": {"label": "Airflow through the box (CFM)", "min": 8, "max": 40}, "y": {"label": "Die temperature (°C)", "min": 40, "max": 125},
            "series": [{"name": "room 25 °C", "x": r(q), "y": t(25, -1)}, {"name": "room 45 °C", "x": r(q), "y": t(45, -1)}, {"name": "25 °C, first estimate", "x": r(q), "y": t(25, 0), "dash": True}],
            "lines": [{"y": 97, "label": "97 °C, the most the sensor may read"}]}


def fan():
    q = np.linspace(0, 40, 81)
    a, b = thermal.fan_point(60, 40, 0.06), thermal.fan_point(60, 40, 0.24)
    return {"settings": "EXAMPLE FAN: 60 Pa AT NO FLOW, 40 CFM IN FREE AIR",
            "x": {"label": "Airflow (CFM)", "min": 0, "max": 40}, "y": {"label": "Pressure (Pa)", "min": 0, "max": 70},
            "series": [{"name": "fan", "x": r(q), "y": r(60 * (1 - q / 40))}, {"name": "open box", "x": r(q), "y": [round(v, 2) if (v := 0.06 * x * x) < 70 else None for x in q]},
                       {"name": "blocked filter", "x": r(q), "y": [round(v, 2) if (v := 0.24 * x * x) < 70 else None for x in q]}],
            "marks": [{"x": round(a, 1), "y": round(60 * (1 - a / 40), 1), "label": f"{a:.0f} CFM"}, {"x": round(b, 1), "y": round(60 * (1 - b / 40), 1), "label": f"{b:.0f} CFM"}]}


def box():
    f = np.arange(50e6, 1000e6, 4e6)
    a = (0.300, 0.120, 0.300, 0.100, 0.005)
    return {"settings": "MODEL OF ROBINSON ET AL. · BOX 300 x 120 x 300 mm · SLOT 100 x 5 mm",
            "x": {"label": "Frequency (MHz)", "min": 0, "max": 1000}, "y": {"label": "Shielding in the middle of the box (dB)", "min": -40, "max": 65},
            "series": [{"name": "empty box", "x": r(f / 1e6, 0), "y": r(shielding.box_shielding(f, *a), 1)}, {"name": "with lossy contents", "x": r(f / 1e6, 0), "y": r(shielding.box_shielding(f, *a, loss=0.05), 1)},
                       {"name": "slot rule", "x": r(f / 1e6, 0), "y": r([shielding.slot_rule_db(0.1, x) for x in f], 1), "dash": True}],
            "lines": [{"y": 0, "label": "no shielding at all"}]}


def deembedded():
    board = touchstone.read(LABS / "fixture/data/board.s2p")
    out = [{"name": "board, as measured", "x": r(board.f / 1e6, 0), "y": r(db(board.s[:, 1, 0]), 2)}]
    for name, label in (("thru", "right coupon removed"), ("thru-old", "wrong coupon removed")):
        t = touchstone.read(LABS / f"fixture/data/{name}.s2p")
        h = deembed.split_thru(t.f, t.s)
        out.append({"name": label, "x": r(board.f / 1e6, 0), "y": r(db(deembed.deembed(board.s, h, h)[:, 1, 0]), 2)})
    return {"settings": "SYNTHETIC S2P · A BAND-PASS FILTER ON A TEST BOARD",
            "x": {"label": "Frequency (MHz)", "min": 3200, "max": 4300}, "y": {"label": "S21 (dB)", "min": -3, "max": 1}, "series": out, "lines": [{"y": 0, "label": "0 dB: nothing passive goes above"}]}


FIGURES = {"bandpass": bandpass, "overload": overload, "hd2-balance": hd2_balance, "skew-cmrr": skew_cmrr, "clock-budget": clock_budget, "decoupling": decoupling,
           "coupling": coupling, "isolation-sweep": isolation_sweep, "die-flow": die_flow, "fan": fan, "box": box, "deembedded": deembedded}

if __name__ == "__main__":
    for name in sys.argv[1:] or FIGURES:
        (HERE / f"{name}.json").write_text(json.dumps(FIGURES[name](), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{name}.json")
