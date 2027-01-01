# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""addr_check.py: the map against itself, the fault codes, and ELF files written here byte by byte."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import addr_check as ac  # noqa: E402

RF = [(0xA0000000, 0xA000FFFF, "build_info"), (0xA0040000, 0xA004FFFF, "axi_dma"), (0xA0080000, 0xA00BFFFF, "rfdc")]


def elf(path, core, loads, symbols=()):
    """The smallest file with program headers and a symbol table that readelf accepts."""
    wide = core == "a53"
    strings, entries = b"\0", b"\0" * (24 if wide else 16)
    for name, addr, size in symbols:
        at = len(strings)
        strings += name.encode() + b"\0"
        entries += struct.pack("<IBBHQQ", at, 0x11, 0, 1, addr, size) if wide else struct.pack("<IIIBBH", at, addr, size, 0x11, 0, 1)
    eh, ph, sh = (64, 56, 64) if wide else (52, 32, 40)
    off = eh + ph * len(loads)
    sym_at, str_at, sh_at = off, off + len(entries), off + len(entries) + len(strings)
    ident = b"\x7fELF" + bytes([2 if wide else 1, 1, 1]) + b"\0" * 9
    head = struct.pack("<HHIQQQIHHHHHH" if wide else "<HHIIIIIHHHHHH", 2, 183 if wide else 40, 1, 0, eh, sh_at, 0, eh, ph, len(loads), sh, 3, 2)
    segs = b"".join(struct.pack("<IIQQQQQQ", 1, 7, 0, a, a, 0, n, 64) if wide else struct.pack("<IIIIIIII", 1, 0, a, a, 0, n, 7, 64) for a, n in loads)
    form = "<IIQQQQIIQQ" if wide else "<IIIIIIIIII"
    secs = struct.pack(form, *[0] * 10) + struct.pack(form, 0, 2, 0, 0, sym_at, len(entries), 2, 1, 8, 24 if wide else 16) \
        + struct.pack(form, 0, 3, 0, 0, str_at, len(strings), 0, 0, 1, 0)
    path.write_bytes(ident + head + segs + entries + strings + secs)
    return ac.read_elf(path)


def test_the_regions_follow_each_other_without_a_gap_or_an_overlap():
    for (_, last, *_), (first, *_) in zip(ac.REGIONS, ac.REGIONS[1:]):
        assert first == last + 1


@pytest.mark.parametrize("addr,mapping,part", [
    (0x0, ac.CACHED, "DDR"), (0xA0040034, ac.DEVICE, "HPM0_FPD"), (0xFF010000, ac.DEVICE, "UART"),
    (0xF0000000, ac.FAULT, "reserved"), (0x800000000, ac.CACHED, "high"), (0xFFFC0000, ac.CACHED, "on-chip"),
])
def test_where(addr, mapping, part):
    w = ac.where(addr)
    assert w.mapping == mapping and part in w.region


def test_who_answers():
    assert ac.where(0xA0040034, RF).block == "axi_dma"
    assert ac.where(0xA0050000, RF).block is None and "no block" in str(ac.where(0xA0050000, RF))


@pytest.mark.parametrize("esr,far,words", [
    (0x96000010, 0xA0050000, ["data abort", "read from 0xA0050000", "no block", "external abort"]),
    (0x96000046, 0xF4000000, ["write to", "reserved", "translation fault, level 2"]),
    (0x96000021, 0xA0000002, ["alignment"]),
    (0x86000006, 0xFA000000, ["instruction abort", "jump to"]),
    (0xBE000000, 0, ["SError", "no address", "last writes"]),
])
def test_fault(esr, far, words):
    text = "\n".join(ac.fault(esr, far, RF))
    for w in words:
        assert w in text


def test_two_programs_on_the_same_memory(tmp_path):
    a = elf(tmp_path / "a53.elf", "a53", [(0x0, 0x20000)])
    b = elf(tmp_path / "r5.elf", "r5", [(0x0, 0x500), (0x100000, 0x8000)])      # its first part is in its own TCM
    assert ac.check_elfs([a, b], []) == []
    big = elf(tmp_path / "big.elf", "a53", [(0x0, 0x104000)])
    assert ac.check_elfs([big, b], []) == ["r5.elf and big.elf both use 0x100000 to 0x103FFF"]


def test_a_program_linked_into_the_pl(tmp_path):
    e = elf(tmp_path / "x.elf", "a53", [(0xA0000000, 0x1000)])
    assert "PL through" in ac.check_elfs([e], [])[0]


def test_buffers(tmp_path):
    a = elf(tmp_path / "a.elf", "a53", [(0x0, 0x10000)], [("good", 0x4000, 4096), ("late", 0x5010, 4096), ("odd", 0x6000, 1000)])
    assert ac.check_elfs([a], ["good"]) == []
    assert "starts 16 bytes" in ac.check_elfs([a], ["late"])[0]
    assert ac.check_elfs([a], ["odd"]) == ["a.elf: odd ends 40 bytes into a cache line, and something else may live in the rest"]
    r = elf(tmp_path / "r.elf", "r5", [(0x100000, 0x10000)], [("late", 0x105020, 4096)])
    assert ac.check_elfs([r], ["late"]) == []      # 32 bytes is a whole line on the R5
    assert ac.check_elfs([r], ["nobody"]) == ["no buffer called nobody"]
