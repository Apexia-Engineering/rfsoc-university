# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The calculator against the clocks recorded in published designs, and the limits in PG269 and DS926."""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import rfdc_config as rc  # noqa: E402
import tile_state  # noqa: E402

ROWS = list(csv.DictReader(line for line in (LAB / "public_designs.csv").read_text().splitlines() if line[0] != "#"))
KNOWN = {line for line in (LAB / "known_params.txt").read_text().splitlines() if line and line[0] != "#"}


@pytest.mark.parametrize("row", ROWS, ids=lambda r: f"{r['design']}, {r['kind']}")
def test_public_designs(row):
    c = rc.Config(row["kind"], float(row["fs_msps"]), int(row["factor"]), int(row["words"]), row["mode"], row["quad"] == "1")
    assert c.clock == pytest.approx(float(row["clock_mhz"]), abs=1e-6)
    assert rc.problems(c) == []


def test_base_overlay_in_full():
    """ADC: 8 samples on each of two 128-bit streams. DAC: 8 I/Q pairs on one 256-bit stream."""
    adc, dac = rc.Config("adc", 4915.2, 2, 8), rc.Config("dac", 4915.2, 2, 16)
    assert (adc.streams, adc.samples_per_clock, adc.clock) == (2, 8, 307.2)
    assert (dac.streams, dac.samples_per_clock, dac.clock) == (1, 8, 307.2)
    assert adc.usable == pytest.approx(1966.08)
    assert rc.outclk_divider(adc) == 16
    first, *others = rc.tile_pll("adc", 4915.2, 491.52)
    assert first == (1, 20, 2, 9830.4)
    assert {m for _, _, m, _ in others} == {2}, "only an output divider of 2 puts the VCO in range"


def test_this_course():
    adc, dac = rc.Config("adc", 4915.2, 16, 1), rc.Config("dac", 4915.2, 16, 2)
    assert adc.clock == dac.clock == pytest.approx(307.2)
    assert adc.samples_per_clock == dac.samples_per_clock == 1
    assert adc.usable == pytest.approx(245.76)
    assert [c.words for c in rc.legal(adc)] == list(range(1, 13))
    assert [c.words for c in rc.legal(dac)] == [2, 4, 6, 8, 10, 12, 14, 16]


def test_the_factor_of_two():
    """The same number of words means twice the clock on a stream that carries I and Q together."""
    assert rc.Config("dac", 4915.2, 16, 2).clock == 2 * rc.Config("adc", 4915.2, 16, 2).clock
    assert rc.Config("adc", 2457.6, 8, 2, quad=True).clock == 2 * rc.Config("adc", 2457.6, 8, 2).clock


def test_limits():
    assert any("614" in p for p in rc.problems(rc.Config("adc", 4915.2, 2, 4)))            # 614.4 MHz
    assert any("even" in p for p in rc.problems(rc.Config("dac", 4915.2, 16, 3)))
    assert any("does not exist" in p for p in rc.problems(rc.Config("adc", 4915.2, 7, 1)))
    assert any("2500" in p for p in rc.problems(rc.Config("adc", 4915.2, 16, 1, quad=True)))
    assert any("do not fit" in p for p in rc.problems(rc.Config("adc", 4915.2, 1, 16)))
    assert rc.tile_pll("dac", 7372.8, 491.52) == []                                        # the DAC's hole
    assert rc.tile_pll("adc", 5000.0, 491.52) == []
    assert rc.tile_pll("adc", 4000.0, 500.0)[0] == (1, 24, 3, 12000.0)


def generic(name: str) -> str:
    name = re.sub(r"^(ADC|DAC)[0-3]_", r"\1n_", name)
    return re.sub(r"(?<=[A-Za-z])[0-3]{2}(?=$|_)", "yz", name)


def test_tcl_uses_names_that_exist():
    for c, block in ((rc.Config("adc", 4915.2, 16, 1), 2), (rc.Config("dac", 4915.2, 16, 2), 0)):
        text = rc.tcl(c, 2, block)
        names = re.findall(r"CONFIG\.(\w+)", text)
        assert len(names) >= 10
        assert {generic(n) for n in names} <= KNOWN


def test_block_design_agrees():
    """The Vivado lab next door must use real names, and the values this calculator gives."""
    text = (LAB.parent / "rfdc-bd/scripts/rfdc_4x2.tcl").read_text()
    got = dict(re.findall(r"CONFIG\.((?:ADC|DAC)\w+) \{([^}]*)\}", text))
    assert got and {generic(n) for n in got} <= KNOWN
    for kind, words, blocks in (("adc", 1, ("00", "02", "20", "22")), ("dac", 2, ("00", "20"))):
        c = rc.Config(kind, 4915.2, 16, words)
        for tb in blocks:
            want = dict(re.findall(r"CONFIG\.(\w+) \{([^}]*)\}", rc.tcl(c, int(tb[0]), int(tb[1]))))
            assert {k: got.get(k) for k in want} == want, tb


def test_tile_state():
    assert tile_state.explain(6)[0] == "clocks" and tile_state.explain(14)[0] == "stream reset"
    assert [tile_state.explain(s)[0] for s in range(16)].count("clocks") == 5
    with pytest.raises(ValueError):
        tile_state.explain(0xFFFFFFFF)
