# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One answer to starter/plan.py."""
from __future__ import annotations

BASE = 0xA0000000               # mmbus_base_address in platforms/rfsoc4x2.yaml


def power_of_two(size: int) -> int:
    return 1 << (size - 1).bit_length()


def address_map(memories: dict[str, int], registers: list[str]) -> dict[str, int]:
    blocks = [(name, power_of_two(size)) for name, size in memories.items()]
    if registers:
        blocks.append((None, power_of_two(4 * len(registers))))
    blocks.append(("sys", 32))
    out, at = {}, BASE
    for name, size in sorted(blocks, key=lambda b: -b[1]):           # sorted() keeps the order of equals
        if name is None:
            out.update({reg: at + 4 * i for i, reg in enumerate(sorted(registers))})
        else:
            out[name] = at
        at += size
    return out


def corner_pairs(bits: int = 32) -> list[tuple[int, int]]:
    ones = (1 << bits) - 1
    return [(ones, 1), (1, ones), (ones >> 1, 1), (ones, ones), (15, 35)]


def read_running(read, max_step: int, bits: int = 32, tries: int = 10) -> int:
    for _ in range(tries):
        first, second = read(), read()
        if (second - first) % (1 << bits) <= max_step:
            return second
    raise RuntimeError(f"no two reads agreed in {tries} tries")
