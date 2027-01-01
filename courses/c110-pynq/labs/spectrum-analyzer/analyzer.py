# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The spectrum analyzer overlay in Python: one object that tunes, measures and gives a plot its data.

    from analyzer import open_overlay
    ol, an = open_overlay()
    an.tune(1300)
    mhz, dbfs, words = an.frame(averages=256)

Register access comes from capstone/model/regs.py, and units from capstone/model/spectrum_model.py,
so every flow reads the core the same way. This file adds what belongs to PYNQ and the RF-ADC.
"""
from __future__ import annotations

import sys
from pathlib import Path

CAPSTONE = Path(__file__).resolve().parents[4] / "capstone"
sys.path.insert(0, str(CAPSTONE / "model"))
import regs  # noqa: E402
import spectrum_model as model  # noqa: E402

EVENT_MIXER = 1                                 # xrfdc.EVENT_MIXER
FULL_SPAN = 4915.2 / 2                          # MHz: the first Nyquist zone


class Analyzer:
    """`core` is a regs.Spectrum. `adc` is an xrfdc ADC block, or anything with MixerSettings and UpdateEvent."""

    fs = model.FS

    def __init__(self, core: regs.Spectrum, adc):
        self.core, self.adc = core, adc

    @property
    def centre(self) -> float:
        """What the mixer is set to, in MHz. Stored, not proven: see module 7."""
        return -float(self.adc.MixerSettings["Freq"])

    def tune(self, mhz: float) -> None:
        """Move the centre frequency. The next run starts after the change, so no average mixes two."""
        half = self.fs / 2
        if not half <= mhz <= FULL_SPAN - half:
            raise ValueError(f"centre {mhz} MHz: the 307.2 MHz span must stay between 0 and {FULL_SPAN} MHz, "
                             f"so use {half:.1f} to {FULL_SPAN - half:.1f}")
        self.adc.MixerSettings["Freq"] = -float(mhz)
        self.adc.UpdateEvent(EVENT_MIXER)

    def measure(self, averages: int = 256, timeout_s: float = 5.0):
        """The raw power words of one run, bin 0 first."""
        k = averages.bit_length() - 1
        if averages < 1 or 1 << k != averages or k > regs.AVG_LOG2_MAX:
            raise ValueError("averages must be a power of two, 1 to 65536")
        return self.core.measure(k, timeout_s)

    def frame(self, averages: int = 256):
        """(mhz, dbfs, words): what labs/dashboard asks of a source."""
        words = self.measure(averages)
        s = model.spectrum(words, self.fs, self.centre)
        return s.mhz, s.dbfs, words

    def health(self) -> list[str]:
        """What STATUS has to say since the last soft reset. Empty means nothing.

        Empty does not mean that the ADC is not clipping. One real tone that fills the ADC leaves I and
        Q at half scale, so the core cannot see it. The RF-ADC's own thresholds can (module 7)."""
        st, out = self.core.status(), []
        if st & regs.STATUS_GAP:
            out.append("GAP: a clock inside a run had no sample, so the spectrum is not of one signal")
        if st & regs.STATUS_OVERFLOW:
            out.append("OVERFLOW: I or Q reached full scale at the core. Lower the input or raise the DSA")
        return out


def open_overlay(bitfile: str = "spectrum.bit", nco_mhz: float = model.NCO):
    """On the board: load the overlay, start the clocks, set the mixer. Returns (overlay, Analyzer)."""
    import xrfdc
    from pynq.overlays.base import BaseOverlay

    ol = BaseOverlay(bitfile)                   # the base overlay with receiver channel 3 (ADC_A) changed
    ol.init_rf_clks()                           # the core runs on a converter clock: this comes first
    path = ol.radio.receiver.capture            # the first touch of `radio` restarts and sets up the tiles
    adc = ol.radio.rfdc.adc_tiles[2].blocks[1]  # ADC_A
    adc.NyquistZone = 1
    adc.MixerSettings = {
        "CoarseMixFreq": xrfdc.COARSE_MIX_BYPASS,
        "EventSource": xrfdc.EVNT_SRC_TILE,
        "FineMixerScale": xrfdc.MIXER_SCALE_1P0,
        "Freq": -nco_mhz,
        "MixerMode": xrfdc.MIXER_MODE_R2C,
        "MixerType": xrfdc.MIXER_TYPE_FINE,
        "PhaseOffset": 0.0,
    }
    adc.UpdateEvent(xrfdc.EVENT_MIXER)
    an = Analyzer(regs.Spectrum(path.spectrum_core.mmio), adc)      # checks the ID
    an.core.reset()                             # clears what the sticky bits saw while the tile started
    return ol, an
