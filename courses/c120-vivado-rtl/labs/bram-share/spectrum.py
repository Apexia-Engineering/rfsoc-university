#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Conjugate a tone with the worker's rules, right and wrong, and compare spectrum and samples.

    python3 spectrum.py
"""
import numpy as np

N = 1024


def tone(bin_: int = 100, level: float = 0.5) -> np.ndarray:
    return level * np.exp(2j * np.pi * bin_ * np.arange(N) / N)


def pack(x: np.ndarray) -> np.ndarray:
    """Complex samples to 32-bit words: I in the low half, Q in the high half, 16 bits each."""
    iq = np.stack([x.real, x.imag], axis=1)
    return np.clip(np.round(iq * 32768), -32768, 32767).astype("<i2").reshape(-1).view("<u4")


def unpack(words: np.ndarray) -> np.ndarray:
    iq = np.asarray(words, dtype="<u4").view("<i2").reshape(-1, 2) / 32768
    return iq[:, 0] + 1j * iq[:, 1]


def worker(words: np.ndarray) -> np.ndarray:
    """What conj_worker does to a buffer, bit for bit."""
    i = words & 0xFFFF
    q = (words >> 16).astype("<u2").astype("<i2").astype(int)
    q = np.where(q == -32768, 32767, -q) & 0xFFFF
    return (i | q.astype("<u4") << 16).astype("<u4")


def swapped(words: np.ndarray) -> np.ndarray:
    return (words >> 16 | words << 16).astype("<u4")


def main() -> None:
    x = pack(tone())
    want = unpack(worker(x))
    cases = {
        "right": want,
        "two words late": unpack(np.roll(worker(x), 2)),
        "I and Q swapped in software": unpack(swapped(worker(swapped(x)))),
        "not conjugated at all": unpack(x),
    }
    print(f"{'':30} peak bin   level    largest sample error")
    for name, y in cases.items():
        s = np.abs(np.fft.fft(y)) / N
        k = int(s.argmax())
        print(f"{name:30} {k:8}   {20 * np.log10(s[k]):6.2f} dBFS {np.abs(y - want).max():8.3f}")


if __name__ == "__main__":
    main()
