# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The model against NumPy, and against numbers read from CASPER's published models."""
import numpy as np
import pytest

import casper_dsp as d


def noise(frames, n, level_db, bits, seed=0):
    rng = np.random.default_rng(seed)
    x = (rng.standard_normal((frames, n)) + 1j * rng.standard_normal((frames, n))) / np.sqrt(2) * 10 ** (level_db / 20)
    return d.quantize(x.real, bits), d.quantize(x.imag, bits)


@pytest.mark.parametrize("n", [16, 256, 2048])
@pytest.mark.parametrize("bits", [18, 24])
def test_fft_is_an_fft(n, bits):
    """All stages halved and twiddles as wide as the data: the error is under one unit, whatever the length."""
    re, im = noise(4, n, -14, bits)
    xr, xi, flags = d.fft(re, im, n - 1, bits, coeff_bits=bits + 1)
    err = xr + 1j * xi - d.ideal(re, im, n - 1)
    assert sum(flags) == 0 and np.sqrt((abs(err) ** 2).mean()) < 1.0


def test_a_tone_lands_in_its_channel():
    re, im = d.tone_and_noise(2048, 300, -12, -200)
    xr, xi, _ = d.fft(re, im, 2047)
    assert int(np.argmax(xr[0] ** 2 + xi[0] ** 2)) == 300
    assert abs(d.db((xr[0, 300] ** 2 + xi[0, 300] ** 2) / 4.0**23) + 12) < 0.01   # gain 1 with all stages halved


def test_bit_0_is_the_first_stage():
    """A full-scale step needs halving at once. Only bit 0 can prevent the overflow in stage 1."""
    re = np.full(16, (1 << 17) - 1)
    assert d.fft(re, 0 * re, 0b0001, 18)[2][0] == 0
    assert d.fft(re, 0 * re, 0b1110, 18)[2][0] > 0


def test_overflow_is_a_cliff_and_shifting_a_slope():
    re, im = noise(16, 2048, -20, 18, seed=3)
    def snr(shift):
        xr, xi, _ = d.fft(re, im, shift, 18)
        want = d.ideal(re, im, shift)
        return 10 * np.log10((abs(want) ** 2).mean() / (abs(xr + 1j * xi - want) ** 2).mean())
    assert snr(0) < 1 and snr(0b10101010101) > 70 and 45 < snr(0b11111111111) < 60


def test_saturating_does_not_save_it():
    re, im = noise(4, 2048, -20, 18)
    for how in ("wrap", "saturate"):
        xr, xi, flags = d.fft(re, im, 0, 18, overflow=how)
        want = d.ideal(re, im, 0)
        assert sum(flags) > 0 and (abs(xr + 1j * xi - want) ** 2).mean() > 0.1 * (abs(want) ** 2).mean()


def test_rounding_modes():
    v = np.array([-3, -2, -1, 1, 2, 3])                                            # halves of these: ties at odd numbers
    assert d.round_shift(v, 1, "even").tolist() == [-2, -1, 0, 0, 1, 2]
    assert d.round_shift(v, 1, "inf").tolist() == [-2, -1, -1, 1, 1, 2]
    assert d.round_shift(v, 1, "truncate").tolist() == [-2, -1, -1, 0, 1, 1]


def test_pfb_matches_floating_point():
    size, taps = 8, 4
    n = 1 << size
    x = np.random.default_rng(1).uniform(-0.9, 0.9, n * 12)
    xi = d.quantize(x, 16)
    got = d.pfb(xi, size, taps) / 2.0**23
    c = d.pfb_coeffs(size, taps)
    want = sum((xi / 2.0**15)[t * n:(t + 9) * n].reshape(9, n) * c[t * n:(t + 1) * n] for t in range(taps)) / 2
    assert d.pfb_bit_growth(c, size) == 1 and got.shape == (9, n) and abs(got - want).max() < 2.0**-22


def test_pfb_half_a_channel_away_is_6_db_down():
    c, n = d.pfb_coeffs(11, 4), np.arange(4 * 2048)
    at = lambda off: abs((c * np.exp(2j * np.pi * off * n / 2048)).sum()) / c.sum()    # noqa: E731
    assert abs(20 * np.log10(at(0.5)) + 6.08) < 0.02 and 20 * np.log10(at(1.5)) < -65


def test_orders_and_sync_periods_of_the_published_models():
    assert d.reorder_orders(12, 2) == [2, 2, 5] and d.min_sync_period(12, 2) == 10240          # the example in the sync memo
    assert d.reorder_orders(11, 3) == [2, 2, 8]                                                # rfsoc4x2_tut_spec_cx.slx
    assert 2048 * d.min_sync_period(11, 3, taps=4, acc_len=64) == 2**30
    assert d.reorder_orders(12, 3, real=True) == [2, 2, 9]                                     # rfsoc4x2_tut_spec.slx
    assert 4096 * d.min_sync_period(12, 3, taps=4, real=True) == 150_994_944


def test_a_sync_at_the_wrong_frame_spoils_one_frame():
    """Order 8: a sync every 8 frames is invisible, and one after 3 frames ruins exactly one."""
    rotation = [(k << 3) + j for j in range(8) for k in range(32)]
    frames = np.arange(20 * 256).reshape(20, 256)
    want = frames[:-1][:, rotation]
    assert d.order(rotation) == 8
    for restarts, bad in (((), 0), ((8, 16), 0), ((3,), 1), ((3, 5), 2)):
        got = d.reorder_block(frames, rotation, restarts)[1:]
        assert int((got != want).any(axis=1).sum()) == bad


def test_sync_gen_counts_two_more_than_you_write():
    for value in (6, 30, 62):
        assert set(np.diff(d.sync_gen_times(value, 1000))) == {value + 2}


def test_a_wrong_sync_period_moves_every_channel():
    assert [d.channel_after(300, 2**30 + 2, k) for k in range(4)] == [300, 316, 332, 348]
    assert d.channel_after(300, 2**30, 5) == 300 and d.channel_after(300, 10**9, 5) == 300
    assert d.channel_after(2047, 1, 1) == 7                                                    # round the corner


def test_accumulator_binary_point():
    re, im = noise(64, 2048, -70, 24, seed=5)
    xr, xi, _ = d.fft(re, im, 2047)
    full = d.accumulate(xr, xi, acc_bin_pt=46).astype(float).mean() / 2.0**46 / 64
    cut = d.accumulate(xr, xi, acc_bin_pt=34).astype(float).mean() / 2.0**34 / 64
    mean = full * 2.0**34                                                                       # in units of the accumulator
    assert abs(d.db(full) + 103.1) < 0.1
    assert abs(cut * 2.0**34 / (1 / (np.exp(1 / mean) - 1)) - 1) < 0.05                         # the formula in module 4


def test_accumulator_wraps_at_its_width():
    one = np.full((3, 1), 1 << 22)
    assert d.accumulate(one, 0 * one, acc_bits=34, acc_bin_pt=34)[0] == (3 * 2**32) % 2**34
