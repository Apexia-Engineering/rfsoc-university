# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 5: the right samples, one clock, and a planner that agrees with real designs."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import f6lab  # noqa: E402
import mmcm  # noqa: E402
import sta  # noqa: E402


def test_right_samples():
    f6lab.run(LAB, ["every16"], "every16", "cocotb_every16")


def test_one_clock_only():
    js = f6lab.synth([f6lab.source(LAB, "every16")], "every16", f6lab.build_root(LAB, "synth"))
    t = sta.load(js, LAB / "constraints" / "every16.xdc")
    nets = {t.nl.net.get(b, str(b)): n for b, n in t.nl.clock_nets().items()}
    assert len(nets) == 1, f"{len(nets)} nets drive clock pins: {nets}. Use one clock and an enable"
    assert not t.no_clock, f"{len(t.no_clock)} registers have no clock in the timing report"


# Clocking Wizard settings saved in published designs: in MHz, M, D, O, out MHz.
PUBLISHED = [(300, 120.125, 30, 3.875, 310.0), (300, 96, 25, 3.75, 307.2), (200, 24, 5, 3.125, 307.2),
             (200, 6, 1, 6, 200.0), (614.4, 5.875, 3, 5.875, 204.8), (256, 4.75, 1, 2.375, 512.0), (500, 3, 1, 3, 500.0)]


@pytest.mark.parametrize("fin, m, d, o, fout", PUBLISHED)
def test_planner_accepts_real_designs(fin, m, d, o, fout):
    assert mmcm.check(fin, m, d, o) == []
    assert fin * m / d / o == pytest.approx(fout, rel=1e-9)


def test_planner_limits():
    assert any("VCO" in b for b in mmcm.check(200, 9.6, 1, 6.25))
    best = mmcm.search(200, 307.2)[0]
    assert (best["m"], best["d"], best["o"]) == (24, 5, 3.125)
    assert mmcm.search(122.88, 307.2)[0]["d"] == 1
    # A 500 MHz phase detector is for the -2 grade only.
    assert mmcm.check(500, 3, 1, 3, "-2") == [] and any("phase detector" in b for b in mmcm.check(500, 3, 1, 3, "-1"))


def test_output_stops_at_the_clock_buffer():
    """DS926: 775 MHz in the -2 grade, 667 MHz in the -1 grade."""
    assert any("output" in b for b in mmcm.check(200, 8, 1, 2, "-2"))                          # 800 MHz
    assert mmcm.check(200, 7, 1, 2, "-2") == [] and any("output" in b for b in mmcm.check(200, 7, 1, 2, "-1"))      # 700 MHz


def test_uncertainty_matches_ug949():
    assert mmcm.uncertainty(0.115, 0.120) == pytest.approx(0.188, abs=0.0006)
    assert mmcm.uncertainty(0.115, 0.0) == pytest.approx(0.068, abs=0.0006)
    assert mmcm.uncertainty() == pytest.approx(0.035, abs=0.0006)
