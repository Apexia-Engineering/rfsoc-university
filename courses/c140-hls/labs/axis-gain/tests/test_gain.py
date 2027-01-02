# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 3: the stream kernel against a model of a DMA, and the register map rules."""
from __future__ import annotations

import sys
from pathlib import Path

import hlslab

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import regmap  # noqa: E402


def test_packets_arrive_whole() -> None:
    done = hlslab.build(__file__, ["gain.cpp", "tb_gain.cpp"])()
    assert done.returncode == 0, "\n" + done.stdout + done.stderr


def test_offsets_match_the_maps_in_ug1399() -> None:
    # S_AXILITE Control Register Map: void example(char *a, char *b, char *c), with c read and written
    assert regmap.offsets([("a", 8), ("b", 8), ("c_i", 8), ("c_o", 8)]) == [
        ("a", 0x10, 8), ("b", 0x18, 8), ("c_i", 0x20, 8), ("c_o", 0x28, 8)]
    # S_AXILITE Offset Option: a 64-bit argument at 0x20 leaves 0x2c as the next free offset
    assert regmap.offsets([("d", 64), ("next", 32)], first=0x20)[1][1] == 0x2C


def test_decode() -> None:
    assert regmap.decode(0x4) == ["ap_idle"]
    assert regmap.decode(0xE) == ["ap_done", "ap_idle", "ap_ready"]
