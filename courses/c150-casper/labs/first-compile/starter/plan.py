# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Three things to get right around a first compile. Fill in the functions, then run `make test`."""
from __future__ import annotations

BASE = 0xA0000000               # mmbus_base_address in platforms/rfsoc4x2.yaml


def address_map(memories: dict[str, int], registers: list[str]) -> dict[str, int]:
    """Where CASPER puts everything. memories: size in bytes by name. Returns the address by name.

    Each memory counts as the next power of two. All the software registers together, 4 bytes each,
    count as one block, rounded up in the same way. The sys block is 32 bytes, and goes into the
    result under the name "sys". Blocks go largest first, without gaps. Equal sizes keep this order:
    memories as given, then the registers, then sys. Inside their block, registers are alphabetical.
    """
    raise NotImplementedError


def corner_pairs(bits: int = 32) -> list[tuple[int, int]]:
    """At most ten pairs to add that would show a carry arriving late, however small the violation is.

    Which sums make a carry travel through every bit?
    """
    raise NotImplementedError


def read_running(read, max_step: int, bits: int = 32, tries: int = 10) -> int:
    """A value of a running counter that you can trust. read() returns one value, which may be torn.

    Read twice. If the counter went forward by 0 to max_step (with wrap-around), return the second
    value. Otherwise one of the two was torn: start again. RuntimeError after `tries` failures.
    """
    raise NotImplementedError
