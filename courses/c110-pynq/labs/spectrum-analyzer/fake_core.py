# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""spectrum_core's register map with the golden model behind it, and a mixer to go with it.

Reads and writes follow capstone/README.md: start is ignored while busy, the power window reads zero
until done, the sticky bits clear on a soft reset only. The samples are simulated. The fake mixer
keeps the rule that matters: a new frequency runs only after its event.
"""
from __future__ import annotations

import analyzer  # noqa: F401  puts capstone/model on the path
import numpy as np
import regs
import spectrum_model as model

FAULTS = {
    "no-clock": "the converter clock is not running",
    "no-samples": "the clock runs, but the ADC tile delivers nothing",
    "gaps": "a clock without a sample now and then",
    "stuck": "start is never seen, so the old result stays",
    "iq-swapped": "I and Q exchanged in front of the core",
    "no-event": "the mixer stores a frequency but its event never fires",
}


class FakeMixer:
    """One ADC block: MixerSettings and UpdateEvent."""

    def __init__(self, fault=None):
        self.MixerSettings, self.running, self.fault = {"Freq": -model.NCO}, -model.NCO, fault

    def UpdateEvent(self, event):  # noqa: N802
        if event == analyzer.EVENT_MIXER and self.fault != "no-event":
            self.running = self.MixerSettings["Freq"]


class FakeCore:
    """`tones` is a list of (MHz, amplitude), and you may change it between runs."""

    def __init__(self, mixer: FakeMixer, tones=(), fault=None, noise_dbfs=-69.0, busy_reads=2):
        if fault is not None and fault not in FAULTS:
            raise ValueError(f"unknown fault {fault}: {', '.join(FAULTS)}")
        self.mixer, self.tones, self.fault, self.noise = mixer, list(tones), fault, noise_dbfs
        self.busy_reads, self.runs = busy_reads, 0
        self.avg = self.sticky = self.frames = self.peak = self._left = 0
        self.done, self.words = False, None

    # ------------------------------------------------------------------ the bus
    def write(self, offset: int, value: int) -> None:
        if offset == regs.AVG_LOG2:
            self.avg = min(value, regs.AVG_LOG2_MAX)
        elif offset == regs.CTRL and value & regs.CTRL_RESET:
            self.sticky = self.frames = self.peak = self._left = 0
            self.done, self.words = False, None
        elif offset == regs.CTRL and value & regs.CTRL_START and not self._left:
            if self.fault != "stuck":
                self._run()

    def read(self, offset: int) -> int:
        if self.fault == "no-clock":
            raise TimeoutError("a real bus would hang here: the slave has no clock to answer with")
        if offset == regs.STATUS:
            if self._left and self.fault != "no-samples":
                self._left -= 1
                self.done = not self._left
            return (bool(self._left) * regs.STATUS_BUSY) | (self.done * regs.STATUS_DONE) | self.sticky
        if offset >= regs.POWER:
            if not self.done or self.words is None:
                return 0
            return int(self.words[(offset - regs.POWER) // 4])
        return {regs.ID: regs.ID_VALUE, regs.AVG_LOG2: self.avg, regs.PEAK_BIN: self.peak,
                regs.FRAMES: 0 if self.fault == "no-samples" else self.frames}.get(offset, 0)

    # ------------------------------------------------------------------- one run
    def _run(self) -> None:
        self.done, self._left, self.runs = False, self.busy_reads, self.runs + 1
        if self.fault == "no-samples":
            return
        nco = -self.mixer.running
        # The decimation filter's passband, as a wall. A real one has a slope.
        tones = [(f, a) for f, a in self.tones if abs(f - nco) <= model.FS / 2]
        i, q = model.simulate(tones, model.NFFT << self.avg, noise_dbfs=self.noise, nco=nco, seed=self.runs)
        if self.fault == "iq-swapped":
            i, q = q, i
        power = model.measure(i, q, self.avg)
        self.words, self.peak, self.frames = regs.power_to_words(power), model.peak_bin(power), 1 << self.avg
        if max(np.abs(i).max(), np.abs(q).max()) >= 0x7FFD:
            self.sticky |= regs.STATUS_OVERFLOW
        if self.fault == "gaps":
            self.sticky |= regs.STATUS_GAP


def fake_analyzer(tones=(), fault=None, **kw) -> tuple[FakeCore, analyzer.Analyzer]:
    mixer = FakeMixer(fault)
    core = FakeCore(mixer, tones, fault, **kw)
    return core, analyzer.Analyzer(regs.Spectrum(core), mixer)
