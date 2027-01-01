# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The model of the boot ROM, and an installer that has its plug pulled. SRC=app tests your file."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("SRC", "solution"))]
import bootimg  # noqa: E402
import bootsim  # noqa: E402
import make_cards  # noqa: E402
from install import install  # noqa: E402

PARTS = [("fsbl.elf", 4096), ("bl31.elf", 2048), ("u-boot.elf", 8192)]
OLD, NEW, GOLD = (bootimg.make(PARTS, seed) for seed in (1, 2, 3))


# ---------------------------------------------------------------- the model
def test_checksums_of_a_file_that_bootgen_made():
    """Words printed by AMD's open source bootgen for a file it built from AMD's ZCU208 firmware."""
    header = [0xAA995566, 0x584C4E58, 0x0, 0xFFFC0000, 0x2800, 0x1FAE0, 0x1FAE0, 0x22098, 0x22098, 0x800]
    assert bootimg.checksum(header) == 0xFD15F551
    partition = [0x67EA3, 0x67EA3, 0x67EA3, 0x0, 0x8000000, 0x0, 0x8000000, 0x0, 0x1A780, 0x114, 0x1, 0x0, 0x270, 0x0, 0x4]
    assert bootimg.checksum(partition) == 0xEFEAD90D


@pytest.mark.parametrize("card, ends, file, multiboot", [
    ("good", "boots", "BOOT.BIN", 0), ("bad-header", "silent", None, 1), ("bad-header-with-golden", "boots", "BOOT0001.BIN", 1),
    ("bad-table-with-golden", "boots", "BOOT0001.BIN", 1), ("cut-short-with-golden", "stuck", "BOOT.BIN", 0),
    ("cut-short-sha-with-golden", "boots", "BOOT0001.BIN", 1)])
def test_example_cards(card, ends, file, multiboot):
    r = bootsim.boot(make_cards.cards()[card])
    assert (r.ends, r.file, r.multiboot) == (ends, file, multiboot), "\n".join(r.log)


def test_the_search_goes_on_past_a_missing_file():
    assert bootsim.boot({"boot0003.bin": GOLD}).file == "BOOT0003.BIN"
    assert bootsim.boot({}).ends == "silent"


def test_a_reset_keeps_the_offset():
    files = {"BOOT.BIN": NEW, "BOOT0001.BIN": GOLD}
    assert bootsim.boot(files).file == "BOOT.BIN"
    assert bootsim.boot(files, multiboot=1).file == "BOOT0001.BIN"


# ---------------------------------------------------------------- the installer
class PowerCut(Exception):
    pass


class Card:
    """A card whose power goes off after `steps` steps. A write has three: nothing, half, all."""

    def __init__(self, files: dict[str, bytes], steps: int | None = None, bad_block: bool = False):
        self.files, self.steps, self.bad_block = dict(files), steps, bad_block

    def _step(self) -> None:
        if self.steps is not None:
            if self.steps == 0:
                raise PowerCut
            self.steps -= 1

    def names(self):
        return sorted(self.files)

    def read(self, name):
        return self.files[name]

    def write(self, name, data):
        for end in (0, len(data) // 2, len(data)):
            self._step()
            self.files[name] = bytes(data[:end])
        if self.bad_block:
            self.files[name] = data[:-9] + bytes([data[-9] ^ 1]) + data[-8:]

    def rename(self, old, new):
        if old not in self.files:
            raise FileNotFoundError(old)
        self._step()
        self.files.pop(new, None)
        self._step()
        self.files[new] = self.files.pop(old)

    def delete(self, name):
        self._step()
        del self.files[name]


def test_the_new_image_is_installed():
    card = Card({"BOOT.BIN": OLD, "BOOT0001.BIN": GOLD})
    install(card, NEW)
    assert card.files["BOOT.BIN"] == NEW and card.files["BOOT0001.BIN"] == GOLD


@pytest.mark.parametrize("golden", [True, False])
def test_the_plug_is_pulled_at_every_step(golden):
    start = {"BOOT.BIN": OLD, **({"BOOT0001.BIN": GOLD} if golden else {})}
    for steps in range(100):
        card = Card(start, steps)
        try:
            install(card, NEW)
        except PowerCut:
            r = bootsim.boot(card.files)
            assert r.ends == "boots", f"power cut after step {steps}:\n" + "\n".join(r.log)
        else:
            break
    assert card.files["BOOT.BIN"] == NEW
    assert bootsim.boot({k: v for k, v in card.files.items() if k != "BOOT.BIN"}).ends == "boots", "no golden image"


@pytest.mark.parametrize("bad", [NEW[:-5000], b"\0" + NEW[1:0x20] + b"\0" * 64 + NEW[0x60:], b"", NEW[:0x1140] + b"\1" + NEW[0x1141:]],
                         ids=["cut-short", "no-header", "empty", "bad-table"])
def test_a_broken_image_is_refused(bad):
    card = Card({"BOOT.BIN": OLD, "BOOT0001.BIN": GOLD})
    with pytest.raises(ValueError):
        install(card, bad)
    assert card.files["BOOT.BIN"] == OLD


def test_a_card_that_does_not_keep_its_data():
    card = Card({"BOOT.BIN": OLD, "BOOT0001.BIN": GOLD}, bad_block=True)
    with pytest.raises(OSError):
        install(card, NEW)
    assert card.files["BOOT.BIN"] == OLD
