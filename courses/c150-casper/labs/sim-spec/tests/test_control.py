# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks for control.py. C150_SRC picks the folder: starter (yours) or solution."""
import control
import pytest


@pytest.mark.parametrize("acc_len", [1 << 18, 1 << 10, 100_000])
def test_start_returns_a_spectrum_you_can_trust(make, acc_len):
    board, fpga = make()
    board.clock.sleep(1.0)
    n = control.start(fpga, acc_len, board.clock)
    assert fpga.read_uint("acc_len") == acc_len and fpga.read_uint("cnt_rst") == 0
    assert board.synced, "read before the first sync: channel numbers mean nothing yet"
    assert board.spectra == acc_len, "the first accumulation after a reset is longer than the others"
    assert n >= 2


def test_start_works_when_the_length_gets_shorter(make):
    """Without the reset, the counter is past its new target and goes round 2^32 clocks: 17.5 s."""
    board, fpga = make()
    control.start(fpga, 1 << 20, board.clock)
    board.clock.sleep(0.9)
    before = board.clock.time()
    control.start(fpga, 1 << 12, board.clock)
    assert board.clock.time() - before < 5 and board.spectra == 1 << 12


def test_start_waits_for_the_sync_even_when_acc_cnt_moves(make):
    """A design that is running already goes on counting after the reset. That is not the new grid yet."""
    board, fpga = make()
    control.start(fpga, 1 << 10, board.clock)
    board.clock.sleep(0.1)
    control.start(fpga, 1 << 10, board.clock)
    assert board.synced and board.spectra == 1 << 10


def test_start_gives_up_when_there_is_no_clock(make):
    board, fpga = make(hz=0)
    with pytest.raises(TimeoutError):
        control.start(fpga, 1 << 18, board.clock, timeout=3.0)
    assert board.clock.time() < 5


@pytest.mark.parametrize("hz", [245.76e6, 250e6, 245.76e6 * (1 + 30e-6)])
def test_clock_from_two_changes(make, hz):
    board, fpga = make(hz=hz)
    acc_len = 1 << 18
    control.start(fpga, acc_len, board.clock)

    def next_change():
        old = new = fpga.read_uint("acc_cnt")
        while new == old:
            new = fpga.read_uint("acc_cnt")
        return new, board.clock.time()

    n1, t1 = next_change()
    board.clock.sleep(20)
    n2, t2 = next_change()
    assert control.clock_mhz(n1, t1, n2, t2, acc_len) == pytest.approx(hz / 1e6, rel=25e-6)


def test_clock_survives_the_counter_wrapping():
    assert control.clock_mhz(2**32 - 2, 0.0, 2, 4 * 256 * 1000 / 245.76e6, 1000) == pytest.approx(245.76)
