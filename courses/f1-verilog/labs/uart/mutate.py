#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Plant thirteen bugs, one at a time, and see which the tests catch.

    python3 mutate.py                the given tests, then yours in mine/test_mine.py
    python3 mutate.py --solution     the given tests, then the reference answer's
    python3 mutate.py fifo           only the bugs whose name contains "fifo"

The bugs go into the reference design, so this works before yours does. Exit status 0 means that
every bug was caught except the ones that no simulation can catch.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import logging
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB.parent), str(LAB)]
import uartlab  # noqa: E402

RX, TX, FIFO = ("uart_rx", "solution/uart_rx.sv"), ("uart_tx", "rtl/uart_tx.sv"), ("fifo_sync", "solution/fifo_sync.sv")

# name: (design and file, the code, the bug)
BUGS: dict[str, tuple[tuple[str, str], str, str]] = {
    "rx_samples_at_the_edge": (RX, "clks    <= HALF_BIT;", "clks    <= FULL_BIT;"),
    "rx_highest_bit_first": (RX, "{rx_sync, shreg[7:1]}", "{shreg[6:0], rx_sync}"),
    "rx_one_clock_short": (RX, "CW'(CLKS_PER_BIT - 1)", "CW'(CLKS_PER_BIT - 2)"),
    "rx_believes_any_stop_bit": (RX, "valid     <= rx_sync;", "valid     <= 1'b1;"),
    "rx_no_second_look": (RX, "state <= rx_sync ? IDLE : DATA;", "state <= DATA;"),
    "rx_loops_in_a_break": (RX, "state <= rx_sync ? IDLE : LINE_LOW;", "state <= IDLE;"),
    "rx_one_flop_synchronizer": (RX, "rx_sync <= rx_meta;", "rx_sync <= rx;"),
    "tx_stop_bit_too_short": (TX, "(bits_left == 4'd1 && clks == '0)", "(bits_left == 4'd1)"),
    "fifo_full_one_early": (FIFO, "count == NW'(DEPTH)", "count == NW'(DEPTH - 1)"),
    "fifo_wraps_at_a_power_of_2": (FIFO, "(tail == AW'(DEPTH - 1)) ? '0 : tail + 1'b1", "tail + 1'b1"),
    "fifo_loses_count_on_a_tie": (FIFO, "count + NW'(do_wr) - NW'(do_rd)", "do_wr ? count + 1'b1 : count - NW'(do_rd)"),
    "fifo_writes_when_full": (FIFO, "do_wr = wr && !full", "do_wr = wr"),
    "fifo_reads_when_empty": (FIFO, "do_rd = rd && !empty", "do_rd = rd"),
}
UNCATCHABLE = {"rx_one_flop_synchronizer"}  # a simulator has no metastability


def quiet(top: str, test_file: Path, tag: str, changed: dict[str, str]) -> list[str]:
    """build_and_run without the simulator's log."""
    logging.disable(logging.CRITICAL)
    null = os.open(os.devnull, os.O_WRONLY)
    keep = os.dup(1), os.dup(2)
    try:
        os.dup2(null, 1), os.dup2(null, 2)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return uartlab.build_and_run(top, test_file, tag, changed)
    finally:
        os.dup2(keep[0], 1), os.dup2(keep[1], 2)
        for fd in (null, *keep):
            os.close(fd)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("only", nargs="?", default="")
    ap.add_argument("--solution", action="store_true", help="grade solution/test_mine.py in place of mine/test_mine.py")
    args = ap.parse_args()
    os.chdir(LAB)
    os.environ["F1_SRC"] = "solution"
    given = LAB / "tests" / "test_uart.py"
    mine = LAB / ("solution" if args.solution else "mine") / "test_mine.py"
    caught = missed = 0
    surprises = []
    for name, ((top, path), old, new) in BUGS.items():
        if args.only not in name:
            continue
        text = (LAB / path).read_text(encoding="utf-8")
        assert text.count(old) == 1, f"{name}: '{old}' is not in {path} exactly once"
        mutant = Path("build") / "mutants" / name / Path(path).name
        mutant.parent.mkdir(parents=True, exist_ok=True)
        mutant.write_text(text.replace(old, new), encoding="utf-8")
        changed = {mutant.name: str(mutant)}
        failed = quiet(top, given, f"mutant-{name}", changed)
        by = "the given tests"
        if not failed and uartlab.tests_for(top, mine):
            failed = quiet(top, mine, f"mutant-{name}-mine", changed)
            by = "yours"
        caught += bool(failed)
        missed += not failed
        if bool(failed) == (name in UNCATCHABLE):
            surprises.append(name)
        print(f"{name:<28} {'caught' if failed else 'MISSED':<8} {f'by {by}: {failed[0]}' if failed else ''}".rstrip(), flush=True)
    print(f"\nmutate: {caught} of {caught + missed} planted bugs caught")
    return 1 if surprises else 0


if __name__ == "__main__":
    sys.exit(main())
