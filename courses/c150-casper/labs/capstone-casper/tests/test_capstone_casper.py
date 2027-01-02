# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import casper_spectrum as cs  # noqa: E402
from casper_spectrum import acceptance, model, regs, sp  # noqa: E402

# Which of the six tests each fault must fail, and no other. With 4 averages instead of 256, test 4
# and test 5 cannot pass, so they only count where the whole run is made.
FAILS = {"no-shift": {2, 3}, "iq-swapped": {2, 3}, "words-swapped": {2, 3}, "narrow-channels": {2},
         "fifo": {6}, "sum-not-mean": {2}}


def failed(cap):
    return {v.number for v in acceptance.judge(cap) if v.passed is not True}


def test_six_of_six():
    cap = cs.simulate()
    assert failed(cap) == set()


def test_caspers_tutorial_accumulator_loses_the_floor():
    assert failed(cs.simulate("short-accumulator")) == {4, 5}


@pytest.mark.parametrize("fault", FAILS)
def test_each_fault_fails_its_own_test(fault):
    assert failed(cs.simulate(fault, averages=2)) - {4, 5} == FAILS[fault]


def test_same_level_as_the_golden_model():
    """On a channel's centre the two instruments agree: same number format, same 0 dBFS."""
    f = model.NCO + 200 * model.FS / model.NFFT
    board = cs.SimBoard()
    board.tones = [(f, 0.25)]
    spec = cs.CasperSpectrum(board, cs.SimRfdc())
    mine = model.spectrum(spec.measure(2)).peak()
    i, q = model.simulate([(f, 0.25)], 4 * model.NFFT)
    gold = model.spectrum(model.measure(i, q, 2)).peak()
    assert mine[0] == pytest.approx(gold[0]) and mine[1] == pytest.approx(gold[1], abs=0.02)


def test_accumulator_has_room_for_65536_full_scale_spectra():
    d = cs.DESIGN
    worst = 2 * (sp.channel_gain(d) * 2**d.data_frac) ** 2      # I and Q both at full scale
    assert worst * 2 ** (d.acc_frac - 2 * d.data_frac) * 65536 < 2**d.acc_bits


def test_status_word():
    board, rfdc = cs.SimBoard(), cs.SimRfdc()
    spec = cs.CasperSpectrum(board, rfdc)
    spec.start(0)
    assert spec.status() == regs.STATUS_BUSY
    spec.wait()
    assert spec.status() == regs.STATUS_DONE
    board.reg["sticky"] = cs.FFT_OVERFLOW
    assert spec.status() == regs.STATUS_DONE | regs.STATUS_OVERFLOW
    rfdc.over = True
    assert spec.status() & regs.STATUS_GAP
    spec.reset()                                            # an old flag is not a new gap
    spec.wait()
    assert not spec.status() & regs.STATUS_GAP


def test_a_flag_that_is_up_already_makes_the_soak_useless():
    """A test that cannot fail must not pass."""
    board, rfdc = cs.SimBoard(), cs.SimRfdc()
    spec = cs.CasperSpectrum(board, rfdc)
    runs, _, status = spec.soak(0.01, avg_log2=0)
    assert not status & regs.STATUS_GAP
    rfdc.over = True
    with pytest.raises(RuntimeError, match="before the run"):
        spec.soak(0.01, avg_log2=0)


def test_the_sync_period_suits_this_fft():
    """Two inputs at a time give the last reordering an order of 11, and no power of two is a multiple of 11."""
    sys.path.insert(0, str(Path(cs.__file__).resolve().parents[1] / "casper-dsp"))
    from casper_dsp import min_sync_period, reorder_orders
    d = cs.DESIGN
    size, inputs = d.nfft.bit_length() - 1, d.lanes.bit_length() - 1
    assert reorder_orders(size, inputs) == [2, 2, 11]
    need = min_sync_period(size, inputs, d.taps)
    assert need == 180_224 and cs.SYNC_CLOCKS % need == 0 and 2**30 % need != 0
    assert cs.SYNC_CLOCKS == 738_197_504 < 2**31            # the constant in sync_gen is a signed 32-bit number


def test_wrong_design_is_refused():
    board = cs.SimBoard()
    board.reg["spec_id"] = 0
    with pytest.raises(RuntimeError, match="spec_id"):
        cs.CasperSpectrum(board)


def test_words_in_the_brams():
    board = cs.SimBoard()
    board.sums = np.arange(4096, dtype=np.uint64) << np.uint64(33)
    assert board.read("q2", 8).hex() == "0000000200000000"     # channel 1, high word first
