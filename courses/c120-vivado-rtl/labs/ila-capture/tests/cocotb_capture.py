# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the worker and sample its probes the way an ILA does: at every rising edge of the ILA's clock,
the values from just before the edge. Two ILAs watch the same run: one on the design's clock, one on
a clock that is four times slower."""
import os
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

NAMES = [("busy", "probe0", 1), ("rd_addr[9:0]", "probe1", 10), ("rd_data[31:0]", "probe2", 32),
         ("wr_en", "probe3", 1), ("wr_addr[9:0]", "probe4", 10)]


def write_csv(path: Path, samples: list[list[int]], position: int, depth: int) -> None:
    """Keep `position` samples from before busy rises, as an ILA with that trigger position would."""
    hit = next(i for i in range(1, len(samples)) if samples[i][0] and not samples[i - 1][0])
    rows = samples[hit - position : hit - position + depth]
    lines = ["Sample in Buffer,Sample in Window,TRIGGER," + ",".join("core/" + n for n, _, _ in NAMES),
             "Radix - UNSIGNED,UNSIGNED,UNSIGNED," + ",".join("HEX" for _ in NAMES)]
    for i, r in enumerate(rows):
        lines.append(f"{i},{i},{int(i == position)}," + ",".join(f"{v:0{(w + 3) // 4}x}" for v, (_, _, w) in zip(r, NAMES)))
    path.write_text("\n".join(lines) + "\n")


@cocotb.test()
async def capture(dut):
    d, out = dut, Path(os.environ["CAPTURES"])
    d.resetn.value, d.ctrl.value = 0, 0
    d.bram_en.value, d.bram_we.value, d.bram_addr.value, d.bram_wdata.value = 0, 0, 0, 0
    cocotb.start_soon(Clock(d.clk, 10, unit="ns").start())
    await ClockCycles(d.clk, 3)
    await FallingEdge(d.clk)
    d.resetn.value = 1
    for k in range(1024):  # word k holds k
        d.bram_en.value, d.bram_we.value, d.bram_addr.value, d.bram_wdata.value = 1, 0xF, 4 * k, k
        await FallingEdge(d.clk)
    d.bram_en.value, d.bram_we.value = 0, 0
    samples = []
    for t in range(700):
        if t == 101:
            d.ctrl.value = 1
        samples.append([int(getattr(d.watch, p).value) for _, p, _ in NAMES])
        await FallingEdge(d.clk)
    write_csv(out / "worker.csv", samples, 16, 128)
    write_csv(out / "worker_slow_ila.csv", samples[2::4], 16, 128)
