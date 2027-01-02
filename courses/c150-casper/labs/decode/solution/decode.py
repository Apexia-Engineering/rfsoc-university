# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One answer to starter/decode.py."""
from __future__ import annotations

import numpy as np


def words(raw: bytes, bits: int = 64) -> np.ndarray:
    return np.frombuffer(raw, dtype=f">u{bits // 8}")


def interleave(ports: list) -> np.ndarray:
    return np.stack(ports, axis=1).reshape(-1)               # row by row: q1[0], q2[0] ... q8[0], q1[1] ...


def spectrum(fpga) -> tuple[int, np.ndarray]:
    while True:
        before = fpga.read_uint("acc_cnt")
        ports = [words(fpga.read(f"q{i}", 2048)) for i in range(1, 9)]
        if fpga.read_uint("acc_cnt") == before:
            return before, interleave(ports).astype(float)


def iq(hi: bytes, lo: bytes) -> np.ndarray:
    halves = [np.frombuffer(raw, dtype=">i2").reshape(-1, 4, 2) for raw in (hi, lo)]
    both = np.concatenate(halves, axis=1).reshape(-1, 2) / 32768
    return both[:, 0] + 1j * both[:, 1]


def channel_mhz(k: int) -> float:
    return 983.04 + (k if k < 1024 else k - 2048) * 1966.08 / 2048
