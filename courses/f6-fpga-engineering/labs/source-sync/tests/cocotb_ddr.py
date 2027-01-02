# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A 500 Mb/s DDR link: this file is the far end and the board, the design is the FPGA's input."""
from __future__ import annotations

import os
import random

import cocotb
from cocotb.triggers import RisingEdge, Timer

UI = 2000                                        # ps, one bit at 500 Mb/s
WINDOW = int(os.environ.get("WINDOW_PS", "170"))
TRAINING = 0b00101100


class Link:
    """Sends bits on both edges of its clock. `phase` is how long after each data change the clock edge comes."""

    def __init__(self, dut):
        self.dut, self.phase, self.level = dut, UI // 2, 0
        self.pairs: list[int] = []
        dut.rx_clk.value = dut.rx_d.value = dut.train.value = 0

    async def send(self, bits) -> None:
        for b in bits:
            self.dut.rx_d.value = b
            await Timer(self.phase, unit="ps")
            self.level ^= 1
            self.dut.rx_clk.value = self.level
            await Timer(UI - self.phase, unit="ps")

    async def collect(self) -> None:
        while True:
            await RisingEdge(self.dut.rx_clk)
            p = self.dut.pair.value
            self.pairs += [int(p[0]), int(p[1])]


def errors(sent: list[int], got: list[int]) -> float:
    """Share of wrong bits at the delay where the two fit best."""
    best = 1.0
    for lag in range(8):
        n = min(len(sent), len(got) - lag) - 8
        best = min(best, sum(a != b for a, b in zip(sent[:n], got[lag:lag + n])) / n)
    return best


@cocotb.test()
async def eye(dut):
    """Slide the clock across one bit. Only phases that keep WINDOW away from the data's edges may pass."""
    rng = random.Random(12)
    link = Link(dut)
    cocotb.start_soon(link.collect())
    row, table = "", []
    for phase in range(50, UI, 100):
        link.phase = phase
        await link.send([0] * 16)
        link.pairs.clear()
        bits = [rng.randrange(2) for _ in range(400)]
        await link.send(bits)
        e = errors(bits, link.pairs)
        table.append((phase, e))
        row += "." if e == 0 else "X"
    text = f"clock edge 50 to {UI - 50} ps after the data changes, 100 ps steps:  {row}"
    print(text, flush=True)
    if os.environ.get("F6_NUMBERS"):
        with open(os.environ["F6_NUMBERS"], "a", encoding="utf-8") as f:
            f.write(text + "\n")
    for phase, e in table:
        clear = min(phase, UI - phase) > WINDOW
        assert (e == 0) == clear, f"{phase} ps after the data changes: {100 * e:.1f} % wrong bits"


@cocotb.test()
async def words_after_training(dut):
    """Start the stream at each of the eight bit positions. Train, then expect whole bytes."""
    rng = random.Random(13)
    link = Link(dut)
    train_bits = [TRAINING >> k & 1 for k in range(8)]
    got: list[int] = []

    async def collect_words() -> None:
        in_a_row, was = 0, 0
        while True:
            await RisingEdge(dut.rx_clk)
            now = int(dut.aligned.value)
            if int(dut.valid.value):
                in_a_row = in_a_row + 1 if int(dut.word.value) == TRAINING else 0
                if now:
                    got.append(int(dut.word.value))
            assert was or not now or in_a_row >= 8, f"aligned went high after {in_a_row} good words: one match can be luck, wait for eight"
            was = now

    cocotb.start_soon(collect_words())
    for start in range(8):
        dut.train.value = 1
        await link.send([rng.randrange(2) for _ in range(2 * start + start % 2)] + ([0] if (3 * start) % 2 else []))
        await link.send(train_bits[start:] + train_bits * 30)
        assert int(dut.aligned.value), f"not aligned after 30 training bytes, stream started at bit {start}"
        dut.train.value = 0
        got.clear()
        data = [rng.randrange(256) for _ in range(40)]
        await link.send([w >> k & 1 for w in data for k in range(8)] + train_bits * 4)
        k = next((i for i in range(6) if got[i:i + 40] == data), None)
        assert k is not None, f"bytes came out wrong: sent {data[:3]}, got {got[:6]}"
        if link.level:                           # leave the clock low for the next round
            await link.send([0])
