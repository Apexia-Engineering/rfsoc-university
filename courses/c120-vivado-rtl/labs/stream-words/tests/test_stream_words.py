# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Sample order, checked with numbers that say which sample they are."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import cocotb
import numpy as np
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

import rflab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import word_errors as we  # noqa: E402

RATIO = 4


@cocotb.test()
async def packs_oldest_lowest(dut):
    rng = random.Random(2)
    cocotb.start_soon(Clock(dut.aclk, 4, unit="ns").start())
    dut.aresetn.value, dut.s_tvalid.value, dut.s_tdata.value = 0, 0, 0
    for _ in range(3):
        await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    sent, words = 0, []
    for clock in range(400):
        send = rng.random() < 0.7 or clock < 40                 # first without gaps, then with
        dut.s_tvalid.value, dut.s_tdata.value = int(send), sent if send else 0xBAD
        sent += send
        await RisingEdge(dut.aclk)
        await FallingEdge(dut.aclk)
        if int(dut.m_tvalid.value):
            w = int(dut.m_tdata.value)
            words.append([(w >> (32 * k)) & 0xFFFFFFFF for k in range(RATIO)])
    assert len(words) == sent // RATIO, f"{len(words)} words from {sent} samples, expected {sent // RATIO}"
    got = [s for w in words for s in w]
    assert got == list(range(len(got))), f"the first word holds samples {words[0]} from bit 0 up, expected [0, 1, 2, 3]"


@cocotb.test()
async def joins_i_and_q(dut):
    """Runs on iq_join, 8 samples a beat."""
    i = np.arange(8, dtype="<i2") * 100
    q = -np.arange(8, dtype="<i2") - 1
    dut.i_tdata.value = int.from_bytes(i.tobytes(), "little")
    dut.q_tdata.value = int.from_bytes(q.tobytes(), "little")
    dut.i_tvalid.value = dut.q_tvalid.value = 1
    await Timer(1, unit="ns")
    pairs = np.frombuffer(int(dut.iq_tdata.value).to_bytes(32, "little"), dtype="<i2").reshape(-1, 2)
    assert (pairs[:, 0] == i).all() and (pairs[:, 1] == q).all()
    dut.q_tvalid.value = 0
    await Timer(1, unit="ns")
    assert int(dut.iq_tvalid.value) == 0


@pytest.mark.parametrize("hdl", rflab.languages())
def test_word_pack(hdl):
    rflab.run(LAB, hdl, ["word_pack"], "word_pack", "test_stream_words", {"RATIO": RATIO}, tests="packs_oldest_lowest")


@pytest.mark.parametrize("hdl", rflab.languages())
def test_iq_join(hdl):
    rflab.run(LAB, hdl, ["iq_join"], "iq_join", "test_stream_words", {"SAMPLES": 8}, tests="joins_i_and_q")


def test_spectra():
    """The patterns the lesson teaches: fs/8 steps for a reversed word, one mirrored line for swapped I and Q."""
    f0 = we.lines(we.capture())[0][0]
    found = {n: we.lines(fn(we.capture())) for n, fn in we.ERRORS.items()}
    assert len(found["none"]) == 1
    assert len(found["reversed"]) == 8
    for f, _ in found["reversed"]:
        steps = (f - f0) / (we.FS / 8)
        assert abs(steps - round(steps)) < 0.01
    assert [f for f, _ in found["swapped"]] == [-f0]
    assert sorted(f for f, _ in found["late q"]) == [-f0, f0]
