#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 6: the same four measurements for the firmware inside the qick package, which has tProc v1.

    python3 loopback_v1.py                       RFSoC 4x2: DAC_B to ADC_D
    python3 loopback_v1.py --gen 6               ZCU216: DAC 2_231 to ADC 0_226
    python3 loopback_v1.py --asm                         on a laptop: only compile, and print the program

In this API every time is a whole number of clock cycles, and each unit has its own clock: that is what the
us2cycles() calls are for. Gain is a whole number too, up to 32766.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from qick import AveragerProgram, QickConfig

import verdict

CFG = {"gen": 0, "ro": 0, "freq": 500.0, "length": 0.3, "gain": 10000, "trig": 0.1, "window": 2.0, "wait": None,
       "reps": 1, "rounds": 50}
BOARD = Path(__file__).resolve().parents[1] / "simboard" / "boards" / "rfsoc4x2_tprocv1.json"


class Loop(AveragerProgram):
    """One square pulse, or two with cfg["wait"] us between them, and one window."""

    def initialize(self):
        c = self.cfg
        self.declare_gen(ch=c["gen"], nqz=1)
        self.declare_readout(ch=c["ro"], length=self.us2cycles(c["window"], ro_ch=c["ro"]), freq=c["freq"],
                             gen_ch=c["gen"])
        self.set_pulse_registers(ch=c["gen"], style="const", phase=0, gain=c["gain"],
                                 freq=self.freq2reg(c["freq"], gen_ch=c["gen"], ro_ch=c["ro"]),
                                 length=self.us2cycles(c["length"], gen_ch=c["gen"]))
        self.synci(200)                                                     # cycles: lets the tProcessor get ahead

    def body(self):
        c = self.cfg
        self.trigger(adcs=[c["ro"]], pins=[0], adc_trig_offset=self.us2cycles(c["trig"]))   # tProcessor cycles
        self.pulse(ch=c["gen"], t=0)
        if c["wait"] is not None:
            self.pulse(ch=c["gen"], t=self.us2cycles(c["length"] + c["wait"]))
        self.wait_all()
        self.sync_all(self.us2cycles(5))


def program(soccfg: QickConfig, **change: object) -> Loop:
    return Loop(soccfg, {**CFG, **change})


def measure(soc: QickConfig, **fixed: object) -> dict[str, np.ndarray]:
    def trace(**change: object) -> tuple[np.ndarray, np.ndarray]:
        iq = program(soc, **fixed, **change).acquire_decimated(soc, progress=False)[0] @ [1, 1j]
        return soc.cycles2us(np.arange(len(iq)), ro_ch=CFG["ro"]) + CFG["trig"], iq

    def point(**change: object) -> complex:
        avg_i, avg_q = program(soc, **fixed, reps=200, rounds=1, **change).acquire(soc, progress=False)
        return avg_i[0][0] + 1j * avg_q[0][0]

    t, first = trace()
    if not verdict.clear_pulse(t, np.abs(first)):
        raise SystemExit("no clear pulse in the window: check the cable, the two channel numbers and the trigger time")
    runs = [point() for _ in range(8)]
    gains = np.linspace(0, 32000, 21).astype(int)
    means = [point(gain=int(g)) for g in gains]                             # one run per point: no sweep on the board
    waits, seen = np.linspace(0.1, 1.0, 7), []
    for wait in waits:
        tt, iq = trace(wait=float(wait))
        e = verdict.edges(tt, np.abs(iq))
        if len(e) != 4:
            raise SystemExit(f"two pulses should give 4 edges, this window shows {len(e)}: look at the trace")
        seen.append(e[2] - e[1])
    return {"t": t, "trace": first, "runs": np.array(runs), "gains": gains / 32766, "means": np.array(means),
            "delays": waits, "seen": np.array(seen), "length": np.array(CFG["length"])}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gen", type=int, default=0)
    ap.add_argument("--ro", type=int, default=0)
    ap.add_argument("--asm", action="store_true", help="compile for the 4x2 and print, without a board")
    args = ap.parse_args()
    if args.asm:
        print(program(QickConfig(str(BOARD)), wait=0.5))
        return 0
    from qick import QickSoc                                                # only works on a board

    soc = QickSoc()
    if soc["tprocs"][0]["type"] != "axis_tproc64x32_x8":
        raise SystemExit("this firmware has tProc v2: use loopback_v2.py")
    data = measure(soc, gen=args.gen, ro=args.ro)
    out = Path(__file__).parent / "out" / "loopback.npz"
    out.parent.mkdir(exist_ok=True)
    np.savez(out, **data)
    return verdict.report(data)


if __name__ == "__main__":
    raise SystemExit(main())
