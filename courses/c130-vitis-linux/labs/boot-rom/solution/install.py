# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Put a new boot image on the card so that the board boots whenever the power fails."""
from __future__ import annotations

import bootimg

NEW, GOLDEN, SPARE = "BOOT.BIN", "BOOT0001.BIN", "BOOT.NEW"


def sound(image: bytes) -> bool:
    """A header that the boot ROM accepts, a table with correct checksums, and all of the data."""
    if bootimg.rom_error(image):
        return False
    table = bootimg.partitions(image)
    return bool(table) and all(p.header_ok and p.start + p.size <= len(image) for p in table)


def put(card, name: str, image: bytes) -> None:
    """Write under a name that nobody boots from, read it back, and only then give it its name."""
    card.write(SPARE, image)
    if card.read(SPARE) != image:
        card.delete(SPARE)
        raise OSError("the card did not keep what was written")
    card.rename(SPARE, name)


def install(card, image: bytes) -> None:
    if not sound(image):
        raise ValueError("not a complete boot image: the card is left as it was")
    if GOLDEN not in card.names() or not sound(card.read(GOLDEN)):
        put(card, GOLDEN, card.read(NEW))           # first update ever: keep what works today
    put(card, NEW, image)
