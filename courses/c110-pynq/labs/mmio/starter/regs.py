# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 2 exercise: work with registers, and find out what a read-back proves.

`ip` is anything with read(offset) and write(offset, value): a PYNQ driver, a pynq.MMIO, or the
fake hardware the tests use. Fill in the four functions, then run `make test`.
"""


def get_field(word: int, low: int, width: int) -> int:
    """The `width` bits of `word` that start at bit `low`. get_field(0x1002, 12, 1) is 1."""
    raise NotImplementedError


def set_field(word: int, low: int, width: int, value: int) -> int:
    """`word` with that field replaced and every other bit kept.

    Raise ValueError when `value` does not fit. A value that is silently cut to size is the kind
    of bug that costs a day.
    """
    raise NotImplementedError


def update(ip, offset: int, low: int, width: int, value: int) -> None:
    """Change one field of a register and leave its neighbours alone: one read, one write."""
    raise NotImplementedError


def writable_bits(ip, offset: int) -> int:
    """A mask of the bits at `offset` that hold what you write. Put the old value back at the end.

    Write 0x55555555 and then 0xAAAAAAAA, and keep the bits that followed both times. One pattern
    is not enough: a bit stuck at 1 agrees with half of all patterns.

    Use it only on registers you know are safe to scribble on.
    """
    raise NotImplementedError


def repeats_every(ip, offset: int, span: int) -> int | None:
    """The distance at which the block's registers appear again, or None within `span` bytes.

    A small block in a large address range often decodes only its low address bits. Put a marker in
    the writable register at `offset`, look for it at offset + 4, + 8, + 16, + 32 ... and then
    change the marker to be sure. Put the old value back at the end.
    """
    raise NotImplementedError
