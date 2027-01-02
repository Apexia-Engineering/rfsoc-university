# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import spectrometer as sp  # noqa: E402

CX = replace(sp.COMPLEX, acc_frac=46)           # an accumulator that keeps every bit


def run(d, n, **signal):
    x = sp.simulate(d, (n + d.taps - 1) * d.nfft, **signal)
    return sp.accumulate(d, sp.spectra(d, x)[0])


def test_filter_numbers():
    assert sp.pfb_growth(sp.COMPLEX) == 1
    assert sp.channel_gain(sp.COMPLEX) == pytest.approx(0.502, abs=0.001)
    assert sp.noise_bandwidth(sp.COMPLEX) == pytest.approx(0.799, abs=0.001)
    assert sp.response_db(sp.COMPLEX, 0.5)[0] == pytest.approx(-6.08, abs=0.02)
    assert sp.response_db(sp.COMPLEX, 1.5)[0] < -65


def test_fft_is_an_fft():
    rng = np.random.default_rng(5)
    x = np.round(rng.normal(0, 2e5, (2, 2048))) + 1j * np.round(rng.normal(0, 2e5, (2, 2048)))
    y, overflow = sp.fft(sp.COMPLEX, x)
    assert not overflow
    assert np.abs(y - np.fft.fft(x) / 2048).max() < 40      # 18-bit twiddles; the data is 24-bit


def test_no_shift_overflows():
    d = sp.COMPLEX
    x = np.round(0.4 * 2**23 * np.exp(2j * np.pi * 100 * np.arange(2048) / 2048))[None]
    assert sp.fft(d, x, shift=-1)[1] is False
    assert sp.fft(d, x, shift=0)[1] is True


@pytest.mark.parametrize("d", [CX, sp.REAL])
def test_a_tone_reads_its_level_and_frequency(d):
    fpga = sp.SimFpga(d, tones=[(d.nco + 200 * d.spacing, 0.1)], offset_spurs_dbfs=None)
    s = sp.Spectrometer(fpga, d)
    s.start(8)
    s.wait()
    level, mhz = s.dbfs(s.read()), s.mhz()
    k = int(np.argmax(level))
    assert mhz[k] == pytest.approx(d.nco + 200 * d.spacing)
    assert level[k] == pytest.approx(-20 - 6.02, abs=0.05)


def test_the_upper_half_of_the_channels_lies_below_the_nco():
    mhz = sp.Spectrometer(None, sp.COMPLEX).mhz()
    assert (mhz[0], mhz[1]) == pytest.approx((983.04, 984.0))
    assert (mhz[1023], mhz[1024], mhz[2047]) == pytest.approx((1965.12, 0.0, 982.08))
    assert sp.Spectrometer(None, sp.REAL).mhz()[2047] == pytest.approx(982.56)


def test_channels_are_dealt_out_like_cards():
    s = sp.Spectrometer(sp.SimFpga(sp.COMPLEX), sp.COMPLEX)
    s.fpga.words = np.arange(2048, dtype=np.uint64) + (np.uint64(7) << np.uint64(40))
    first = np.frombuffer(s.fpga.read("q1", 24, 0), ">u8") & np.uint64(0xFFFF)
    assert list(first) == [0, 8, 16]
    assert (s.read() == s.fpga.words).all()


def test_a_torn_readout_is_noticed():
    fpga = sp.SimFpga(sp.COMPLEX, torn=True)
    s = sp.Spectrometer(fpga, sp.COMPLEX)
    s.start(1)
    s.wait()
    a = s.read()                                            # the second try is whole
    assert fpga.reg["acc_cnt"] == 4 and (a == fpga.words).all()
    with pytest.raises(RuntimeError):
        fpga.reads = 0
        s.read(tries=1)


def test_wait_wants_a_sync_first():
    fpga = sp.SimFpga(sp.COMPLEX)
    s = sp.Spectrometer(fpga, sp.COMPLEX)
    s.start(1)
    fpga.reg["sync_cnt"] = 0
    with pytest.raises(TimeoutError, match="sync_cnt"):
        s.wait(timeout=0.05)
    fpga.reg["sync_cnt"] = 1
    s.wait()
    assert fpga.reg["acc_cnt"] == 3


def test_the_accumulator_loses_small_powers():
    """Cutting each power to whole steps leaves 1 / (exp(1/m) - 1) of a step, not m."""
    keep, cut = run(CX, 64, seed=3), run(sp.COMPLEX, 64, seed=3)
    m = np.median(keep) / 64 / 2**12
    assert m == pytest.approx(0.33, abs=0.03)
    got = np.mean(cut[cut < 20]) / 64
    assert got == pytest.approx(1 / (np.exp(1 / m) - 1), rel=0.15)


def test_rounding_halves_away_from_zero_makes_noise():
    quiet = dict(tones=[(800.16, 0.1)], nsd=None, offset_spurs_dbfs=None)
    assert np.median(run(sp.REAL, 16, **quiet)) / 16 > 0.5
    assert np.median(run(replace(sp.REAL, ties="even"), 16, **quiet)) == 0


def test_scatter_follows_the_radiometer_equation():
    for n in (16, 256):
        p = run(CX, n, seed=9, offset_spurs_dbfs=None).astype(float)
        assert 10 / np.log(10) * p.std() / p.mean() == pytest.approx(sp.expected_scatter_db(n), rel=0.12)


def test_a_narrow_accumulator_wraps():
    d = replace(sp.COMPLEX, acc_bits=32)
    p = np.full((3, 4), 2**44 * 3, dtype=np.int64)          # 3 * 2^32 after the cut: wraps to 0
    assert (sp.accumulate(d, p) == 0).all()
    assert (sp.accumulate(sp.COMPLEX, p) == 9 * 2**32).all()


def test_accumulation_length_is_limited():
    s = sp.Spectrometer(sp.SimFpga(sp.COMPLEX), sp.COMPLEX)
    with pytest.raises(ValueError):
        s.start(2**24)
