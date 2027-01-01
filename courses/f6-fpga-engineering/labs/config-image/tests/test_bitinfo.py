# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""bitinfo on small made-up files with the real layout. No AMD file is needed."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import bitinfo  # noqa: E402


def make(part: str = "xczu48dr-ffvg1517-2-e", body: bytes | None = None, length: int | None = None) -> bytes:
    """A .bit file: a 9-byte field, the number 1, four text fields, then the data."""
    def text(key: bytes, s: str) -> bytes:
        b = s.encode() + b"\0"
        return key + struct.pack(">H", len(b)) + b

    if body is None:
        body = b"\xff" * 80 + bitinfo.SYNC + b"\x20\0\0\0" * 100
    head = struct.pack(">H", 9) + b"\x0f\xf0" * 4 + b"\0" + struct.pack(">H", 1)
    head += text(b"a", "top;UserID=0XFFFFFFFF;Version=2026.1") + text(b"b", part) + text(b"c", "2026/12/31") + text(b"d", "21:03:00")
    return head + b"e" + struct.pack(">I", len(body) if length is None else length) + body


def test_reads_the_header():
    h = bitinfo.parse(make())
    assert (h["design"], h["part"], h["tool"], h["sync_at"]) == ("top", "xczu48dr-ffvg1517-2-e", "2026.1", 80)
    assert h["present"] == h["length"] == 484


def test_a_short_copy_is_caught():
    whole = make()
    h = bitinfo.parse(whole[:-100])
    assert any("broken download" in c for c in bitinfo.checks(h))


def test_not_a_bitstream():
    with pytest.raises(bitinfo.BadFile):
        bitinfo.parse(b"<html>404 not found</html>")
    with pytest.raises(bitinfo.BadFile):
        bitinfo.parse(b"\0")


@pytest.mark.parametrize(("board", "words"), [
    ("xczu49dr-ffvf1760-2-e", "the chip will refuse it"),
    ("xczu48dr-fsvg1517-2-e", "wrong places"),
    ("xczu48dr-ffvg1517-1-e", "faster chip than you have"),
])
def test_wrong_chip(board, words):
    assert any(words in c for c in bitinfo.checks(bitinfo.parse(make()), board))


def test_the_right_chip_says_nothing_about_parts():
    body = b"\xff" * 80 + bitinfo.SYNC + b"\0" * (bitinfo.BITS["xczu48dr"] // 8 - 84)
    assert bitinfo.checks(bitinfo.parse(make(body=body)), "xczu48dr-ffvg1517-2-e") == []


def test_load_times():
    bits = bitinfo.BITS["xczu48dr"]
    assert bits / 25e6 == pytest.approx(11.02, abs=0.01)
    assert bits / (32 * 200e6) * 1000 == pytest.approx(43.0, abs=0.1)
    assert bits // 8 == 34_437_356
    printed = bitinfo.times(bits)
    assert "18.4 s" in printed and "11.0 s" in printed and "43.0 ms" in printed
