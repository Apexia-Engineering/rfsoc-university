# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The sizing sums against a clock-by-clock run, and the gap finder against known losses."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fifo_size as f  # noqa: E402
import gapcheck as g  # noqa: E402

FS = 307.2


def test_rates():
    assert f.rate(307.2, 4) == pytest.approx(1228.8)
    assert f.rate(2457.6, 4) > f.HP_PORT > f.rate(614.4, 4)
    assert f.rate(2457.6, 4, 4) > f.DDR_PEAK


def test_stall_sum_matches_a_simulation():
    """One 16-byte beat every 4 ADC clocks, reader away for 5 us: count what piles up."""
    need = f.stall_beats(1228.8, 5)
    clocks = round(5 * FS)
    assert abs(need - clocks / 4) <= 1
    assert f.catch_up_us(1228.8, 1228.8, 5) == float("inf")
    assert f.catch_up_us(1000, 2000, 5) == pytest.approx(5)


def test_slow_reader_matches_a_simulation():
    first, every = f.clock_mismatch(307.2, 300, 256)
    kept = np.real(g.slow_reader(np.arange(40000, dtype=complex), 307.2, 300, 256)).astype(int)
    holes = np.flatnonzero(np.diff(kept) > 1)
    assert abs(kept[holes[0]] - first) < 3
    assert np.mean(np.diff(kept[holes])) == pytest.approx(every, rel=0.01)
    assert f.clock_mismatch(300, 307.2, 16)[0] == float("inf")


@pytest.mark.parametrize("lost", [1, 4, 20, 37, 512])
@pytest.mark.parametrize("at", [700, 2000, 3300])
def test_finds_one_gap(at, lost):
    r = g.check(g.drop(g.demo_tone(5000), at, lost)[:4096])
    assert len(r.places) == 1
    where, jump = r.places[0]
    assert abs(where - at) <= 3
    expected = (71.2 / FS * lost + 0.5) % 1 - 0.5
    assert jump == pytest.approx(expected, abs=0.01)
    assert lost in g.lost_samples(r.cycles, jump)


def test_clean_capture_is_clean():
    for seed in range(20):
        for amp in (0.25, 0.01):
            assert not g.check(g.demo_tone(4096, amp=amp, seed=seed)).places


def test_level_and_frequency():
    r = g.check(g.demo_tone(4096))
    assert r.cycles * FS == pytest.approx(71.2, abs=0.002)
    assert r.snr_db == pytest.approx(-12.04 + 69, abs=0.5)


def test_blind_spot():
    """At a quarter of the sample rate, losing whole beats of 4 samples is invisible. So is noise."""
    assert not g.check(g.drop(g.demo_tone(5000, offset_mhz=76.8), 2000, 20)[:4096]).places
    rng = np.random.default_rng(1)
    noise = rng.standard_normal(4096) + 1j * rng.standard_normal(4096)
    assert "says nothing" in g.describe(g.check(noise), FS, 4096)


def test_command_line(tmp_path, capsys):
    np.save(tmp_path / "a.npy", g.drop(g.demo_tone(5000), 2000, 20)[:4096])
    assert g.main([str(tmp_path / "a.npy")]) == 1
    assert "1 phase jump" in capsys.readouterr().out
    assert f.main(["rates"]) == 0
