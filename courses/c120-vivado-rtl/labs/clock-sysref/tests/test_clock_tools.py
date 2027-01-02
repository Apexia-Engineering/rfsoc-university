# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""clock_file.py on register values of the RFSoC 4x2's plans, and sysref.py on PG269's own example."""
from __future__ import annotations

import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import clock_file as cf  # noqa: E402
import sysref as sr  # noqa: E402


def lmk(div, sysref, r2, p, n, vco):
    """A register list with only the fields that set frequencies."""
    regs = {0x100 + 8 * k: d for k, d in enumerate(div)}
    regs |= {0x138: vco << 5, 0x13A: sysref >> 8, 0x13B: sysref & 0xFF, 0x160: r2 >> 8, 0x161: r2 & 0xFF,
             0x162: p << 5, 0x166: n >> 16, 0x167: n >> 8 & 0xFF, 0x168: n & 0xFF}
    return [a << 8 | d for a, d in regs.items()]


def lmx(n, r, pre, chdiv_code):
    return [w << 16 | v for w, v in {9: 0, 10: 1 << 7, 11: r << 4, 12: pre, 34: 0, 36: n, 38: 0, 39: 1, 42: 0, 43: 0,
                                     45: 0, 46: 0, 75: chdiv_code << 6}.items()]


def test_base_overlay_plan():
    a = cf.lmk04828(lmk([10, 10, 10, 10, 20, 10, 10], 320, 25, 2, 192, 0))
    assert a.vco == pytest.approx(2457.6) and a.notes == []
    assert a.outputs["CLKout0"] == pytest.approx(245.76) and a.outputs["CLKout8"] == pytest.approx(122.88)
    assert a.outputs["SYSREF"] == pytest.approx(7.68)
    b = cf.lmx2594(lmx(320, 10, 1, 5), a.outputs["CLKout0"])
    assert b.vco == pytest.approx(7864.32) and b.outputs["RFoutA"] == pytest.approx(491.52) and b.notes == []


def test_500_mhz_plan():
    a = cf.lmk04828(lmk([6] * 7, 600, 32, 2, 300, 1))
    assert (a.vco, a.outputs["CLKout0"], a.outputs["SYSREF"]) == pytest.approx((3000, 500, 5)) and a.notes == []
    b = cf.lmx2594(lmx(160, 5, 2, 5), 500.0)
    assert b.outputs["RFoutB"] == pytest.approx(500)


def test_files_that_do_not_belong_together():
    """A 491.52 MHz file expects 245.76 MHz. Fed with 500 MHz it asks for a VCO that does not exist."""
    b = cf.lmx2594(lmx(320, 10, 1, 5), 500.0)
    assert b.vco == pytest.approx(16000) and "cannot run" in b.notes[0]


def test_name_is_checked(tmp_path):
    f = tmp_path / "LMX2594_737.0.txt"
    f.write_text("\n".join(f"R{w >> 16}\t0x{w:06X}" for w in lmx(72, 1, 1, 4)))
    res = cf.read(f, 122.88)
    assert res.outputs["RFoutA"] == pytest.approx(737.28)
    assert res.notes == ["the name says 737.0 MHz, and no output makes it"]


def test_sysref_rules():
    fs, pl = [F("3932.16"), F("4915.2")], [F("307.2")]
    assert sr.limit(fs, []) == F("61.44")                                  # PG269's example
    assert sr.problems(F("7.68"), fs, pl) == []
    assert F("7.68") in sr.legal(fs, pl) and max(sr.legal(fs, pl)) < 10
    assert all(sr.problems(f, fs, pl) == [] for f in sr.legal(fs, pl))
    assert len(sr.problems(F(10), [F("4915.2")], pl)) == 3
    assert "not below 10" in sr.problems(F("12.288"), [F("4915.2")], pl)[0]
    assert "below 0.4" in sr.problems(F("0.3"), [F("4915.2")], pl)[0]
    assert sr.problems(F(5), [F(4000)], [F(500)]) == []
