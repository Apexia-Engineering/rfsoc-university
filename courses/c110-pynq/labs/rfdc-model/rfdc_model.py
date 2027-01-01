#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A model of the RF data converter as xrfdc shows it, for practising without a board.

    python3 rfdc_model.py           the stored-but-not-applied mixer setting, step by step

It has the same object tree and the same property names as xrfdc (rfdc.adc_tiles[2].blocks[1].
MixerSettings ...) and it follows what AMD's C driver does with them:
  - a mixer setting is stored at once and used only after its event;
  - an RF-ADC in a dual tile refuses the immediate and slice event sources;
  - reading a setting back returns what is stored, not what is running;
  - StartUp keeps the stored settings, Reset goes back to the ones the bitstream was built with;
  - PLLLockStatus says 2 for a locked PLL and also for a tile that does not use its PLL.
Signals are ideal: no noise figure, no spurs. It models bookkeeping, not analog performance.

The examples use ADC_A of the RFSoC 4x2: ADC tile 226 (adc_tiles[2]), block 1, receiver channel 3.
Frequencies in MHz, sample rates in GSPS where xrfdc uses GSPS. Needs NumPy.
"""
from __future__ import annotations

import copy

import numpy as np

CLK_SRC_PLL, CLK_SRC_EXT = 1, 2
EVNT_SRC_IMMEDIATE, EVNT_SRC_SLICE, EVNT_SRC_TILE, EVNT_SRC_SYSREF, EVNT_SRC_MARKER, EVNT_SRC_PL = range(6)
EVENT_MIXER, EVENT_CRSE_DLY, EVENT_QMC = 1, 2, 4
MIXER_MODE_OFF, MIXER_MODE_C2C, MIXER_MODE_C2R, MIXER_MODE_R2C, MIXER_MODE_R2R = range(5)
MIXER_TYPE_COARSE, MIXER_TYPE_FINE = 1, 2
COARSE_MIX_BYPASS = 0x10
MIXER_SCALE_1P0 = 1
UNLOCKED, LOCKED = 1, 2
STATE_CLOCK, STATE_DONE = 6, 15

VCO = {"adc": (8500.0, 13200.0), "dac": (7863.0, 13760.0)}      # MHz, DS926; the DAC's range has a hole
M_DIVIDERS = [2, 3, 4, *range(6, 65, 2)]


class SettingsDict(dict):
    """A dict that calls back on every change, as xrfdc's PropertyDict does."""
    callback = None

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        if self.callback:
            self.callback(self)

    def update(self, *args, **kw):
        super().update(*args, **kw)
        if self.callback:
            self.callback(self)


class Block:
    """One converter: the settings the driver stores, and the ones the hardware is using."""

    def __init__(self, tile, index, mixer, factor, words):
        self.tile, self.index = tile, index
        self._built = (dict(mixer), factor, words)
        self.reset()

    def reset(self):
        mixer, self._factor, self._words = copy.deepcopy(self._built)
        self._stored, self.running_mixer = dict(mixer), dict(mixer)
        self._zone, self._cal, self._cal_running = 1, 2, 2
        self._nco = self.running_nco = self._fold(mixer["Freq"])

    def _fold(self, f: float) -> float:
        """The NCO word the driver writes: f folded into -fs/2 to fs/2, and negated on the way if the
        Nyquist zone is even at that moment. So set the zone before the frequency."""
        fs = self.tile.configured_gsps * 1000
        if abs(f) <= fs / 2:
            return f
        f -= round(f / fs) * fs
        return -f if self._zone == 2 and f != 0 else f

    def _apply(self):
        self.running_mixer, self.running_nco = dict(self._stored), self._nco

    # ---- mixer
    @property
    def MixerSettings(self):
        out = SettingsDict(self._stored)
        out.callback = self._set_mixer
        return out

    @MixerSettings.setter
    def MixerSettings(self, value):
        self._set_mixer(value)

    def _set_mixer(self, s):
        adc = self.tile.kind == "adc"
        if adc and s["EventSource"] in (EVNT_SRC_IMMEDIATE, EVNT_SRC_SLICE):
            raise RuntimeError("Function XRFdc_SetMixerSettings call failed")
        if s["MixerMode"] == (MIXER_MODE_C2R if adc else MIXER_MODE_R2C) or not -180 < s["PhaseOffset"] < 180:
            raise RuntimeError("Function XRFdc_SetMixerSettings call failed")
        self._stored, self._nco = dict(s), self._fold(s["Freq"])
        if s["EventSource"] == EVNT_SRC_IMMEDIATE:
            self._apply()

    def UpdateEvent(self, event):
        """A tile event reaches every block of the tile whose settings wait for one."""
        src = self._stored["EventSource"]
        if src in (EVNT_SRC_SYSREF, EVNT_SRC_PL, EVNT_SRC_MARKER):
            raise RuntimeError("Function XRFdc_UpdateEvent call failed")
        if event == EVENT_MIXER:
            for b in self.tile.blocks if src == EVNT_SRC_TILE else [self]:
                if b and b._stored["EventSource"] == src:
                    b._apply()

    def ResetNCOPhase(self):
        pass

    # ---- rate change
    @property
    def DecimationFactor(self):
        return self._factor

    @DecimationFactor.setter
    def DecimationFactor(self, value):
        if value not in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 40):
            raise RuntimeError("Function XRFdc_SetDecimationFactor call failed")
        self._factor = value

    InterpolationFactor = DecimationFactor

    @property
    def FabRdVldWords(self):
        """16-bit words that leave an ADC's stream in one fabric clock: fixed by the bitstream's wiring.
        I and Q have a stream each on this device's ADCs, so this is also complex samples."""
        return self._words

    @property
    def FabWrVldWords(self):
        """16-bit words that enter a DAC's stream in one fabric clock. I and Q share that stream, so with
        I/Q data it is twice the number of complex samples."""
        return self._words * (2 if self._stored["MixerMode"] == MIXER_MODE_C2R else 1)

    # ---- the rest
    @property
    def NyquistZone(self):
        return self._zone

    @NyquistZone.setter
    def NyquistZone(self, value):
        if value not in (1, 2):
            raise RuntimeError("Function XRFdc_SetNyquistZone call failed")
        self._zone = value

    @property
    def CalibrationMode(self):
        return self._cal

    @CalibrationMode.setter
    def CalibrationMode(self, value):
        if value not in (0, 1, 2):
            raise RuntimeError("Function XRFdc_SetCalibrationMode call failed")
        self._cal = value                           # used only after the tile's next calibration

    @property
    def BlockStatus(self):
        return {"SamplingFreq": self.tile.configured_gsps, "DataPathClocksStatus": int(self.tile.up)}

    # ---- what really happens, which the driver cannot tell you
    def capture(self, tones, n=4096, seed=0, noise_dbfs=-60.0) -> np.ndarray:
        """Complex samples for real tones [(MHz, amplitude)] at the SMA. Needs the tile up."""
        if not self.tile.up:
            raise RuntimeError("the tile is not up: nothing arrives, and a real capture would wait for ever")
        fs = self.tile.true_gsps * 1000                 # the rate the hardware runs at
        out = fs / self._factor
        nco = self.running_nco * self.tile.true_gsps / self.tile.configured_gsps
        rng = np.random.default_rng(seed)
        s = 10 ** (noise_dbfs / 20) / np.sqrt(2)
        x = s * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
        for f, a in tones:
            for sign in (1, -1):                        # a real tone is two complex ones, half each
                g = sign * f + nco
                g -= round(g / fs) * fs                 # the ADC's own aliasing
                if abs(g) <= 0.4 * out:                 # the decimation filter's passband
                    x += a / 2 * np.exp(2j * np.pi * (g / out * np.arange(n) + rng.random()))
        return x


class Tile:
    def __init__(self, rfdc, kind, index, blocks, ref=491.52, gsps=4.9152, source=CLK_SRC_PLL):
        self.rfdc, self.kind, self.index, self.source = rfdc, kind, index, source
        self._built = (ref, gsps, source)
        self.configured_ref, self.configured_gsps = ref, gsps
        self.FIFOStatus = 0
        mixer = {"CoarseMixFreq": COARSE_MIX_BYPASS, "FineMixerScale": MIXER_SCALE_1P0, "PhaseOffset": 0.0,
                 "EventSource": EVNT_SRC_TILE, "MixerType": MIXER_TYPE_FINE,
                 "Freq": 0.0, "MixerMode": MIXER_MODE_R2C if kind == "adc" else MIXER_MODE_C2R}
        self.blocks = [Block(self, i, mixer, *blocks[i]) if i in blocks else None for i in range(4)]

    # ---- clocks
    def _pll(self):
        """(locked, true sample rate in MHz) for the reference that is really arriving."""
        ref = self.rfdc.reference_mhz
        if not ref:
            return False, 0.0
        if self.source == CLK_SRC_EXT:
            return True, ref
        ratio = self.configured_gsps * 1000 / self.configured_ref
        lo, hi = VCO[self.kind]
        for m in M_DIVIDERS:                            # the dividers the driver would have chosen
            n = ratio * m
            if abs(n - round(n)) < 1e-9 and 13 <= n <= 160 and lo <= self.configured_ref * n <= hi:
                vco = ref * n
                return lo <= vco <= hi, vco / m
        return False, 0.0

    @property
    def up(self):
        return self._pll()[0] and self.rfdc.fabric_reset_released

    @property
    def true_gsps(self):
        return self._pll()[1] / 1000

    @property
    def PLLLockStatus(self):
        if self.source == CLK_SRC_EXT:
            return LOCKED                               # not measured: the PLL is bypassed
        return LOCKED if self._pll()[0] else UNLOCKED

    @property
    def ClockSource(self):
        return self.source

    # ---- life cycle
    def StartUp(self):
        for b in filter(None, self.blocks):
            b._cal_running = b._cal
        if not self.up:
            raise RuntimeError("Function XRFdc_StartUp call failed")

    def Reset(self):
        self.configured_ref, self.configured_gsps, self.source = self._built
        for b in filter(None, self.blocks):
            b.reset()
        if not self.up:
            raise RuntimeError("Function XRFdc_Reset call failed")

    def DynamicPLLConfig(self, source, ref, msps):
        self.source, self.configured_ref, self.configured_gsps = source, ref, msps / 1000
        if not self.up:
            raise RuntimeError("Function XRFdc_DynamicPLLConfig call failed")

    def SetupFIFO(self, enable):
        self.FIFOStatus = int(bool(enable))


class Rfdc:
    """The 4x2 base overlay's converter: ADC tiles 0 and 2, DAC tiles 0 and 2, decimation by 2.

    reference_mhz is what the clock chips are really sending. Nothing in xrfdc can read it."""

    def __init__(self, reference_mhz=491.52, adc_blocks=None):
        self.reference_mhz, self.fabric_reset_released = reference_mhz, True
        adc = adc_blocks or {0: {0: (2, 8), 1: (2, 8)}, 2: {0: (2, 8), 1: (2, 8)}}
        self.adc_tiles = [Tile(self, "adc", i, adc[i]) if i in adc else Tile(self, "adc", i, {}) for i in range(4)]
        self.dac_tiles = [Tile(self, "dac", i, {0: (2, 8)} if i in (0, 2) else {}) for i in range(4)]

    @property
    def IPStatus(self):
        def one(t):
            on = [b for b in t.blocks if b]
            return {"IsEnabled": int(bool(on)),
                    "TileState": 0 if not on else STATE_DONE if t.up else STATE_CLOCK,
                    "BlockStatusMask": sum(1 << b.index for b in on),
                    "PowerUpState": int(bool(on) and t.up),
                    "PLLState": int(bool(on) and t.source == CLK_SRC_PLL and t._pll()[0])}
        return {"ADCTileStatus": [one(t) for t in self.adc_tiles],
                "DACTileStatus": [one(t) for t in self.dac_tiles], "State": 0}


def peak_mhz(x, nco, out_msps):
    """(RF frequency of the strongest line, level in dBFS), reading the axis the way the 101 lab does."""
    n = len(x)
    w = np.blackman(n)
    y = np.fft.fftshift(np.abs(np.fft.fft(x * w)) / w.sum())
    k = int(np.argmax(y))
    return nco + (k - n // 2) * out_msps / n, 20 * np.log10(y[k])


def main():
    rf = Rfdc()
    adc = rf.adc_tiles[2].blocks[1]
    adc.MixerSettings["Freq"] = -1228.8
    adc.UpdateEvent(EVENT_MIXER)
    tone = [(1000.0, 0.5)]

    def show(what):
        f = adc.MixerSettings["Freq"]
        mhz, _ = peak_mhz(adc.capture(tone), -f, 2457.6)
        print(f"{what:34s} MixerSettings['Freq'] reads {f:8.1f}   1000 MHz tone reads {mhz:7.1f} MHz")
    show("NCO at 1228.8, event sent")
    adc.MixerSettings["Freq"] = -1600.0
    show("Freq set to -1600, no event")
    adc.UpdateEvent(EVENT_MIXER)
    show("after UpdateEvent(EVENT_MIXER)")


if __name__ == "__main__":
    main()
