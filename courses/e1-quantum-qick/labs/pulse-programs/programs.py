# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 4: three QICK programs for tProc v2. They run unchanged on a board and on the simulated cable."""
from qick.asm_v2 import AveragerProgramV2, QickSweep1D  # noqa: F401

GEN, RO = 0, 0          # on the RFSoC 4x2: DAC_B and ADC_D


class Loopback(AveragerProgramV2):
    """One pulse, and a window that records it. Complete: read it, then write the two below it."""

    def _initialize(self, cfg):
        self.declare_gen(ch=GEN, nqz=1)
        self.declare_readout(ch=RO, length=cfg["window"])
        self.add_readoutconfig(ch=RO, name="tune", freq=cfg["freq"], gen_ch=GEN)
        self.send_readoutconfig(ch=RO, name="tune", t=0)
        self.add_pulse(ch=GEN, name="tone", style="const", freq=cfg["freq"], phase=0, gain=cfg["gain"],
                       length=cfg["length"], ro_ch=RO)

    def _body(self, cfg):
        self.trigger(ros=[RO], pins=[0], t=cfg["trig"])
        self.pulse(ch=GEN, name="tone", t=0)


class Pair(AveragerProgramV2):
    """Two copies of the same pulse. The second starts cfg["gap"] us after the END of the first."""

    def _initialize(self, cfg):
        self.declare_gen(ch=GEN, nqz=1)
        self.declare_readout(ch=RO, length=cfg["window"])
        self.add_readoutconfig(ch=RO, name="tune", freq=cfg["freq"], gen_ch=GEN)
        self.send_readoutconfig(ch=RO, name="tune", t=0)
        self.add_pulse(ch=GEN, name="tone", style="const", freq=cfg["freq"], phase=0, gain=cfg["gain"],
                       length=cfg["length"], ro_ch=RO)

    def _body(self, cfg):
        self.trigger(ros=[RO], pins=[0], t=cfg["trig"])
        self.pulse(ch=GEN, name="tone", t=0)
        # your part: the second pulse. Whatever cfg["length"] is, the gap must stay cfg["gap"]


class GainSweep(AveragerProgramV2):
    """A Gaussian pulse whose gain runs from 0 to cfg["top"] in cfg["steps"] points, in one run of the board."""

    def _initialize(self, cfg):
        self.declare_gen(ch=GEN, nqz=1)
        self.declare_readout(ch=RO, length=cfg["window"])
        self.add_readoutconfig(ch=RO, name="tune", freq=cfg["freq"], gen_ch=GEN)
        self.send_readoutconfig(ch=RO, name="tune", t=0)
        self.add_gauss(ch=GEN, name="bell", sigma=cfg["sigma"], length=4 * cfg["sigma"], even_length=True)
        # your part: a loop called "gain", and a pulse called "shaped" that uses the envelope "bell" and the loop.
        # QickSweep1D(loop, first, last) goes where a number would go.
        self.add_pulse(ch=GEN, name="shaped", style="arb", envelope="bell", freq=cfg["freq"], phase=0,
                       gain=cfg["top"], ro_ch=RO)

    def _body(self, cfg):
        self.trigger(ros=[RO], pins=[0], t=cfg["trig"])
        self.pulse(ch=GEN, name="shaped", t=0)
