# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import importlib.util
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from clockplan import plan, stream_clock  # noqa: E402

# (PL clock, asked): (M, D, DD), recorded from clk_factors() in mlib_devel, branch m2021a, with the RFSoC 4x2's VCO limits.
RECORDED = {
    (122.88, 245.76): (8, 4, 1), (125.0, 250.0): (8, 4, 1), (122.88, 250.0): (62, 5, 6), (122.88, 256.0): (50, 4, 6),
    (122.88, 307.2): (10, 4, 1), (122.88, 200.0): (26, 8, 2), (122.88, 240.0): (62, 4, 8), (125.0, 245.76): (62, 4, 8),
}


@pytest.mark.parametrize("pl, asked", RECORDED)
def test_same_clock_as_casper(pl, asked):
    m, d, dd = RECORDED[pl, asked]
    assert plan(pl, asked).got == pytest.approx(pl * m / d / dd, rel=1e-12)


@pytest.mark.skipif("MLIB_DEVEL_PATH" not in os.environ, reason="no mlib_devel clone")
@pytest.mark.parametrize("asked", [150, 200, 245.76, 250, 300, 333])
def test_against_a_clone(asked):
    spec = importlib.util.spec_from_file_location("clk_factors", Path(os.environ["MLIB_DEVEL_PATH"]) / "jasper_library/clk_factors.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    m, d, dd, *_ = module.clk_factors(122.88, asked, vco_min=800.0, vco_max=1600.0)
    assert plan(122.88, asked).got == pytest.approx(122.88 * m / d / dd, rel=1e-12)


def test_only_some_clocks_are_exact():
    assert plan(122.88, 245.76).exact and plan(122.88, 307.2).exact
    p = plan(122.88, 250)
    assert not p.exact and p.got == pytest.approx(253.952) and p.error_percent == pytest.approx(1.58, abs=0.01)


def test_stream_clock():
    assert stream_clock(3932.16, 2, 8) == pytest.approx(245.76)
    assert stream_clock(4915.2, 2, 8) == pytest.approx(307.2)
