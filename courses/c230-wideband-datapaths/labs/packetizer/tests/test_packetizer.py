# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""230 module 5: frames byte for byte, no gap inside a frame, and a count for every lost packet."""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import cocotb
import numpy as np
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB.parent)]
import c230lab  # noqa: E402
import framing  # noqa: E402

BEATS = int(os.environ.get("C230_BEATS", "4"))
NET = dict(dst_mac=0x9803_9B12_3456, src_mac=0x0200_0A11_103C, dst_ip="10.17.16.10", src_ip="10.17.16.60",
           dst_port=60000, src_port=10000)


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for key, value in NET.items():
        getattr(dut, key).value = int(framing.ipaddress.ip_address(value)) if "ip" in key else value
    dut.stream_id.value = 3
    dut.rst.value = 1
    dut.s_tvalid.value = 0
    dut.m_tready.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0


def beat(n: int) -> int:
    """64 bytes of samples that say where they came from: I counts samples, Q is its complement."""
    k = (np.arange(16) + 16 * n) & 0x7FFF
    return int.from_bytes(np.stack([k, ~k], axis=1).astype("<i2").tobytes(), "little")


async def stream(dut, packets: int, gap: float, ready) -> list[bytes]:
    """Send `packets` packets of beats; `ready(clock)` drives m_tready. Returns the frames."""
    rng = random.Random(230)
    frames, now, sent, clock, held = [], [], 0, 0, None
    idle = 0
    while sent < packets * BEATS or idle < 4 * BEATS + 20:
        go = sent < packets * BEATS and rng.random() >= gap
        dut.s_tvalid.value = int(go)
        dut.s_tdata.value = beat(sent) if go else rng.getrandbits(512)
        sent += go
        rdy = int(ready(clock))
        dut.m_tready.value = rdy
        valid = int(dut.m_tvalid.value)
        if now:
            assert valid, f"clock {clock}: valid fell after {len(now)} beats of a frame; the MAC underflows"
        if valid:
            assert dut.m_tdata.value.is_resolvable, (f"clock {clock}: beat {len(now)} of a frame is X: "
                                                     "the read side overtook the write side")
            data = int(dut.m_tdata.value), int(dut.m_tlast.value)
            assert held in (None, data), f"clock {clock}: the beat changed before the MAC took it"
            held = None if rdy else data
            if rdy:
                now.append(data[0].to_bytes(64, "little"))
                if data[1]:
                    frames.append(b"".join(now))
                    now = []
        idle = 0 if (valid or go) else idle + 1
        await FallingEdge(dut.clk)
        clock += 1
        assert clock < 200 * packets * BEATS, "the output never went quiet"
    return frames


def check(dut, frames: list[bytes], packets: int) -> int:
    """Every frame is exactly right, and the numbers add up. Returns how many packets were dropped."""
    expected_next, lost = 0, 0
    for f in frames:
        h = framing.parse(f[42:])
        gap = h.sequence - expected_next
        assert gap >= 0, f"sequence went back from {expected_next - 1} to {h.sequence}"
        lost += gap
        samples = b"".join(beat(h.sequence * BEATS + b).to_bytes(64, "little") for b in range(BEATS))
        want = framing.frame(samples, h.sequence, h.sequence * BEATS * 16, stream=3,
                             flags=framing.FLAG_GAP if gap else 0, **NET)
        bad = next((i for i, (a, b) in enumerate(zip(f, want)) if a != b), None)
        assert bad is None and len(f) == len(want), f"packet {h.sequence}: byte {bad} is {f[bad]:#04x}, expected {want[bad]:#04x}"
        assert framing.ip_checksum(f[14:34]) == 0, "the IPv4 checksum is wrong, so every host will drop this"
        expected_next = h.sequence + 1
    lost += packets - expected_next
    assert int(dut.sent.value) == len(frames), f"sent says {int(dut.sent.value)}, {len(frames)} frames came out"
    assert int(dut.dropped.value) == lost, f"dropped says {int(dut.dropped.value)}, the sequence numbers say {lost}"
    return lost


@cocotb.test()
async def mac_keeps_up(dut):
    """A beat on about two clocks in three, and ready 95 % of the time: nothing may be lost."""
    await start(dut)
    rng = random.Random(1)
    frames = await stream(dut, 12, gap=0.35, ready=lambda c: rng.random() < 0.95)
    assert check(dut, frames, 12) == 0
    assert len(frames) == 12


@cocotb.test()
async def mac_stalls(dut):
    """The MAC stops for a long time. Packets are lost, none is damaged, and the count is right."""
    await start(dut)
    frames = await stream(dut, 24, gap=0.25, ready=lambda c: not 6 * BEATS < c < 16 * BEATS)
    lost = check(dut, frames, 24)
    dut._log.info(f"{lost} of 24 packets dropped and counted")
    assert lost > 0, "this stall is longer than the buffer; some packets had to go"


@cocotb.test()
async def valid_does_not_wait_for_ready(dut):
    """AXI4-Stream: a source may not hold TVALID back until it sees TREADY, or two polite blocks wait for ever."""
    await start(dut)                            # leaves m_tready low
    for n in range(BEATS):
        dut.s_tvalid.value, dut.s_tdata.value = 1, beat(n)
        await FallingEdge(dut.clk)
    dut.s_tvalid.value = 0
    for _ in range(8):
        await FallingEdge(dut.clk)
    assert int(dut.m_tvalid.value), "a whole packet is waiting, TREADY is low, and TVALID is low too"


@pytest.mark.parametrize("beats", [4, 128])
def test_packetizer(beats: int) -> None:
    c230lab.run(__file__, ["packetizer"], "packetizer", "test_packetizer", parameters={"BEATS": beats},
                tag=f"beats-{beats}", extra_env={"C230_BEATS": str(beats)})
