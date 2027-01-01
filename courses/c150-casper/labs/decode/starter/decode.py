# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""From bytes to a spectrum and to I/Q samples. Fill in the functions, then run `make test`.

fpga.read() gives you big-endian words: the highest byte first. q1 to q8 hold 256 unsigned 64-bit
words each. Word m of q1 is channel 8m, word m of q2 is channel 8m + 1, and so on.
"""
from __future__ import annotations

import numpy as np


def words(raw: bytes, bits: int = 64) -> np.ndarray:
    """A BRAM's bytes as unsigned integers."""
    raise NotImplementedError


def interleave(ports: list) -> np.ndarray:
    """Eight arrays of 256 words, q1 first, as 2048 channels in order."""
    raise NotImplementedError


def spectrum(fpga) -> tuple[int, np.ndarray]:
    """acc_cnt and 2048 channels that all belong to the SAME accumulation.

    Read acc_cnt, then the eight BRAMs, then acc_cnt again. If it changed, read everything again.
    """
    raise NotImplementedError


def iq(hi: bytes, lo: bytes) -> np.ndarray:
    """Two 128-bit snapshots as one complex series in time order, scaled so that full scale is 1.

    Each 128-bit word holds four complex samples, the oldest first, each as 16-bit I and then 16-bit Q.
    `hi` has samples 0 to 3 of every clock, and `lo` has samples 4 to 7.
    """
    raise NotImplementedError


def channel_mhz(k: int) -> float:
    """The radio frequency at the centre of channel k (0 to 2047), in MHz.

    The sample rate is 1966.08 MSPS, and the converter's mixer moves 983.04 MHz to channel 0.
    Channels above 1023 are below 983.04 MHz.
    """
    raise NotImplementedError
