# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Driver for the capture path: a packetizer behind an AXI GPIO, and an AXI DMA.

`Capture` takes any objects with the right methods, so the tests give it a model of the hardware.
`open_overlay` finds the real ones.
"""
from __future__ import annotations

import time

import numpy as np

FS = 307.2e6                        # complex samples per second: 4915.2 MSPS decimated by 16
SAMPLES_PER_BEAT = 4                # the packetizer puts four {Q, I} pairs in a 128-bit beat
BYTES_PER_SAMPLE = 4
DMA_MAX_BYTES = (1 << 26) - 1       # c_sg_length_width is 26 in capture.tcl

FIFO_BEATS = 2048                   # axis_data_fifo in capture.tcl

# AXI GPIO data registers (PG144): channel 1 drives `control`, channel 2 reads `status`.
# `control` is write only for us: an AXI GPIO returns 0 for its output bits, whatever they drive.
CONTROL, STATUS = 0x0, 0x8
START = 1 << 31
BUSY, LOST, GAP, START_SEEN, SENT = 1 << 31, 1 << 30, 1 << 29, 1 << 28, (1 << 24) - 1

# AXI DMA, S2MM channel (PG021)
DMACR, DMASR = 0x30, 0x34
DMACR_RESET = 1 << 2
DMASR_IDLE, DMASR_INTERNAL_ERROR = 1 << 1, 1 << 4


class CaptureError(RuntimeError):
    """A capture that must not be used. The message says what happened and what to check."""


class Capture:
    """One channel of complex samples. `gpio` and `dma` need read(offset) and write(offset, value);
    `dma.recvchannel` is PYNQ's channel; `allocate(shape, dtype)` is pynq.allocate."""

    def __init__(self, gpio, dma, allocate, clock=time.monotonic):
        self.gpio, self.dma, self._allocate, self._clock = gpio, dma, allocate, clock
        self.last: dict = {}
        self._unfinished = False                            # did the last capture end in an error?

    # ------------------------------------------------------------------ one capture
    def capture(self, n: int = 1 << 16, timeout: float | None = None, allow_gaps: bool = False) -> np.ndarray:
        """n consecutive complex samples, full scale 1.0. Raises CaptureError instead of returning
        a record with a hole in it."""
        return self.capture_raw(n, timeout, allow_gaps).astype(np.float32).view(np.complex64)[:, 0] / 32768

    def capture_raw(self, n: int, timeout: float | None = None, allow_gaps: bool = False) -> np.ndarray:
        """The same record as 16-bit integers, shape (n, 2), I in column 0."""
        if n < SAMPLES_PER_BEAT or n % SAMPLES_PER_BEAT or n * BYTES_PER_SAMPLE > DMA_MAX_BYTES:
            raise ValueError(f"n must be a multiple of {SAMPLES_PER_BEAT}, from {SAMPLES_PER_BEAT} to "
                             f"{DMA_MAX_BYTES // 16 * SAMPLES_PER_BEAT}")
        if timeout is None:
            timeout = 0.5 + 2 * n / FS
        if self._unfinished or self.gpio.read(STATUS) & BUSY:
            self.recover()                                  # the rest of an abandoned packet
        self._unfinished = True
        buf = self._allocate((n, 2), np.int16)
        # Order matters. The DMA must be waiting before the first beat can arrive.
        self.dma.recvchannel.transfer(buf)
        self._start(n // SAMPLES_PER_BEAT)
        self._wait(n, timeout)
        got = self.dma.recvchannel.transferred
        status = self.gpio.read(STATUS)
        self.last = {"samples": n, "bytes": got, "status": status}
        if got != n * BYTES_PER_SAMPLE:
            raise CaptureError(f"TLAST came early: {got} bytes of {n * BYTES_PER_SAMPLE}. The packetizer's "
                               "length and the DMA's length disagree, or an old packet was still in the FIFO")
        self._unfinished = False                            # TLAST came where it should, so nothing is left over
        if not allow_gaps and status & (LOST | GAP):
            what = "the DMA side was too slow and beats were lost" if status & LOST else \
                "a clock inside the packet had no sample"
            raise CaptureError(f"the record has a hole in it: {what} (status 0x{status:08X})")
        out = np.array(buf)                                 # a copy, so `buf` can be freed
        if hasattr(buf, "freebuffer"):
            buf.freebuffer()
        return out

    def _start(self, beats: int) -> None:
        """Two writes: the length, then a change of the start bit. The packetizer samples the
        length when it sees the change, two clocks later, by which time it has been still for long.

        Which way to change it? Reading CONTROL back would always say 0. The status word has the
        start bit as the packetizer saw it, which is right even after the kernel was restarted."""
        now = START if self.gpio.read(STATUS) & START_SEEN else 0
        self.gpio.write(CONTROL, now | beats)
        self.gpio.write(CONTROL, (now ^ START) | beats)

    def _wait(self, n: int, timeout: float) -> None:
        """PYNQ's wait() has no timeout: if TLAST never comes, it never returns. So look first."""
        ch, end = self.dma.recvchannel, self._clock() + timeout
        while not ch.idle:
            if ch.error:
                sr = self.dma.read(DMASR)
                self._reset_dma()
                if sr & DMASR_INTERNAL_ERROR:
                    raise CaptureError(f"DMA internal error (DMASR 0x{sr:08X}): the packet was longer than "
                                       "the buffer, so TLAST came late or not at all")
                raise CaptureError(f"DMA error (DMASR 0x{sr:08X}): it could not write to memory")
            if self._clock() > end:
                status = self.gpio.read(STATUS)
                self._reset_dma()
                sent = status & SENT
                if not status & BUSY and not sent:
                    why = "the packetizer never started: wrong bitstream, or its clock is not running"
                elif status & BUSY and not sent:
                    why = "no samples reached the packetizer: is the ADC tile up and its clock running?"
                elif status & BUSY:
                    why = f"the packet stopped after {sent} of {n // SAMPLES_PER_BEAT} beats"
                else:
                    why = "the packetizer sent everything, but no TLAST reached the DMA"
                raise CaptureError(f"no packet after {timeout:.2f} s; {why} (status 0x{status:08X})")
        ch.wait()                                           # returns at once; invalidates the cache

    # -------------------------------------------------------------------- recovery
    def _reset_dma(self, tries: int = 1000) -> None:
        """Soft reset. stop() is not enough here: it waits for a transfer that will never finish."""
        self.dma.write(DMACR, DMACR_RESET)
        for _ in range(tries):
            if not self.dma.read(DMACR) & DMACR_RESET:
                break
        else:
            raise CaptureError("the DMA did not come out of reset: is its clock running?")
        self.dma.recvchannel.start()

    def recover(self, timeout: float = 0.5) -> None:
        """Get back to a clean start after an interrupted capture. Resets the DMA, then takes the rest
        of the old packet out of the FIFO, so that it does not become the start of the next capture."""
        self._reset_dma()
        # A busy packetizer may still owe us a packet of any length. An idle one left at most a full FIFO,
        # and that arrives in microseconds.
        busy = self.gpio.read(STATUS) & BUSY
        beats, limit = (DMA_MAX_BYTES // 16, timeout) if busy else (FIFO_BEATS + 64, 0.01)
        scratch = self._allocate((beats * SAMPLES_PER_BEAT, 2), np.int16)
        self.dma.recvchannel.transfer(scratch)
        end = self._clock() + limit
        while not self.dma.recvchannel.idle and not self.dma.recvchannel.error and self._clock() < end:
            pass
        self._reset_dma()
        if hasattr(scratch, "freebuffer"):
            scratch.freebuffer()
        if self.gpio.read(STATUS) & BUSY:
            raise CaptureError("the packetizer is still busy: no samples are arriving, so the old packet "
                               "cannot finish. Check the ADC tile, then load the overlay again")
        self._unfinished = False


def open_overlay(bitfile: str = "capture.bit", nco_mhz: float = 1228.8):
    """On the board: load the overlay, start the clocks, set the mixer. Returns (overlay, Capture)."""
    import xrfdc
    from pynq import allocate
    from pynq.overlays.base import BaseOverlay

    ol = BaseOverlay(bitfile)                   # the capture overlay is the base overlay with one channel changed
    ol.init_rf_clks()                           # before anything that runs on a converter clock
    path = ol.radio.receiver.capture            # the first touch of `radio` restarts and sets up the tiles
    block = ol.radio.rfdc.adc_tiles[2].blocks[1]    # ADC_A: tile 226 block 1, receiver channel 3
    block.NyquistZone = 1
    block.MixerSettings = {
        "CoarseMixFreq": xrfdc.COARSE_MIX_BYPASS,
        "EventSource": xrfdc.EVNT_SRC_TILE,
        "FineMixerScale": xrfdc.MIXER_SCALE_1P0,
        "Freq": -nco_mhz,
        "MixerMode": xrfdc.MIXER_MODE_R2C,
        "MixerType": xrfdc.MIXER_TYPE_FINE,
        "PhaseOffset": 0.0,
    }
    block.UpdateEvent(xrfdc.EVENT_MIXER)
    return ol, Capture(path.control_gpio, path.axi_dma, allocate)
