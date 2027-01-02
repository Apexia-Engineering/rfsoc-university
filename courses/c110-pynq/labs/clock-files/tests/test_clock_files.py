# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The register file reader, on files built here field by field, and the wrong-reference arithmetic."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import clock_error as ce  # noqa: E402
import tics  # noqa: E402


def lmx(n=320, r=10, code=5, seg1=1, r0=0x241C, mash=0, num=0, double=0):
    """An LMX2594 file with only the fields the decoder reads, like the 4x2's 491.52 MHz plan."""
    v = {34: n >> 16, 36: n & 0xFFFF, 11: r << 4, 12: 1, 10: 1 << 7, 9: double << 12, 75: code << 6, 31: seg1 << 14,
         37: 1 << 8, 44: mash, 43: num, 39: 1000, 45: 0, 46: 0, 0: r0}
    return [(a << 16) | v.get(a, 0) for a in range(112, -1, -1)]


def lmk(n=192, divs=(10, 2, 10, 10, 20, 1, 10)):
    v = {0x166: n >> 16, 0x167: n >> 8 & 0xFF, 0x168: n & 0xFF, 0x160: 0, 0x161: 25, 0x162: 2 << 5, 0x13A: 1, 0x13B: 0x40}
    for k, d in enumerate(divs):
        v[0x100 + 8 * k], v[0x106 + 8 * k], v[0x107 + 8 * k] = d, 0, int(k not in (1, 5))
    return [(a << 8) | x for a, x in v.items()]


def test_the_4x2_plan_decodes():
    d = tics.decode_lmx(lmx(), 245.76)
    assert d["pd"] == pytest.approx(24.576) and d["vco"] == pytest.approx(7864.32)
    assert d["out"] == {"A": pytest.approx(491.52), "B": pytest.approx(491.52)}
    assert tics.check_lmx(lmx(), 245.76, 491.52) == []
    twice = tics.decode_lmx(lmx(n=160, double=1), 245.76)        # the input doubler
    assert twice["pd"] == pytest.approx(49.152) and twice["vco"] == pytest.approx(7864.32)
    d = tics.decode_lmk(lmk(), 160.0)
    assert d["vco"] == pytest.approx(2457.6) and d["sysref"] == pytest.approx(7.68)
    assert d["outs"] == {0: pytest.approx(245.76), 4: pytest.approx(245.76), 6: pytest.approx(245.76),
                         8: pytest.approx(122.88), 12: pytest.approx(245.76)}


@pytest.mark.parametrize(("words", "osc", "label", "says"), [
    (lmx(), 245.76, 500.0, "output A makes 491.5200"),
    (lmx(), 122.88, 491.52, "the VCO would have to run at 3932.16"),
    (lmx(r0=0x2414), 245.76, 491.52, "FCAL_EN = 0"),
    (lmx(r0=0x241D), 245.76, 491.52, "powered down"),
    (lmx(n=480), 245.76, 737.28, "at or below 11500"),
    (lmx()[1:], 245.76, 491.52, "R112 down to R0"),
    (lmx()[::-1], 245.76, 491.52, "R112 down to R0"),
])
def test_each_mistake_is_named(words, osc, label, says):
    assert any(says in b for b in tics.check_lmx(words, osc, label))


def test_strict_reading():
    good = "R1\t0x010809\nR0\t0x00241C\n"
    assert tics.read_words(good) == [0x010809, 0x00241C]
    for text, says in (("R0\t0x00241c\n", "lower-case"), ("LMX2594\n" + good, "0 hex numbers"), (good + "\n", "0 hex numbers"),
                       ("R0\t0x241C\n", "not a 24-bit word")):
        with pytest.raises(tics.FileError, match=says):
            tics.read_words(text)
    assert tics.as_xrfclk_reads("R0\t0x00241c") == 0x241, "xrfclk silently sends a different word"


def test_names():
    assert tics.chip_and_label("/a/LMX2594_491.52.txt") == ("lmx2594", 491.52)
    for name in ("LMX2594-491.52.txt", "LMX2594_491M52.txt"):
        with pytest.raises(tics.FileError):
            tics.chip_and_label(name)


@pytest.mark.parametrize("want", [245.76, 409.6, 368.64, 614.4, 983.04, 3932.16])
def test_retune_makes_what_it_says(want, tmp_path):
    words = tics.retune_lmx(lmx(), 245.76, want)
    assert tics.check_lmx(words, 245.76, want) == []
    changed = {a >> 16 for a, b in zip(words, lmx()) if a != b}
    assert changed <= {31, 34, 36, 37, 75}
    p = tmp_path / f"LMX2594_{want}.txt"
    p.write_text(tics.write_lmx(words))
    assert tics.describe(p, 245.76)[1] == []


def test_retune_refuses_what_it_cannot_make():
    with pytest.raises(tics.FileError, match="TICS Pro"):
        tics.retune_lmx(lmx(), 245.76, 500.0)
    with pytest.raises(tics.FileError, match="TICS Pro"):
        tics.retune_lmx(lmx(), 245.76, 1446.912)       # only /8 fits, and it needs a VCO at 11575 MHz: too fast for /8
    with pytest.raises(tics.FileError, match="fractional"):
        tics.retune_lmx(lmx(mash=3, num=1), 245.76, 245.76)


def test_a_loopback_cannot_see_a_wrong_reference():
    fs = ce.true_rate(500.0)
    assert fs == pytest.approx(5000)
    sent, back = ce.loopback_reading(1300.0, fs)
    assert sent == pytest.approx(1322.43, abs=0.01) and back == pytest.approx(1300.0)
    assert ce.reading(1300.0, fs) == pytest.approx(1277.95, abs=0.01)
    n = 16_000_000
    assert ce.rate_from_time(n, n / 312.5e6) * 16 == pytest.approx(5000)
