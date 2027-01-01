# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The inspector on small images built in Python: good, cut short, and with parts missing."""
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import inspect_image as ii  # noqa: E402
import make_example as mk  # noqa: E402

SMALL = [(n, c, d, load, max(64, size // 1000)) for n, c, d, load, size in mk.PARTS]


def says(parts, cut=0):
    b = mk.bootbin(parts)
    return " ".join(ii.describe("BOOT.BIN", b[: len(b) - cut] if cut else b))


def test_partitions_come_back_in_order():
    parts = ii.read_bootbin(mk.bootbin(SMALL))
    assert [p["name"] for p in parts] == [p[0] for p in SMALL]
    assert [p["core"] for p in parts] == ["a53-0", "pmu", "-", "a53-0", "a53-0", "a53-0"]
    assert parts[2]["device"] == "PL" and parts[5]["load"] == 0x08000000


def test_a_good_image_has_no_complaints():
    assert "WRONG" not in says(SMALL) and "CHECK" not in says(SMALL)


def test_a_missing_bitstream_is_pointed_out():
    assert "no bitstream" in says([p for p in SMALL if p[2] != 2])


def test_missing_firmware_and_uboot_are_pointed_out():
    assert "no partition for the PMU" in says([p for p in SMALL if p[0] != "pmufw.elf"])
    assert "no U-Boot" in says(SMALL[:-1])


def test_a_cut_short_copy_is_wrong():
    assert "cut-short copy" in says(SMALL, cut=500)


def verdict(tmp_path, blob):
    """The word in front of each remark, and the exit code a script would see."""
    f = tmp_path / "file.bin"
    f.write_bytes(blob)
    r = subprocess.run([sys.executable, str(LAB / "inspect_image.py"), str(f)], capture_output=True, text=True, check=False)
    return [ln.split()[0] for ln in r.stdout.splitlines()[1:] if ln.split()[0].isupper()], r.returncode


def test_only_a_broken_file_gives_a_bad_exit_code(tmp_path):
    good, no_pl = mk.bootbin(SMALL), mk.bootbin([p for p in SMALL if p[2] != 2])
    assert verdict(tmp_path, good) == (["OK"], 0)
    assert verdict(tmp_path, no_pl) == (["CHECK"], 0)             # a choice in some projects, so not an error
    assert verdict(tmp_path, good[:-500]) == (["WRONG", "OK"], 1)
    assert verdict(tmp_path, mk.fit({"fdt-1": ("flat_dt", "none", b"d")})) == (["WRONG"], 1)


def test_other_files_are_refused():
    with pytest.raises(ValueError, match="no boot header"):
        ii.read_bootbin(b"\0" * 4096)


def test_fit_image_lists_its_parts_and_needs_a_kernel():
    good = mk.fit({"kernel-1": ("kernel", "gzip", b"k" * 1000), "fdt-1": ("flat_dt", "none", b"d" * 10)})
    assert "kernel-1" in " ".join(ii.describe("image.ub", good))
    assert "no kernel" in " ".join(ii.describe("image.ub", mk.fit({"fdt-1": ("flat_dt", "none", b"d")})))


def test_bit_header():
    field = lambda k, s: k.encode() + (len(s) + 1).to_bytes(2, "big") + s.encode() + b"\0"  # noqa: E731
    bit = (b"\x00\x09\x0f\xf0\x0f\xf0\x0f\xf0\x0f\xf0\x00\x00\x01" + field("a", "top;UserID=0xFFFFFFFF")
           + field("b", "xczu48dr-ffvg1517-2-e") + field("c", "2026/12/01") + field("d", "12:00:00")
           + b"e" + (256).to_bytes(4, "big") + b"\0" * 256)
    info = ii.read_bit(bit)
    assert info["b"] == "xczu48dr-ffvg1517-2-e" and info["bytes"] == 256
