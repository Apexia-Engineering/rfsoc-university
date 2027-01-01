# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 5: one QICK program that is every standard qubit experiment, depending on what you sweep."""
from qick.asm_v2 import AveragerProgramV2, QickSweep1D

RES, QUBIT, RO = 0, 1, 0         # generators and readout: DAC_B, DAC_A and ADC_D on the RFSoC 4x2


def sweep(first: float, last: float):
    """A value that runs from first to last over the program's loop."""
    return QickSweep1D("x", first, last)


class Experiment(AveragerProgramV2):
    """Drive the qubit, wait, read it out, rest. cfg values may be numbers or sweep(...)."""

    def _initialize(self, cfg):
        self.declare_gen(ch=RES, nqz=2)
        self.declare_gen(ch=QUBIT, nqz=1)
        self.declare_readout(ch=RO, length=cfg["window"])
        if cfg["steps"] > 1:
            self.add_loop("x", cfg["steps"])
        self.add_readoutconfig(ch=RO, name="tune", freq=cfg["f_res"], gen_ch=RES)
        self.add_pulse(ch=RES, name="read", style="const", freq=cfg["f_res"], phase=0, gain=cfg["g_res"],
                       length=cfg["window"], ro_ch=RO)
        if cfg["shape"] == "gauss":
            self.add_gauss(ch=QUBIT, name="bell", sigma=cfg["sigma"], length=4 * cfg["sigma"], even_length=True)
            self.add_pulse(ch=QUBIT, name="drive", style="arb", envelope="bell", freq=cfg["f_qubit"], phase=0,
                           gain=cfg["g_qubit"])
        else:
            self.add_pulse(ch=QUBIT, name="drive", style="const", freq=cfg["f_qubit"], phase=0, gain=cfg["g_qubit"],
                           length=cfg["square"])

    def _body(self, cfg):
        self.send_readoutconfig(ch=RO, name="tune", t=0)
        self.pulse(ch=QUBIT, name="drive", t=0)
        self.delay_auto(cfg["wait"], ros=False, tag="wait")
        self.pulse(ch=RES, name="read", t=0)
        self.trigger(ros=[RO], pins=[0], t=cfg["flight"])


DEFAULTS = {"f_res": 5905.0, "g_res": 0.1, "window": 2.5, "flight": 0.35, "f_qubit": 4210.0, "g_qubit": 0.0, "sigma": 0.02,
            "shape": "gauss", "square": 2.0, "wait": 0.01, "steps": 1}
