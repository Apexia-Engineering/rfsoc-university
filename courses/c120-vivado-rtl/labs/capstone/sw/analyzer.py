# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Drive the design of 120 modules 11 to 15 from Python: waveform player, capture, analyzer.

    board = Analyzer(Pynq('rf.bit'))        # on an RFSoC 4x2 that runs PYNQ
    board.play([(1300.0, 0.25)])            # MHz and gain, as in the 101 labs
    s = board.spectrum(8)                   # s.mhz, s.dbfs, 256 averages
    x = board.capture(16384)                # raw samples, triggered by the waveform loop

Pynq, below, is the only part that needs a board. The tests put a model in its place.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB.parents[3] / "capstone" / "model"), str(LAB.parent / "dac-player")]
import acceptance  # noqa: E402
import regs  # noqa: E402
import spectrum_model as model  # noqa: E402
import wavegen  # noqa: E402

BUILD_ID, CTRL_ID = 0x424C4431, 0x52464354
FABRIC_KHZ = 307200
PLAY, PICK_B, TRIGGER = 1, 2, 4
BUSY, DONE, OVERFLOW, GAP = 1, 2, 4, 8
LOOP = 16128                                # 384 x 42: 1300 MHz closes exactly, on a grid of 19 kHz


class Analyzer:
    def __init__(self, hw):
        """Checks, in the order that can hang least: PS side first, converter clock second."""
        self.hw = hw
        got = hw.info.read(0x00)
        if got != BUILD_ID:
            raise RuntimeError(f"build_info reads 0x{got:08X}: wrong bitstream or wrong address map")
        self.git, self.dirty = f"{hw.info.read(0x04):08x}", bool(hw.info.read(0x08) & 1)
        time.sleep(0.003)                   # the clock meters need two whole milliseconds
        for name, addr in (("ADC tile 226", 0x10), ("DAC tile 230", 0x14)):
            khz = hw.info.read(addr)
            if abs(khz - FABRIC_KHZ) > 31:  # 100 parts per million
                raise RuntimeError(f"{name}'s fabric clock measures {khz / 1000:.3f} MHz, not {FABRIC_KHZ / 1000}. "
                                   "Program the clock chips before you touch anything behind that clock")
        if hw.ctrl.read(0x00) != CTRL_ID:
            raise RuntimeError("rf_ctrl does not answer with its ID")
        hw.set_mixers()
        self.core = regs.Spectrum(hw.spec)
        self.control = 0

    def _set(self, bit: int, on: bool) -> None:
        self.control = self.control | bit if on else self.control & ~bit
        self.hw.ctrl.write(0x04, self.control)

    def pick(self, adc: str) -> None:
        self._set(PICK_B, {"a": False, "b": True}[adc.lower()])
        time.sleep(0.001)

    # ------------------------------------------------------------------ transmit
    def stop(self) -> None:
        self._set(PLAY, False)
        time.sleep(0.001)                   # the loop that is running ends within 54 us

    def play(self, tones: list[tuple[float, float]], n: int = LOOP) -> list[float]:
        """Tones as (MHz, gain). Gain is the 101 labs' gain: amplitude sqrt(2) x gain of full scale.
        Returns the frequencies that really come out, a whole number of cycles in the loop."""
        x, real = np.zeros(n, complex), []
        for k, (mhz, gain) in enumerate(tones):
            cycles, f = wavegen.coherent(mhz, n)
            x += wavegen.tone(cycles, n, np.sqrt(2) * gain, phase=0.25 * k)
            real.append(f)
        words = wavegen.to_words(x)         # refuses a sum that would clip
        self.stop()
        self.hw.load(words)
        self.hw.ctrl.write(0x08, n - 1)     # the index of the last word, not the number of words
        self._set(PLAY, True)
        time.sleep(0.001)
        return real

    # ------------------------------------------------------------------- receive
    def spectrum(self, avg_log2: int = 8) -> model.Spectrum:
        return model.spectrum(self.core.measure(avg_log2))

    def capture(self, n: int, with_loop: bool = True, timeout_s: float = 1.0) -> np.ndarray:
        """n samples in a row, or an exception that says why not."""
        if n % 4:
            raise ValueError("take a multiple of 4: the memory side moves 4 samples in a beat")
        self._set(TRIGGER, with_loop)
        self.hw.ctrl.write(0x0C, n)
        self.hw.dma_start(n)                # the DMA waits for data before there is any
        self.hw.ctrl.write(0x10, 1)
        end = time.monotonic() + timeout_s
        while not (status := self.hw.ctrl.read(0x14)) & DONE:
            if time.monotonic() > end:
                raise TimeoutError(f"CAP_STATUS {status:04b}: " + (
                    "armed, and no trigger came. Is a waveform playing?" if with_loop else "no samples arrive"))
        words = self.hw.dma_wait()
        if status & (OVERFLOW | GAP):
            raise RuntimeError(f"CAP_STATUS {status:04b}: samples are missing, so this capture is not one signal")
        return wavegen.from_words(words)

    # ---------------------------------------------------------------- acceptance
    def acceptance(self, lab_101_dbfs: float, ask=input, soak_s: float = 60.0) -> acceptance.Capture:
        """The six tests of the capstone, as data. Judge it with acceptance.judge()."""
        cap = acceptance.Capture(flow=f"120, build {self.git}{'+' if self.dirty else ''}")
        cap.identity(self.hw.spec.read(regs.ID))
        ask("DAC_A to ADC_A with the loopback cable, then Enter ")
        mhz = self.play([(acceptance.TONE_MHZ, 0.25)])[0]
        cap.tone(self.core.measure(8), lab_101_dbfs, mhz)
        half = acceptance.SPLIT_MHZ / 2
        pair = self.play([(acceptance.TONE_MHZ - half, 0.125), (acceptance.TONE_MHZ + half, 0.125)])
        cap.two_tones(self.core.measure(8), tuple(pair))
        self.stop()
        ask("Take the cable off ADC_A and put a 50 ohm terminator on it, then Enter ")
        cap.floor(self.core.measure(0), self.core.measure(8))
        cap.soak(*self.core.soak(soak_s))
        return cap


class Pynq:
    """The board: PYNQ's overlay, clock and converter drivers."""

    def __init__(self, bitfile: str, download: bool = True):
        import xrfclk
        import xrfdc
        from pynq import MMIO, Overlay, allocate

        # The fabric clock comes from the ADC tile, and the tile's from these chips: clocks first.
        xrfclk.set_ref_clks(lmk_freq=245.76, lmx_freq=491.52)
        time.sleep(0.5)
        self.ol = ol = Overlay(bitfile, download=download)
        self._allocate = allocate
        self.rfdc, self._xrfdc = ol.rfdc, xrfdc

        def window(name: str) -> MMIO:
            for table in (ol.ip_dict, ol.mem_dict):
                if name in table:
                    return MMIO(table[name]["phys_addr"], table[name]["addr_range"])
            raise KeyError(f"{name} is not in the .hwh")
        self.info, self.ctrl, self.spec = window("build_info"), window("rf_ctrl"), window("spectrum_core")
        self.wave = window("wave_ctrl")
        self.dma = ol.axi_dma.recvchannel
        self.buffer = None

    def set_mixers(self) -> None:
        """The same settings as AMD's base overlay, so levels compare with the 101 labs."""
        self._mixer(self.rfdc.dac_tiles[2].blocks[0], 1228.8, self._xrfdc.MIXER_MODE_C2R)
        for block in (0, 1):                # ADC_B, ADC_A
            self._mixer(self.rfdc.adc_tiles[2].blocks[block], -1228.8, self._xrfdc.MIXER_MODE_R2C)

    def _mixer(self, block, mhz: float, mode: int) -> None:
        xrfdc = self._xrfdc
        block.NyquistZone = 1
        block.MixerSettings = {
            "CoarseMixFreq": xrfdc.COARSE_MIX_BYPASS, "EventSource": xrfdc.EVNT_SRC_TILE,
            "FineMixerScale": xrfdc.MIXER_SCALE_1P0, "Freq": mhz, "MixerMode": mode,
            "MixerType": xrfdc.MIXER_TYPE_FINE, "PhaseOffset": 0.0}
        block.UpdateEvent(xrfdc.EVENT_MIXER)

    def load(self, words: np.ndarray) -> None:
        self.wave.array[:len(words)] = words

    def dma_start(self, n: int) -> None:
        if self.buffer is None or len(self.buffer) != n:
            self.buffer = self._allocate(n, np.uint32)
        self.dma.transfer(self.buffer)

    def dma_wait(self) -> np.ndarray:
        self.dma.wait()
        self.buffer.invalidate()
        return np.array(self.buffer)


def main() -> int:
    """python3 analyzer.py rf.bit LEVEL   where LEVEL is what the 101 lab read for the same cable, in dBFS"""
    if len(sys.argv) != 3:
        print(main.__doc__)
        return 2
    board = Analyzer(Pynq(sys.argv[1]))
    cap = board.acceptance(float(sys.argv[2]))
    cap.save("my-capture")
    verdicts = acceptance.judge(cap)
    print(acceptance.report(cap, verdicts))
    return 0 if all(v.passed for v in verdicts) else 1


if __name__ == "__main__":
    raise SystemExit(main())
