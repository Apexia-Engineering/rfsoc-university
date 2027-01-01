# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Each fault must be named, and the first finding must be the one to fix."""
import shutil
import struct
import sys
import types
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import doctor  # noqa: E402

HWH = LAB.parent / "hwh" / "example.hwh"        # a made-up design: xczu48dr, Jan 5 2026, 09:12:40


def bit_file(part="xczu48dr-ffvg1517-2-e", date="2026/01/05", time="09:58:03") -> bytes:
    """A made-up .bit header in the real layout."""
    out = struct.pack(">H", 9) + bytes(9) + struct.pack(">H", 1)
    for key, text in zip(b"abcd", ("demo_wrapper;UserID=0XFFFFFFFF;Version=2025.2", part, date, time), strict=True):
        raw = text.encode() + b"\0"
        out += bytes([key]) + struct.pack(">H", len(raw)) + raw
    return out + b"e" + struct.pack(">I", 4) + bytes(4)


@pytest.fixture
def pair(tmp_path):
    (tmp_path / "x.bit").write_bytes(bit_file())
    shutil.copy(HWH, tmp_path / "x.hwh")
    return tmp_path / "x.bit"


def test_a_good_pair(pair, capsys):
    assert doctor.main([str(pair)]) == 0
    assert capsys.readouterr().out.startswith("ok ")


@pytest.mark.parametrize("make,words", [
    (lambda b: b.with_suffix(".hwh").unlink(), "x.hwh is not there"),
    (lambda b: b.unlink(), "x.bit is not there"),
    (lambda b: b.write_bytes(bit_file(part="xczu28dr-ffvg1517-2-e")), "different devices"),
    (lambda b: b.write_bytes(bit_file(time="08:00:00")), "newer than the .bit"),
    (lambda b: b.write_bytes(b"version https://git-lfs.github.com/spec/v1\noid sha256:0\nsize 34437477\n"), "Git LFS"),
])
def test_bad_files(pair, make, words):
    make(pair)
    found = doctor.files(pair)
    assert len(found) == 1 and words in found[0]


def test_stale_metadata(pair):
    hwh = pair.with_suffix(".hwh")
    loaded = doctor.handoff.ip_dict(doctor.ElementTree.parse(hwh).getroot())
    loaded["ddr"] = {"phys_addr": None}                     # PYNQ lists memory with no address here
    assert doctor.metadata(loaded, hwh) == []
    hwh.write_text(hwh.read_text().replace("0xA0040000", "0xA0090000").replace("0xA004FFFF", "0xA009FFFF"))
    found = doctor.metadata(loaded, hwh)
    assert "leds_gpio is at 0xA0040000" in found[0] and "0xA0090000 in the .hwh" in found[0]
    assert "old metadata" in found[-1]
    del loaded["btns_gpio"]
    assert any("btns_gpio is in the .hwh but not" in x for x in doctor.metadata(loaded, hwh))


@pytest.mark.parametrize("status,control,words", [
    (0x0000, 1, "waiting for data or for TLAST"),
    (0x1002, 1, "idle"),
    (0x0001, 0, "stopped"),
    (0x4011, 0, "longer than the buffer"),
    (0x4021, 0, "memory side answered"),
    (0x4041, 0, "leads nowhere"),
])
def test_dma_words(status, control, words):
    assert words in doctor.dma_state(status, control)


def test_a_dma_that_was_never_used_is_not_stuck():
    assert doctor.dma_state(0x0000, 1, length=0).startswith("ready")
    assert doctor.dma_state(0x0000, 1, length=65536).startswith("waiting")


def test_which_bitstream_is_in_the_chip():
    state = types.SimpleNamespace(bitfile_name="/x/base.bit", bitfile_hash="aa")
    assert doctor.in_chip("aa", state) == []
    assert "/x/base.bit" in doctor.in_chip("bb", state)[0]
    assert "nothing" in doctor.in_chip("aa", None)[0]


def test_a_short_packet_is_not_called_finished():
    assert "finished early: 4096 of 65536" in doctor.dma_state(0x1002, 1, length=4096, asked=65536)


def test_the_first_finding_is_the_one_to_fix():
    text = doctor.order_of_work({"files": [], "loaded": ["a"], "dma": ["b"]})
    assert [x[:4] for x in text.splitlines() if not x.startswith("   ")] == ["ok  ", "FIX ", "then"]
