# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The bit-true model of the F4 capstone DDC. The HDL must match it to the last bit.

    real x, Q1.15, 307.2 MSPS
      -> times exp(-j phase)            Q1.17 I and Q, 307.2 MSPS
      -> CIC, 6 stages, decimate by 8   Q1.17, 38.4 MSPS
      -> 31-tap FIR, decimate by 2      Q1.15, 19.2 MSPS

Every number is an integer in an int64 array. `half_up(n, bits)` is the only rounding used:
add half of the new last bit, then drop `bits` bits.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

MEM = Path(__file__).resolve().parent / "mem"
FS = 307.2e6

PHASE_W = 32        # phase accumulator
ADDR_W = 12         # phase bits that reach the sine table
LO_W = 18           # sine and cosine, Q1.17
X_W = 16            # input, Q1.15
MID_W = 18          # mixer and CIC outputs, Q1.17
CIC_N, CIC_R = 6, 8
CIC_GROWTH = 18     # N log2(R) = 6 x 3
TAPS = 31
COEF_W = 18         # Q1.17
FIR_SHIFT = 19      # Q1.17 x Q1.17 has 34 fraction bits; the output keeps 15
OUT_W = 16
DECIM = 2 * CIC_R


def half_up(n: np.ndarray, bits: int) -> np.ndarray:
    return (n + (1 << (bits - 1))) >> bits


def saturate(n: np.ndarray, width: int) -> np.ndarray:
    return np.clip(n, -(1 << (width - 1)), (1 << (width - 1)) - 1)


def read_mem(name: str, width: int) -> np.ndarray:
    """A .mem file of two's complement hex words, as signed integers."""
    raw = np.array([int(w, 16) for w in (MEM / name).read_text().split()], dtype=np.int64)
    return np.where(raw >= 1 << (width - 1), raw - (1 << width), raw)


def phase_inc(f_hz: float, fs: float = FS) -> int:
    """The step that makes the NCO run at f_hz. Negative frequencies wrap, as they should."""
    return round(f_hz / fs * 2**PHASE_W) % 2**PHASE_W


def nco(n: int, inc: int) -> tuple[np.ndarray, np.ndarray]:
    """cos and sin for samples 0 to n-1, from a quarter of a sine wave."""
    table = read_mem("sine_quarter.mem", LO_W)
    phase = (np.arange(n, dtype=np.int64) * inc) % 2**PHASE_W
    addr = phase >> (PHASE_W - ADDR_W)
    quadrant, i = addr >> (ADDR_W - 2), addr & (2 ** (ADDR_W - 2) - 1)
    a, b = table[i], table[len(table) - 1 - i]          # sin and cos in the first quadrant
    sin = np.choose(quadrant, [a, b, -a, -b])
    cos = np.choose(quadrant, [b, -a, -b, a])
    return cos, sin


def mix(x: np.ndarray, cos: np.ndarray, sin: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """x times (cos - j sin): down-conversion. The product has 32 fraction bits, the output 17."""
    return half_up(x * cos, 15), half_up(-x * sin, 15)


def cic(x: np.ndarray) -> np.ndarray:
    """Six running sums of 8, then every 8th value: exactly what the integrators and combs compute."""
    h = np.array([1], dtype=np.int64)
    for _ in range(CIC_N):
        h = np.convolve(h, np.ones(CIC_R, dtype=np.int64))
    y = np.convolve(x, h)[: len(x)]
    return half_up(y[CIC_R - 1 :: CIC_R], CIC_GROWTH)


def fir(x: np.ndarray, h: np.ndarray | None = None) -> np.ndarray:
    """31 taps, every second output, rounded once at the end, saturated."""
    h = read_mem("fir_coefs.mem", COEF_W) if h is None else h
    full = np.concatenate([h, h[-2::-1]])               # the file holds taps 0 to 15; the rest mirror them
    y = np.convolve(x, full)[: len(x)]
    return saturate(half_up(y[1::2], FIR_SHIFT), OUT_W)


def ddc(x: np.ndarray, inc: int) -> dict[str, np.ndarray]:
    """Every stage's output, so a mismatch in the HDL can be traced to one block."""
    x = np.asarray(x, dtype=np.int64)
    cos, sin = nco(len(x), inc)
    mi, mq = mix(x, cos, sin)
    ci, cq = cic(mi), cic(mq)
    return {"cos": cos, "sin": sin, "mix_i": mi, "mix_q": mq, "cic_i": ci, "cic_q": cq, "i": fir(ci), "q": fir(cq)}


def output(x: np.ndarray, inc: int) -> np.ndarray:
    """The DDC output as complex numbers, 1.0 = full scale on each rail."""
    d = ddc(x, inc)
    return (d["i"] + 1j * d["q"]) / 2.0 ** (OUT_W - 1)


def tone(f_hz: float, n: int, dbfs: float = -1.0, phase: float = 0.3) -> np.ndarray:
    """A real tone as the ADC would deliver it: 16-bit, 0 dBFS is a sine that just reaches full scale."""
    a = 10 ** (dbfs / 20) * (2 ** (X_W - 1) - 1)
    return np.rint(a * np.cos(2 * np.pi * f_hz / FS * np.arange(n) + phase)).astype(np.int64)
