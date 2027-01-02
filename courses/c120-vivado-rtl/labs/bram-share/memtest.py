#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Test a memory behind a bus, and name the fault instead of only finding it.

Write into every word its own byte offset, read everything back, and look at the pattern. Each kind
of wiring mistake leaves its own.

On a PYNQ board:
    from pynq import MMIO
    import memtest
    print(memtest.check(MMIO(0xA0010000, 0x1000), words=1024))
"""
from __future__ import annotations


def swap_bytes(v: int) -> int:
    return int.from_bytes(v.to_bytes(4, "little"), "big")


def swap_halves(v: int) -> int:
    return v >> 16 | (v & 0xFFFF) << 16


def read_back(mem, words: int) -> list[int]:
    for k in range(words):
        mem.write(4 * k, 4 * k)
    return [int(mem.read(4 * k)) & 0xFFFFFFFF for k in range(words)]


def diagnose(got: list[int]) -> str:
    """What the readback of `word k holds 4 * k` says about the wiring."""
    n = len(got)
    want = [4 * k for k in range(n)]
    if got == want:
        return "ok"
    if len(set(got)) == 1:
        return f"every word reads 0x{got[0]:08X}: nothing is being written, or nothing answers"
    if [swap_bytes(v) for v in got] == want:
        return "bytes are reversed in every word"
    if [swap_halves(v) for v in got] == want:
        return "the two 16-bit halves are swapped"
    if got[1:] == want[:-1]:
        return "every read returns the word before: one clock of read latency too many"
    if got[:-1] == want[1:]:
        return "every read returns the word after: the address is one word ahead"
    for span in (2**i for i in range(n.bit_length() - 1, 0, -1)):
        if span < n and got == [want[(k % span) + (n - 1 - k % span) // span * span] for k in range(n)]:
            return f"only {span} different words: {n // span} addresses share each one"
    stuck = [b for b in range(32) if all(v >> b & 1 == got[0] >> b & 1 for v in got) and any(w >> b & 1 for w in want)]
    if stuck and all((g ^ w) & ~sum(1 << b for b in stuck) == 0 for g, w in zip(got, want)):
        return f"data bit {', '.join(map(str, stuck))} never changes"
    bad = sum(g != w for g, w in zip(got, want))
    return f"{bad} of {n} words are wrong, with no pattern this test knows"


def check(mem, words: int = 1024) -> str:
    return diagnose(read_back(mem, words))
