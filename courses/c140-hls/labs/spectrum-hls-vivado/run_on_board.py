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

LONG = 16                       # the longest run: 65,536 frames
FABRIC_MHZ = 307.2


class HlsBoard(analyzer.Pynq):
    def __init__(self, bitfile: str):
        super().__init__(bitfile)
        self.spec = hls_map.CapstoneMap(self.spec)


def expected_ms(avg_log2: int, clock_mhz: float = FABRIC_MHZ) -> float:
    """One sample per clock: 4096 x 2^k samples, and about 4200 clocks until the last frame is out."""
    return (4096 * 2**avg_log2 + 4200) / clock_mhz / 1000


def shortest_ms(board: analyzer.Analyzer, avg_log2: int, tries: int = 3) -> float:
    """The shortest of a few runs. Linux can only make a run look longer, never shorter."""
    took = []
    for _ in range(tries):
        begin = time.monotonic()
        board.core.start(avg_log2)
        board.core.wait()
        took.append((time.monotonic() - begin) * 1000)
    return min(took)


def lost_clocks(long_ms: float, half_ms: float) -> float:
    """Clocks lost in every frame, from a long run and one of half the length. What the software costs is
    the same in both, so it drops out. One clock in every frame is 0.107 ms here."""
    frames = 2 ** (LONG - 1)
    return (long_ms - half_ms) * 1000 * FABRIC_MHZ / frames - 4096


def time_a_run(board: analyzer.Analyzer) -> bool:
    """If the kernel ever makes the converter wait, samples are lost and the run takes longer."""
    long, half = shortest_ms(board, LONG), shortest_ms(board, LONG - 1)
    lost = lost_clocks(long, half)
    print(f"{2**LONG} frames took {long:.1f} ms, one sample per clock takes {expected_ms(LONG):.1f} ms")
    print(f"the second half of them took {long - half:.2f} ms, one sample per clock takes "
          f"{expected_ms(LONG) - expected_ms(LONG - 1):.2f} ms: {lost:+.1f} clocks in every frame")
    return abs(lost) < 3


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
