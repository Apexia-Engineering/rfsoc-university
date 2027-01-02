#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 6: pulse, gain sweep and delay sweep through a cable, for firmware with tProc v2.

    python3 loopback_v2.py --sim                         on a laptop, with the simulated cable
    python3 loopback_v2.py --bit /home/xilinx/fw/qick_4x2.bit      on a board

Generator 0 and readout 0 are DAC_B and ADC_D on the RFSoC 4x2, 0_228 and 0_226 on the ZCU216 (standard firmware).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from qick.asm_v2 import AveragerProgramV2, QickSweep1D

import verdict

CFG = {"gen": 0, "ro": 0, "freq": 500.0, "length": 0.3, "gain": 0.3, "trig": 0.1, "window": 2.0}


class One(AveragerProgramV2):
    """One square pulse and one window. cfg["steps"] adds a sweep of the gain."""

    def _initialize(self, cfg):
        self.declare_gen(ch=cfg["gen"], nqz=1)
        self.declare_readout(ch=cfg["ro"], length=cfg["window"])
        self.add_readoutconfig(ch=cfg["ro"], name="tune", freq=cfg["freq"], gen_ch=cfg["gen"])
        self.send_readoutconfig(ch=cfg["ro"], name="tune", t=0)
        gain = cfg["gain"]
        if cfg.get("steps"):
            self.add_loop("gain", cfg["steps"])
            gain = QickSweep1D("gain", 0, cfg["gain"])
        self.add_pulse(ch=cfg["gen"], name="tone", style="const", freq=cfg["freq"], phase=0, gain=gain,
                       length=cfg["length"], ro_ch=cfg["ro"])

    def _body(self, cfg):
        self.trigger(ros=[cfg["ro"]], pins=[0], t=cfg["trig"])
        self.pulse(ch=cfg["gen"], name="tone", t=0)


class Two(One):
    """Pulse, wait, pulse: the timing of a T1 measurement. The window opens with the first pulse."""

    def _body(self, cfg):
        super()._body(cfg)
        self.delay_auto(cfg["wait"], ros=False, tag="wait")
        self.pulse(ch=cfg["gen"], name="tone", t=0)


def trace(soc, program: type, cfg: dict, rounds: int = 50) -> tuple[np.ndarray, np.ndarray, AveragerProgramV2]:
    prog = program(soc, reps=1, final_delay=5.0, cfg=cfg)
    iq = prog.acquire_decimated(soc, rounds=rounds, progress=False)[0] @ [1, 1j]
    return prog.get_time_axis(0) + cfg["trig"], iq, prog


def measure(soc, cfg: dict) -> dict[str, np.ndarray]:
    t, first, _ = trace(soc, One, cfg)
    if not verdict.clear_pulse(t, np.abs(first)):
        raise SystemExit("no clear pulse in the window: check the cable, the two channel numbers and the trigger time")
    runs = []
    for _ in range(8):
        prog = One(soc, reps=200, final_delay=5.0, cfg=cfg)
        runs.append(prog.acquire(soc, progress=False)[0][0] @ [1, 1j])
    prog = One(soc, reps=200, final_delay=5.0, cfg={**cfg, "gain": 1.0, "steps": 21})
    means = prog.acquire(soc, progress=False)[0][0] @ [1, 1j]
    gains = prog.get_pulse_param("tone", "gain", as_array=True)
    delays, seen = [], []
    for wait in np.linspace(0.1, 1.0, 7):
        tt, iq, p = trace(soc, Two, {**cfg, "wait": float(wait)})
        e = verdict.edges(tt, np.abs(iq))
        if len(e) != 4:
            raise SystemExit(f"two pulses should give 4 edges, this window shows {len(e)}: "
                             "look at the trace, and check that the second pulse still fits into the window")
        end_of_first = p.get_pulse_param("tone", "length")
        delays.append(p.get_time_param("wait", "t") - end_of_first)
        seen.append(e[2] - e[1])
    return {"t": t, "trace": first, "runs": np.array(runs), "gains": gains, "means": means, "delays": np.array(delays),
            "seen": np.array(seen), "length": np.array(cfg["length"])}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sim", action="store_true", help="use the simulated cable")
    ap.add_argument("--loss", type=float, default=6.0, help="with --sim: dB between DAC and ADC")
    ap.add_argument("--bit", default=None, help="tProc v2 firmware (.bit with its .hwh beside it)")
    ap.add_argument("--unmatched", action="store_true", help="leave out ro_ch, to see what goes wrong")
    args = ap.parse_args()
    if args.sim:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from simboard.chip import Cable
        from simboard.qicksim import SimSoc

        soc = SimSoc(Cable(loss_db=args.loss))
    else:
        from qick import QickSoc                                            # only works on a board

        soc = QickSoc(bitfile=args.bit)
        if soc["tprocs"][0]["type"] != "qick_processor":
            raise SystemExit("this firmware has tProc v1: use loopback_v1.py, or give a v2 firmware with --bit")
    if args.unmatched:
        add = One.add_pulse
        One.add_pulse = lambda self, *a, **k: add(self, *a, **{**k, "ro_ch": None})
    data = measure(soc, CFG)
    out = Path(__file__).parent / "out" / "loopback.npz"
    out.parent.mkdir(exist_ok=True)
    np.savez(out, **data)
    return verdict.report(data)


if __name__ == "__main__":
    raise SystemExit(main())
