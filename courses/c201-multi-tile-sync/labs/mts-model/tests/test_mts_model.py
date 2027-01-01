# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 module 1: the tile model does what its lesson says it does."""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent / "skew")]
import mts_model as mm  # noqa: E402
import skew  # noqa: E402

OPEN = mm.PLANS["open"]


def test_plans_match_the_real_clocks():
    assert (OPEN.w, OPEN.fabric, OPEN.period) == (8, 500, 800)
    b = mm.PLANS["base"]
    assert (b.w, b.fabric, b.period) == (16, pytest.approx(307.2), pytest.approx(640))
    z = mm.PLANS["zcu216"]
    assert (z.w, z.fabric, z.period, z.t1) == (4, 500, 400, 500)


@pytest.mark.parametrize("plan", mm.PLANS.values(), ids=list(mm.PLANS))
def test_without_mts_every_power_up_is_different(plan):
    r = mm.power_ups(plan, boots=400, mts=False)
    assert r.aligned.mean() < 0.02
    limit = (mm.Board().fifo_spread * plan.w - 1) / plan.decim
    assert np.abs(r.skew).max() <= limit and len(np.unique(r.skew[:, 1])) > plan.w


@pytest.mark.parametrize("plan", mm.PLANS.values(), ids=list(mm.PLANS))
def test_with_mts_every_power_up_is_aligned(plan):
    r = mm.power_ups(plan, boots=400)
    assert r.aligned.all() and not r.status.any()


def test_aligned_is_not_deterministic():
    """Same skew every time, different total latency, until a target pins it."""
    free, pinned = mm.power_ups(OPEN, boots=400), mm.power_ups(OPEN, boots=400, target=104)
    assert free.aligned.all() and len(np.unique(free.total)) == 3
    assert pinned.aligned.all() and set(pinned.total.tolist()) == {104}


def test_target_window():
    """A usable target is at least the largest latency seen and at most 31 samples above the smallest."""
    seen = mm.power_ups(OPEN, boots=400)
    low = (seen.latency - seen.offset).min()
    top = seen.latency.max()
    assert (low, top) == (80, 96)
    assert not mm.power_ups(OPEN, boots=400, target=top).status.any()
    assert not mm.power_ups(OPEN, boots=400, target=low + 31).status.any()
    assert mm.power_ups(OPEN, boots=400, target=low + 32).status.max() == 16
    assert mm.power_ups(OPEN, boots=400, target=top - 8).status.max() == 32


def test_marginal_pl_sysref_jumps_by_one_fabric_clock():
    board = mm.Board(arrival_ps=1660)
    free = mm.power_ups(OPEN, board, boots=2000)
    assert 0.94 < free.aligned.mean() < 0.99
    assert set(np.abs(free.skew).ravel().tolist()) == {0, 8}
    pinned = mm.power_ups(OPEN, replace(board, edge_jitter=0.0), boots=2000, target=96)
    clean = pinned.status == 0
    assert pinned.aligned[clean].all()  # every tile moved together
    assert set(pinned.total[clean].tolist()) == {96, 104}  # by one fabric clock


def test_a_loopback_cannot_see_a_late_pl_sysref():
    """DAC and ADC use the same PL SYSREF, so its error leaves the sum and stays in each part."""
    d = mm.loopback(OPEN, mm.Board(arrival_ps=1660), boots=200)
    assert set(np.diff(np.unique(d[:, 0])).tolist()) == {8} and set(np.diff(np.unique(d[:, 1])).tolist()) == {8}
    assert set(d[:, 2].tolist()) == {224}


def test_skipping_the_scan_costs_one_sample():
    r = mm.power_ups(OPEN, boots=1000, scan=False)
    assert r.aligned.mean() < 0.4 and np.abs(r.skew).max() <= 2


def test_a_sysref_off_the_sample_clock_leaves_no_window():
    """816.33 sample clocks: every edge meets the sample clock elsewhere, and the scan shows it."""
    r = mm.power_ups(replace(OPEN, sysref=4.9), boots=400)
    assert r.aligned.mean() < 0.05
    assert set(r.status.tolist()) == {128} and set(r.codes.values()) == {-1}


def test_a_sysref_off_the_word_fails_in_silence():
    """8 MHz is exactly 500 sample clocks, so the scan is clean. But 500 is not a multiple of 8."""
    bad, good = mm.power_ups(replace(OPEN, sysref=8), boots=400), mm.power_ups(OPEN, boots=400)
    assert not bad.status.any() and bad.codes == good.codes
    assert (bad.latency == bad.latency[:, :1]).all()  # the driver sees equal latencies
    assert 0.05 < bad.aligned.mean() < 0.25  # one in eight by chance
    assert {0, 4} <= set(np.abs(bad.skew).ravel().tolist()) <= {0, 4, 8, 12}


def test_windows_follow_the_driver_rule():
    f = np.zeros(128, int)
    f[[10, 11, 50, 51]] = [1, 2, 1, 2]
    assert mm.windows(f) == [4, 30, 89]
    f[20:25] = 1  # runs of 8 and 25 clean codes are left around it
    assert mm.windows(f) == [4, 15, 37, 89]
    assert mm.windows(np.ones(128, int)) == []
    assert mm.windows(np.zeros(128, int)) == [63]  # no SYSREF at all looks like one perfect window


def test_capture_shows_the_skew_it_was_given():
    r = mm.power_ups(OPEN, boots=3, mts=False, seed=4)
    x = mm.capture(r, 1, skew.DEFAULT_TONES)
    for i in range(1, 4):
        got = skew.phase_slope(skew.DEFAULT_TONES, skew.phase_difference(x[0], x[i], skew.DEFAULT_TONES, 4000), 16000)
        assert got.skew_ps / 250 == pytest.approx(r.skew[1, i], abs=0.001)


def test_the_scan_picks_the_window_nearest_to_64_and_keeps_the_tiles_together():
    plan, board = mm.PLANS["open"], mm.Board()
    rng = np.random.default_rng(0)
    flags = {t: mm.scan_flags(plan, board, t, rng) for t in range(4)}
    codes = mm.pick_codes(flags, ref=2)
    assert abs(codes[2] - 64) == min(abs(c - 64) for c in mm.windows(flags[2]))
    assert max(codes.values()) - min(codes.values()) < 0.25 * plan.t1 / board.tap_ps  # limit c201-code-spread
