# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Put a new boot image on the card so that the board boots whenever the power fails.

Your file. The version below is `cp new.bin BOOT.BIN`, and it works every time you test it on
your desk. `make test` pulls the plug after every step.

`card` has five methods:
    card.names()              the files on the card
    card.read(name)           bytes
    card.write(name, data)    may be cut short: then the first part of the data is on the card
    card.rename(old, new)     replaces `new`. Inside, the old `new` goes first and then the name
                              changes, so for a moment there is no `new` at all
    card.delete(name)
"""
from __future__ import annotations

import bootimg  # noqa: F401    bootimg.rom_error(image) and bootimg.partitions(image) will help


def install(card, image: bytes) -> None:
    """Raise ValueError for an image that is not complete, and OSError if the card does not
    return what was written. In both cases BOOT.BIN stays as it was."""
    card.write("BOOT.BIN", image)
