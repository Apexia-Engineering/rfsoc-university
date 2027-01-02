# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks for design.py. C150_SRC picks the folder: starter (yours) or solution."""
import numpy as np
import pytest

import casper_dsp as d
import design


@pytest.mark.parametrize("shift", [0b11111111111, 0b00000000001, 0b10101010101, 0b00000011111])
def test_tone_gain(shift):
    re, im = d.tone_and_noise(2048, 100, -80, -200)
    xr, xi, flags = d.fft(re, im, shift)
    assert sum(flags) == 0
    measured = float(d.db((xr[0, 100] ** 2 + xi[0, 100] ** 2) / 4.0**23)) + 80
    assert design.tone_gain_db(11, shift) == pytest.approx(measured, abs=0.05)


def test_gain_ignores_bits_the_fft_does_not_have():
    assert design.tone_gain_db(11, 0xFFFFFFFF) == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize("stages", [8, 11, 12])
def test_schedule_keeps_noise_level(stages):
    sched, n = design.schedule_for_noise(stages), 1 << stages
    assert sched & 1, "the first stage is bit 0, and it should halve"
    assert bin(sched).count("1") == (stages + 1) // 2 and sched < n
    rng = np.random.default_rng(2)
    x = (rng.standard_normal((8, n)) + 1j * rng.standard_normal((8, n))) * 0.07
    re, im = d.quantize(x.real, 18), d.quantize(x.imag, 18)
    xr, xi, flags = d.fft(re, im, sched, 18)
    growth = np.sqrt((xr**2 + xi**2).mean() / (re**2 + im**2).mean())
    assert sum(flags) == 0 and 0.6 < growth < 1.1


def test_sync():
    assert design.sync_ok(2**30, 11, 3, taps=4, acc_len=64)
    assert design.sync_ok(150_994_944, 12, 3, taps=4, real=True)
    assert not design.sync_ok(2**30 + 1, 11, 3, taps=4)
    assert not design.sync_ok(2**30, 12, 3, taps=4, real=True), "a power of two is not enough when an order is 9"
    assert not design.sync_ok(0, 11, 3)


def test_accumulator_floor():
    assert design.accumulator_floor_dbfs(34) == pytest.approx(-102.35, abs=0.01)
    assert design.accumulator_floor_dbfs(46) == pytest.approx(-138.47, abs=0.01)
