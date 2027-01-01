#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The six acceptance tests on the board, with the HLS kernel behind the capstone's register map.

    python3 run_on_board.py /home/xilinx/rf.bit -12.4     the level is what the 101 lab read, in dBFS
    python3 run_on_board.py /home/xilinx/rf.bit --time    only time a long run: did every clock bring a sample?

The board part is course 120's driver. The only difference is the adapter between its register map
and the one Vitis HLS makes.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

LABS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LABS / "spectrum-hls"), str(LABS.parents[1] / "c120-vivado-rtl" / "labs" / "capstone" / "sw")]
import analyzer  # noqa: E402
import hls_map  # noqa: E402

FRAMES_LOG2 = 16


class HlsBoard(analyzer.Pynq):
    def __init__(self, bitfile: str):
        super().__init__(bitfile)
        self.spec = hls_map.CapstoneMap(self.spec)


def expected_ms(avg_log2: int, clock_mhz: float = 307.2) -> float:
    """One sample per clock: 4096 x 2^k samples, and about 4200 clocks until the last frame is out."""
    return (4096 * 2**avg_log2 + 4200) / clock_mhz / 1000


def time_a_run(board: analyzer.Analyzer) -> bool:
    """If the kernel ever makes the converter wait, samples are lost and the run takes longer."""
    board.core.start(FRAMES_LOG2)
    begin = time.monotonic()
    board.core.wait()
    took, want = (time.monotonic() - begin) * 1000, expected_ms(FRAMES_LOG2)
    print(f"{2**FRAMES_LOG2} frames took {took:.1f} ms, one sample per clock takes {want:.1f} ms")
    return abs(took - want) < 5


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    board = analyzer.Analyzer(HlsBoard(sys.argv[1]))
    if sys.argv[2] == "--time":
        return 0 if time_a_run(board) else 1
    cap = board.acceptance(float(sys.argv[2]))
    cap.info["flow"] = "c140-hls"
    cap.save("my-capture")
    verdicts = analyzer.acceptance.judge(cap)
    print(analyzer.acceptance.report(cap, verdicts))
    return 0 if all([time_a_run(board), *(v.passed for v in verdicts)]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
