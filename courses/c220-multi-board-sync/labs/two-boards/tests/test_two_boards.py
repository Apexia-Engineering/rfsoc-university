# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 5: the measurement recovers known offsets, and each way of sharing clocks gets the right name."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import board_phase as bp  # noqa: E402
import two_boards as tb  # noqa: E402

RUNS = {}


def run(mode):
    if mode not in RUNS:
        RUNS[mode] = tb.run(mode, n_caps=24)
    return RUNS[mode]


@pytest.mark.parametrize("ns", [0.0, 0.22, -3.0, 100.0, -1234.5])
def test_measure_recovers_lag_and_phase(ns):
    rng = np.random.default_rng(7)
    pair = tb.Pair(np.array([ns * 1e-9]), np.zeros(1))
    a, b, _ = tb.captures(pair, 0, rng, snr_db=10)
    m = tb.measure(a, b)
    assert m.found
    assert m.lag == pytest.approx(ns * 1e-9, abs=0.1e-9)
    want = -360 * tb.RF * ns * 1e-9
    assert (m.phase - want + 180) % 360 - 180 == pytest.approx(0, abs=4)


def test_unrelated_captures_are_not_matched():
    rng = np.random.default_rng(8)
    hits = 0
    for _ in range(50):
        x = rng.standard_normal((4, tb.N))
        hits += tb.measure(x[0] + 1j * x[1], x[2] + 1j * x[3]).found
    assert hits == 0


@pytest.mark.parametrize("mode, lag, phase, gain", [
    ("free", "no match", "none", (-6, 1)),
    ("ref", "different", "locked", (-6, 0)),
    ("gpsdo", "slides", "drift", (-6, 2)),
    ("sysref", "steady", "locked", (2.7, 3.2)),
    ("slip", "steps by +", "locked", (-3, 1.5)),
])
def test_each_mode_gets_its_name(mode, lag, phase, gain):
    r = run(mode)
    assert r.lag.startswith(lag)
    assert r.phase[0] == phase
    assert gain[0] < np.mean(r.gain_held) < gain[1]


def test_slip_is_one_reference_cycle():
    lags = [m.lag for m in run("slip").match]
    assert np.median(lags[12:]) - np.median(lags[:12]) == pytest.approx(100e-9, abs=0.1e-9)


def test_saved_captures_one_second_apart(tmp_path, capsys):
    rng = np.random.default_rng(9)
    a, b, _ = tb.captures(tb.Pair(np.zeros(1), np.zeros(1)), 0, rng)
    for name, x, sec in (("a", a, 1000), ("b", b, 999)):
        np.savez(tmp_path / f"{name}.npz", x=x[None], fs=tb.FS, sec=[sec], tick=[5000], tick_hz=307.2e6)
    tb.compare_files(tmp_path / "a.npz", tmp_path / "b.npz")
    assert "a label is wrong by 1 s" in capsys.readouterr().out


def test_the_clock_input_is_always_chosen_by_hand():
    regs = [0x014009, 0x01474A, 0x014B06]
    assert bp.choose_input(regs, external=True) == [0x014009, 0x01470A, 0x014B06]
    assert bp.choose_input(regs, external=False) == [0x014009, 0x01471A, 0x014B06]
    with pytest.raises(AssertionError):
        bp.choose_input([0x014009], external=True)


def test_phase_between_channels_does_not_depend_on_the_start():
    t = np.arange(0, 600, 60.0)
    ph = [bp.between(x, y, bp.TONE, fs) for x, y, fs in bp.simulate(t, "locked")]
    assert np.ptp([p for _, _, p in ph]) < 0.5
    assert ph[0][2] == pytest.approx(0.31e-9 * bp.TONE * 360, abs=0.5)
    assert ph[0][0] == pytest.approx(9000, rel=0.01)
