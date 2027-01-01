# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The capstone's acceptance tests: your plan passes every check, and the review itself can be trusted."""
import json
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import check_plan as cp  # noqa: E402

MINE = LAB / os.environ.get("F5_SRC", "work") / "plan.json"
SOLUTION = LAB / "solution" / "plan.json"


@pytest.fixture(scope="module")
def mine():
    return cp.Plan(MINE)


def test_on_paper(mine):
    bad = [f"{c.name}: {c.detail}" for c in cp.review(mine) if not c.ok]
    assert not bad, "\n".join(bad)


def test_simulated_receiver(mine):
    bad = [f"{c.name}: {c.detail}" for c in cp.simulate(mine)[0] if not c.ok]
    assert not bad, "\n".join(bad)


# ------------------------------------------------- the review must catch the mistakes people make
def broken(tmp_path, change):
    d = json.loads(SOLUTION.read_text(encoding="utf-8"))
    change(d)
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    p = cp.Plan(path)
    return {c.name: c.detail for c in cp.review(p) + cp.simulate(p)[0] if not c.ok}


def one_wide_filter(d):
    d["settings"] = [{"name": "whole band", "filter_mhz": [3290, 4210], "resonators": 5, "nco_mhz": 1165.2,
                      "decimation": 4, "mirrored": True}]


def forgotten_mirror(d):
    for s in d["settings"]:
        s["mirrored"] = False


def cheap_filter(d):
    for s in d["settings"]:
        s["resonators"] = 2


def no_driver(d):
    d["front_end"] = [s for s in d["front_end"] if s["name"] != "driver amp"]


def no_second_filter(d):                    # the LNA's noise reaches the RF-ADC from every zone
    d["front_end"] = [s for s in d["front_end"] if s["name"] != "band filter 2"]


def rate_too_high(d):
    d["pll"] = {"N": 22, "M": 2}


def zone_edge_in_the_band(d):
    d["pll"] = {"N": 24, "M": 3}            # 3932.16 MSPS: the edge at 3932.16 MHz cuts the band


def too_much_decimation(d):
    for s in d["settings"]:
        s["decimation"] = 10                # 491.52 MSPS: 80% of that is less than either half needs


def too_little_attenuation(d):
    d["dsa_strong_db"] = 14                 # headroom is fine, the pins are not


@pytest.mark.parametrize("change, check, says", [
    (one_wide_filter, "no ghosts", "the second harmonic of a strong carrier"),
    (one_wide_filter, "no ghosts", "a PLL reference spur of a strong carrier"),
    (one_wide_filter, "whole band: alias rejection", "60 dB"),          # slower above the band than below
    (forgotten_mirror, "low half: orientation", "is mirrored"),
    (cheap_filter, "low half: alias rejection", "dB"),
    (no_driver, "noise figure", "dB"),
    (no_second_filter, "noise figure", "folding in from other zones"),
    (rate_too_high, "sample clock", "5406.72"),
    (zone_edge_in_the_band, "one Nyquist zone", "folds onto itself"),
    (too_much_decimation, "coverage", "nothing receives"),
    (too_little_attenuation, "RF-ADC input limit", "+12.0 dBm"),
])
def test_the_review_catches(tmp_path, change, check, says):
    failed = broken(tmp_path, change)
    assert check in failed
    assert says in failed[check]


def test_ghosts_have_the_size_the_data_sheet_gives(tmp_path):
    d = json.loads(SOLUTION.read_text(encoding="utf-8"))
    one_wide_filter(d)
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    p = cp.Plan(path)
    lines = dict((round(f), level) for f, level in cp.receive(p, p.settings[0]))
    # -32 dBm, -70 dBc at 1 GHz, and 20 log10(4.15) more at 4150 MHz.
    assert lines[3658] == pytest.approx(-32 - 70 + 12.4, abs=0.7)


def test_the_reference_plan_is_clean():
    p = cp.Plan(SOLUTION)
    assert all(c.ok for c in cp.review(p) + cp.simulate(p)[0])
