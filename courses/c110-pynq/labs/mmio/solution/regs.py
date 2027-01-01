# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 2 exercise, reference answer."""


def get_field(word: int, low: int, width: int) -> int:
    return word >> low & ((1 << width) - 1)


def set_field(word: int, low: int, width: int, value: int) -> int:
    top = (1 << width) - 1
    if not 0 <= value <= top:
        raise ValueError(f"{value} does not fit in {width} bits")
    return word & ~(top << low) | value << low


def update(ip, offset: int, low: int, width: int, value: int) -> None:
    ip.write(offset, set_field(ip.read(offset), low, width, value))


def writable_bits(ip, offset: int) -> int:
    old = ip.read(offset)
    follows = 0xFFFFFFFF
    for pattern in (0x55555555, 0xAAAAAAAA):
        ip.write(offset, pattern)
        follows &= ~(ip.read(offset) ^ pattern)
    ip.write(offset, old)
    return follows & 0xFFFFFFFF


def repeats_every(ip, offset: int, span: int) -> int | None:
    old = ip.read(offset)
    try:
        step = 4
        while offset + step < span:
            seen = []
            for marker in (0x5AFE0001, 0x0BAD0002):
                ip.write(offset, marker)
                seen.append(ip.read(offset + step) == ip.read(offset))
            if all(seen):
                return step
            step *= 2
        return None
    finally:
        ip.write(offset, old)
