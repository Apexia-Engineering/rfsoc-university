# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the planner: every worked example in F5 module 6, and brute force against the intervals."""
import math
import random
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import planner as p  # noqa: E402


def fold(f, fs):
    return abs(f - fs * round(f / fs))


def test_the_worked_band_with_an_external_clock():
    b = p.plan(3400, 3600, ref=None)
    assert b.one_zone and b.zone == 2 and b.mirrored
    assert b.lands[0] == pytest.approx((1315.2, 1515.2))
    assert b.in_band == []
    assert b.nco == pytest.approx(1415.2)
    assert b.decimation == 16
    assert b.calibration == "mode 2"


def test_the_worked_band_on_the_tile_pll():
    b = p.plan(3400, 3600)
    assert [s.name for s in b.in_band] == ["PLL reference, f - 4 x 491.52 MHz"]
    assert b.worst == pytest.approx(-80 + 20 * math.log10(3.5))


def test_a_band_across_a_zone_edge_folds_onto_itself():
    b = p.plan(2400, 2500)
    assert not b.one_zone
    assert p.overlap(*b.lands)
    assert "crosses a Nyquist zone edge" in p.report(b)


@pytest.mark.parametrize("fs", [4915.2, 4423.68, 2500.0])
def test_folded_spans_agree_with_folding_points(fs):
    rng = random.Random(1)
    for _ in range(300):
        lo = rng.uniform(10, 20000)
        hi = lo + rng.uniform(1, 900)
        parts = p.fold_span(lo, hi, fs)
        for i in range(21):
            a = fold(lo + (hi - lo) * i / 20, fs)
            assert any(x - 1e-6 <= a <= y + 1e-6 for x, y in parts)
        assert sum(y - x for x, y in parts) == pytest.approx(hi - lo)


def test_in_band_hits_agree_with_brute_force():
    # 3300 to 4200 MHz: sweep a tone through the band and see which spurs of it land in the band.
    b = p.plan(3300, 4200, ref=None)
    a0, a1 = b.lands[0]
    want = {s.name for s in b.in_band if s.unit == "dBc"}
    got = set()
    for i in range(9001):
        f = 3300 + i * 0.1
        for name, x in [("HD2", 2 * f), ("HD3", 3 * f)] + [
                (f"interleaving, f + {k} fs/8" if k <= 4 else f"interleaving, f - {8 - k} fs/8", f + k * 614.4)
                for k in range(1, 8)]:
            if a0 + 0.05 < fold(x, 4915.2) < a1 - 0.05:
                got.add(name)
    assert got == want


def test_interleaving_stays_out_only_between_multiples_of_a_sixteenth():
    cell = 4915.2 / 16
    clean = p.plan(4915.2 - 5 * cell + 1, 4915.2 - 4 * cell - 1)         # one whole cell, in zone 2
    assert not [s for s in clean.in_band if "interleaving" in s.name or "offset" in s.name]
    across = p.plan(4915.2 - 5 * cell - 5, 4915.2 - 5 * cell + 5)        # 10 MHz across a cell edge
    assert [s for s in across.in_band if "interleaving" in s.name]
    wide = p.plan(3300, 3300 + cell + 10)                                # wider than a cell: no way out
    assert [s for s in wide.in_band if "interleaving" in s.name]


def test_filter_ratio():
    # 3400 to 3600: the nearest frequency that folds onto the band is 3400 mirrored about 2457.6, at 1515.2.
    assert p.filter_ratio(3400, 3600) == pytest.approx((3500 - (2 * 2457.6 - 3400)) / 100)
    assert p.filter_ratio(2410, 2510) < 1
    assert math.isinf(p.filter_sections(0.9))
    assert p.filter_sections(3.0) < p.filter_sections(1.5) < p.filter_sections(1.1)


def test_pll_rates_obey_the_limits():
    rates = p.pll_rates()
    assert rates[4915.2] == (20, 2)
    for fs, (n, m) in rates.items():
        assert 8500 <= 491.52 * n <= 13200 and 13 <= n <= 160
        assert fs == pytest.approx(491.52 * n / m, abs=1e-5) and fs <= 5000
    assert 4400.0 not in rates


def test_search_puts_the_smallest_spur_first():
    found = p.search(3400, 3600)
    assert found[0].fs == pytest.approx(4915.2)             # nothing of the converter's own in the band
    assert found[0].own is None and found[0].clock.level == pytest.approx(-80 + 20 * math.log10(3.5))
    assert [round(a.worst) for a in found] == sorted(round(a.worst) for a in found)
    assert all(a.ratio >= 1.3 and a.one_zone for a in found)


@pytest.mark.parametrize("fs", [4915.2, 4096.0, 4669.44])
def test_reference_spurs_agree_with_brute_force(fs):
    # Sweep a tone through the band, move it by every multiple of the reference below fs, and fold.
    b = p.plan(3400, 3600, fs)
    a0, a1 = b.lands[0]
    want = sorted(h for s in b.in_band if s.name.startswith("PLL") for h in s.hits)
    for i in range(2001):
        f = 3400 + i * 0.1
        for k in range(1, math.ceil(fs / 491.52)):
            for x in (fold(f + k * 491.52, fs), fold(f - k * 491.52, fs)):
                if a0 + 0.05 < x < a1 - 0.05:
                    assert any(lo - 0.1 <= x <= hi + 0.1 for lo, hi in want), (f, k, x)


def test_a_reference_harmonic_beyond_half_the_rate_still_lands_in_the_band():
    # At 4096 MSPS the sixth harmonic is 2949 MHz from the clock. 3450 MHz less that is 500.9 MHz.
    names = [s.name for s in p.plan(3400, 3600, 4096.0).in_band]
    assert "PLL reference, f - 6 x 491.52 MHz" in names


def test_a_real_band_pass_filter_is_slower_above_the_band():
    f0 = math.sqrt(3300 * 4200)
    assert p.bandpass_ratio(3300, 4200, 3300) == pytest.approx(1)       # both edges
    assert p.bandpass_ratio(3300, 4200, 4200) == pytest.approx(1)
    assert p.bandpass_ratio(3300, 4200, 2000) == pytest.approx(p.bandpass_ratio(3300, 4200, f0**2 / 2000))
    assert p.bandpass_ratio(3300, 4200, 5630.4) == pytest.approx(3.52, abs=0.01)    # filter_ratio says 4.18
    assert p.filter_ratio(3300, 4200) == pytest.approx(4.18, abs=0.01)


def test_reference_spurs_grow_with_the_input_frequency():
    near = {s.name: s.level for s in p.spurs(999, 1001)}
    far = {s.name: s.level for s in p.spurs(1999, 2001)}
    assert near["PLL reference, f + 1 x 491.52 MHz"] == pytest.approx(-70)
    assert near["PLL reference, f + 2 x 491.52 MHz"] == pytest.approx(-80)
    assert far["PLL reference, f + 1 x 491.52 MHz"] == pytest.approx(-63.98, abs=0.01)
    assert not [s for s in p.spurs(999, 1001, ref=None) if "PLL" in s.name]


def test_bad_input_and_cli(capsys):
    with pytest.raises(ValueError):
        p.plan(3600, 3400)
    assert p.main(["--band", "3400", "3600", "--search"]) == 0
    assert "4915.20" in capsys.readouterr().out
