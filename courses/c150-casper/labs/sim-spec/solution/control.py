# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One answer to starter/control.py."""
ROWS = 256                      # clocks for one spectrum of 2048 channels, 8 at a time


def start(fpga, acc_len: int, clock, timeout: float = 20.0) -> int:
    give_up = clock.time() + timeout

    def wait_for(ready, what: str):
        while not ready():
            if clock.time() > give_up:
                raise TimeoutError(f"no {what} after {timeout} s")
            clock.sleep(0.002)

    fpga.write_int("acc_len", acc_len)
    fpga.write_int("cnt_rst", 1)
    fpga.write_int("cnt_rst", 0)
    wait_for(lambda: fpga.read_uint("sync_cnt") > 0, "sync")
    first = fpga.read_uint("acc_cnt")
    wait_for(lambda: fpga.read_uint("acc_cnt") >= first + 2, "accumulation")
    return fpga.read_uint("acc_cnt")


def clock_mhz(n1: int, t1: float, n2: int, t2: float, acc_len: int) -> float:
    return ((n2 - n1) % 2**32) * acc_len * ROWS / (t2 - t1) / 1e6
