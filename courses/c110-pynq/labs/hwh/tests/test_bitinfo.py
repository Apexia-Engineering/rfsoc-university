# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import struct
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import bitinfo  # noqa: E402

ROOT = ElementTree.parse(LAB / "example.hwh").getroot()  # xczu48dr, Jan 5 2026, 09:12:40


def header(part="xczu48dr-ffvg1517-2-e", date="2026/01/05", time="09:58:03"):
    """A made-up .bit header in the real layout, with four bytes of 'configuration data'."""
    out = struct.pack(">H", 9) + bytes(9) + struct.pack(">H", 1)
    for key, text in zip(b"abcd", ("capture_demo_wrapper;UserID=0XFFFFFFFF;Version=2025.2", part, date, time), strict=True):
        raw = text.encode() + b"\0"
        out += bytes([key]) + struct.pack(">H", len(raw)) + raw
    return out + b"e" + struct.pack(">I", 4) + bytes(4)


def test_header():
    bit = bitinfo.read_bit_header(header())
    assert bit["part"] == "xczu48dr-ffvg1517-2-e" and bit["time"] == "09:58:03" and bit["bytes"] == "4"
    with pytest.raises(ValueError, match="not a Vivado"):
        bitinfo.read_bit_header(bytes(64))


def test_a_matching_pair():
    assert bitinfo.compare(bitinfo.read_bit_header(header()), ROOT) == []


@pytest.mark.parametrize("change,words", [
    ({"part": "xczu28dr-ffvg1517-2-e"}, "different devices"),
    ({"part": "xczu48dr-ffvg1517-1-e"}, "different speed grades"),
    ({"time": "08:30:00"}, "newer than the .bit"),
    ({"date": "2026/01/19"}, "older one"),
])
def test_pairs_that_do_not_match(change, words):
    worries = bitinfo.compare(bitinfo.read_bit_header(header(**change)), ROOT)
    assert len(worries) == 1 and words in worries[0]
