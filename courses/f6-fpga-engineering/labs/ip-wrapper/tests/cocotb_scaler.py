# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Each product must come out with its own valid bit and its own channel number."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


@cocotb.test()
async def data_and_labels_stay_together(dut):
    rng = random.Random(6)
    dut.in_valid.value, dut.in_ch.value, dut.x.value, dut.gain.value = 0, 0, 0, 0
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    for _ in range(12):
        await RisingEdge(dut.clk)
    await Timer(1, "ns")
    want, seen, first_in, first_out, ch = [], 0, None, None, 0
    for n in range(600):
        take = n < 580 and rng.random() < 0.6
        x, g = rng.randint(-32768, 32767), rng.randint(-32768, 32767)
        dut.in_valid.value, dut.in_ch.value = int(take), ch
        dut.x.value, dut.gain.value = x & 0xFFFF, g & 0xFFFF
        if take:
            want.append((ch, x * g))
            first_in = n if first_in is None else first_in
            ch = (ch + 1) % 8
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        if dut.out_valid.value == 1:
            first_out = n if first_out is None else first_out
            got = (int(dut.out_ch.value), dut.y.value.to_signed())
            assert seen < len(want), "a valid output with no input to match"
            if got[1] != want[seen][1]:
                old = next((k for k in range(1, 5) if seen >= k and got[1] == want[seen - k][1]), None)
                where = f"that is the product from {old} results ago" if old else "that product belongs to no recent input"
                raise AssertionError(f"result {seen}: y is {got[1]}, expected {want[seen][1]}; {where}")
            assert got[0] == want[seen][0], f"result {seen}: the product is right but is labelled channel {got[0]}, not {want[seen][0]}"
            seen += 1
    assert seen == len(want), f"{len(want)} inputs, {seen} results"
    dut._log.info("measured latency: %d clocks", first_out - first_in + 1)
