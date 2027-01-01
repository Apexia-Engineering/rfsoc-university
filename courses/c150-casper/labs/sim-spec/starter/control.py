# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Start a CASPER spectrometer properly, and measure its clock. Fill in the two functions.

`fpga` has casperfpga's calls. Use clock.time() and clock.sleep(), not the time module: the tests run
on a board whose time only moves when you sleep or read.
"""
ROWS = 256                      # clocks for one spectrum of 2048 channels, 8 at a time


def start(fpga, acc_len: int, clock, timeout: float = 20.0) -> int:
    """Set the accumulation length, and return acc_cnt as soon as the BRAMs hold a spectrum you can trust.

    1. Write acc_len.
    2. Pulse cnt_rst: 1, then 0. That clears acc_cnt and sync_cnt.
    3. Wait for the first sync. Before it, the rows of the BRAMs do not start at channel 0.
    4. Let acc_cnt change twice. The first change may end an accumulation that began long before.
    Raise TimeoutError if that takes longer than `timeout` seconds.
    """
    raise NotImplementedError


def clock_mhz(n1: int, t1: float, n2: int, t2: float, acc_len: int) -> float:
    """The fabric clock in MHz, from two values of acc_cnt and the times at which acc_cnt CHANGED to them."""
    raise NotImplementedError
