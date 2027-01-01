# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Every way an .fpg goes wrong on its way to the board, made on purpose."""
import gzip
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB.parent / "sim-board")]
import fpg_check  # noqa: E402
import make_fpg  # noqa: E402


@pytest.fixture(scope="session")
def good():
    return make_fpg.build()


def report(tmp_path, data, dtbo=None):
    f = tmp_path / "d.fpg"
    f.write_bytes(data)
    if dtbo is not None:
        (tmp_path / "d.dtbo").write_bytes(b"\xd0" * dtbo)
    rep = fpg_check.check(f)
    return rep, [what for ok, what, _ in rep if ok is False]


def test_a_good_file_passes(tmp_path, good):
    rep, bad = report(tmp_path, good, dtbo=72)
    assert bad == [] and "empty, as it should be" in str(rep)


def test_cut_short(tmp_path, good):
    rep, bad = report(tmp_path, good[:-2000])
    assert bad == ["payload"] and "stops early" in str(rep)


def test_a_web_page_is_not_an_fpg(tmp_path):
    rep, bad = report(tmp_path, b"<!DOCTYPE html>\n" + b"<p>page</p>\n" * 9000)
    assert bad == ["header"] and "not an .fpg" in str(rep)


def test_header_only(tmp_path):
    _, bad = report(tmp_path, make_fpg.header())
    assert bad == ["header"]


def test_one_flipped_bit(tmp_path, good):
    """Flip one bit of the configuration data, pack it again: only the checksum can tell."""
    head, _, packed = good.partition(b"?quit\n")
    data = bytearray(gzip.decompress(packed))
    data[20_000_000] ^= 1
    _, bad = report(tmp_path, head + b"?quit\n" + gzip.compress(bytes(data), 1))
    assert bad == ["checksum"]


def test_a_build_that_never_ran(tmp_path, good):
    """The right length, all zeros: what a script leaves behind when Vivado made nothing."""
    head, _, _ = good.partition(b"?quit\n")
    _, bad = report(tmp_path, head + b"?quit\n" + gzip.compress(bytes(make_fpg.BIN_BYTES), 1))
    assert bad == ["chip ID", "checksum"]


def test_another_chip(tmp_path, good):
    head, quit_line, packed = good.partition(b"?quit\n")
    _, bad = report(tmp_path, head.replace(b"rfsoc4x2:xczu48dr", b"zcu216:xczu49dr") + quit_line + packed)
    assert bad == ["chip ID"]


def test_converters_need_a_dtbo(tmp_path, good):
    with_rfdc = good.replace(b"?meta\t77777\t77777\tsystem", b"?meta\trfdc\txps:rfdc\ttile224\ton\n?meta\t77777\t77777\tsystem", 1)
    assert report(tmp_path, with_rfdc)[1] == ["dtbo"], "no .dtbo at all"
    assert report(tmp_path, with_rfdc, dtbo=72)[1] == ["dtbo"], "an empty one"
    assert report(tmp_path, with_rfdc, dtbo=2368)[1] == []


@pytest.mark.skipif("CASPER_TUTORIALS" not in os.environ, reason="set CASPER_TUTORIALS to a clone of tutorials_devel")
def test_the_real_prebuilt_files():
    files = sorted(Path(os.environ["CASPER_TUTORIALS"]).glob("rfsoc/**/*.fpg"))
    assert len(files) > 15
    for f in files:
        assert not fpg_check.check(f).failed, f"{f.name}\n{fpg_check.check(f)}"
