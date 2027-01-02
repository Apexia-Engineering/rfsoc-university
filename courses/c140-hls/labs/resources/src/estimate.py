# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 6: predict a report before you open it. Finish the functions, then `make test`.

Every function has a one-line answer. The tests compare yours with what Yosys built
(measured.json) and with the scheduler of module 2.
"""
import math


def dsp_slices(bits_a: int, bits_b: int) -> int:
    """DSP48E2 slices for one product of two signed numbers, if the tool splits a wide one into tiles.

    One slice multiplies 27 by 18 bits, signed. A wider operand is cut into pieces. The lower pieces
    are unsigned, so each of those carries one bit less: 26 on the wide port, 17 on the narrow one."""
    return 1  # your lines


SHAPES = [(16384, 1), (8192, 2), (4096, 4), (2048, 9), (1024, 18), (512, 36)]  # (words, bits) of one BRAM18


def bram18(words: int, bits: int) -> int:
    """18 Kb block RAMs for an array, with the best of the shapes a block can take."""
    return math.ceil(words * bits / 18432)  # counts bits only. Blocks come in shapes: change it.


def partition_registers(words: int, bits: int) -> int:
    """Flip-flops for the same array after ARRAY_PARTITION type=complete."""
    return 0  # your line


def msps(clock_mhz: float, ii: int, samples_per_iteration: int = 1) -> float:
    """Million samples per second through a pipelined loop that never pauses."""
    return 0.0  # your line
