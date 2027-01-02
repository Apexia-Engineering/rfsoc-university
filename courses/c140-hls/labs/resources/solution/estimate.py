# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 6: predict a report before you open it (reference answer)."""
import math


def dsp_slices(bits_a: int, bits_b: int) -> int:
    """The wider operand goes to the 27-bit port. Every further piece adds 26 or 17 bits."""
    wide, narrow = max(bits_a, bits_b), min(bits_a, bits_b)
    pieces = lambda bits, first, more: 1 + max(0, math.ceil((bits - first) / more))  # noqa: E731
    return pieces(wide, 27, 26) * pieces(narrow, 18, 17)


SHAPES = [(16384, 1), (8192, 2), (4096, 4), (2048, 9), (1024, 18), (512, 36)]  # (words, bits) of one BRAM18


def bram18(words: int, bits: int) -> int:
    """Blocks side by side for the width, times blocks end to end for the depth."""
    return min(math.ceil(words / w) * math.ceil(bits / b) for w, b in SHAPES)


def partition_registers(words: int, bits: int) -> int:
    """One flip-flop for each bit. The multiplexers that choose a word come on top."""
    return words * bits


def msps(clock_mhz: float, ii: int, samples_per_iteration: int = 1) -> float:
    """The clock is half of every throughput figure."""
    return clock_mhz / ii * samples_per_iteration
